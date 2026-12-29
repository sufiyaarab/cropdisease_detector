"""PDR features: unsupported requests (ER-13/E18), treatment checks (ER-05/E6), area alerts (ER-11/E14)."""
import random
from datetime import date, timedelta

from app.alerts.rule import propose_alerts
from app.api import admin as admin_api
from app.store import DEMO_ADMIN_EMAIL, DEMO_ADMIN_PASSWORD
from app.treatment.engine import build_care_plan
from app.treatment.table import TreatmentTable, check_step
from tests.conftest import scan

TODAY = date(2027, 6, 15)


def admin_headers(client):
    from app import deps

    deps.store.create_user(DEMO_ADMIN_EMAIL, DEMO_ADMIN_PASSWORD, role="admin")
    token = client.post("/auth/login", json={"email": DEMO_ADMIN_EMAIL, "password": DEMO_ADMIN_PASSWORD}).json()
    assert token["role"] == "admin"
    return {"Authorization": f"Bearer {token['token']}"}


def other_user(client, n):
    res = client.post("/auth/signup", json={"email": f"g{n}@example.com", "password": "correct-horse"})
    return {"Authorization": f"Bearer {res.json()['token']}"}


# ER-13 / E18 -------------------------------------------------------------------
def test_requests_are_recorded_and_summarised(client, auth):
    assert client.post("/requests", json={"kind": "crop", "name": "  Pepper "}, headers=auth).status_code == 201
    assert client.post("/requests", json={"kind": "crop", "name": "pepper"}, headers=other_user(client, 1)).status_code == 201
    assert client.post("/requests", json={"kind": "condition", "name": "Powdery mildew"}, headers=auth).status_code == 201
    # A scan with a crop we don't support is recorded too, then refused.
    res = client.post("/scans", data={"crop": "Pepper"}, headers=auth,
                      files=[("photos", ("a.jpg", b"x", "image/jpeg"))])
    assert res.status_code == 422 and res.json()["code"] == "unsupported_crop"

    summary = client.get("/admin/requests", headers=admin_headers(client)).json()
    assert summary["total"] == 4  # E18: 100% recorded
    top = summary["rows"][0]
    assert (top["kind"], top["name"], top["requests"], top["users"]) == ("crop", "pepper", 3, 2)


def test_admin_routes_need_the_admin_role(client, auth):
    for path in ("/admin/requests", "/admin/treatments", "/admin/alerts"):
        assert client.get(path, headers=auth).status_code == 403


# ER-05 / E6 --------------------------------------------------------------------
REVIEWED = {"suitability_source": "OMAFRA Pub 838, tomato early blight", "reviewed_by": "Advisor A",
            "reviewed_on": "2027-05-01"}


def product(**extra):
    return {"title": "Copper spray", "detail": "Follow the label.", "kind": "product", "legal_basis": "allowable_list",
            "legal_reference": "Copper (fixed copper)", "allowable_list_version": "2027-03", **extra}


def test_step_checks():
    ok = dict(today=TODAY, list_version="2027-03", valid_days=365)
    assert check_step(product(**REVIEWED), **ok)[:2] == (True, True)
    assert check_step(product(**REVIEWED), **{**ok, "list_version": "2027-09"})[0] is False  # list changed
    assert check_step(product(**{**REVIEWED, "reviewed_on": "2026-01-01"}), **ok)[1] is False  # review expired
    assert check_step(product(), **ok)[1] is False  # never reviewed
    assert check_step({**product(**REVIEWED), "legal_basis": "non_chemical_practice"}, **ok)[0] is False
    assert check_step({**product(**REVIEWED), "legal_basis": None}, **ok)[0] is False


def test_product_is_never_shown_unless_both_checks_pass(monkeypatch):
    monkeypatch.setattr("app.treatment.table.settings", type("S", (), {"allowable_list_version": "2027-03",
                                                                        "review_valid_days": 100000})())
    practice = {"title": "Water at the base", "detail": "Keep leaves dry.", "kind": "practice",
                "legal_basis": "non_chemical_practice", "legal_reference": "No pesticide"}
    table = TreatmentTable({"tomato_early_blight": {"summary": "s", "steps": [product(), practice]}})
    plan = build_care_plan("tomato_early_blight", show_drafts=True, table=table)
    assert [s.title for s in plan.steps] == ["Water at the base"] and plan.review_status == "draft"
    assert build_care_plan("tomato_early_blight", show_drafts=False, table=table).steps == []

    recent = {**REVIEWED, "reviewed_on": (date.today() - timedelta(days=10)).isoformat()}
    table = TreatmentTable({"tomato_early_blight": {"summary": "s", "steps": [product(**recent)]}})
    plan = build_care_plan("tomato_early_blight", show_drafts=False, table=table)
    assert [s.kind for s in plan.steps] == ["product"] and plan.review_status == "reviewed"
    assert plan.steps[0].source == REVIEWED["suitability_source"]


def test_admin_updates_a_treatment_with_a_version_log(client, monkeypatch):
    table = TreatmentTable()
    client.app.dependency_overrides[admin_api.get_table] = lambda: table
    headers = admin_headers(client)
    report = client.get("/admin/treatments", headers=headers).json()
    assert report["labels_with_plan"] == report["labels_total"]  # E5
    assert report["steps_passing"] == 0 and report["steps_total"] == 111  # seed steps are drafts

    step = {"title": "Water at the base", "detail": "Keep leaves dry.", "kind": "practice",
            "legal_basis": "non_chemical_practice", "legal_reference": "No pesticide", **REVIEWED,
            "reviewed_on": date.today().isoformat()}
    res = client.put("/admin/treatments/tomato_early_blight", json={"summary": "s", "steps": [step]}, headers=headers)
    assert res.status_code == 200 and res.json()["version"] == 2 and res.json()["changed_by"] == DEMO_ADMIN_EMAIL
    entry = next(e for e in client.get("/admin/treatments", headers=headers).json()["entries"]
                 if e["label"] == "tomato_early_blight")
    assert (entry["version"], entry["passing"], entry["total"]) == (2, 1, 1)
    assert client.get("/admin/treatments/log", headers=headers).json()[0]["label"] == "tomato_early_blight"
    got = client.get("/admin/treatments/tomato_early_blight", headers=headers).json()
    assert got["steps"][0]["suitability_source"] == REVIEWED["suitability_source"]

    bad = {**step, "kind": "product"}
    assert client.put("/admin/treatments/tomato_early_blight", json={"summary": "s", "steps": [bad]},
                      headers=headers).status_code == 422


# ER-11 / E14 -------------------------------------------------------------------
def reports(users, label="tomato_late_blight", prefix="L1H", day=TODAY, repeats=1):
    return [{"user_id": f"u{u}", "crop": "tomato", "label": label, "postal_prefix": prefix, "reported_on": day}
            for u in range(users) for _ in range(repeats)]


def test_alert_rule_counts_distinct_users_in_one_prefix_and_window():
    rule = dict(today=TODAY, min_users=5, window_days=14)
    assert len(propose_alerts(reports(5), **rule)) == 1
    assert propose_alerts(reports(4, repeats=10), **rule) == []  # one user scanning often counts once
    assert propose_alerts(reports(3, prefix="L1H") + reports(3, prefix="L1G"), **rule) == []
    assert propose_alerts(reports(3) + reports(3, label="tomato_early_blight"), **rule) == []
    assert propose_alerts(reports(5, day=TODAY - timedelta(days=14)), **rule) == []  # just outside 14 days
    assert len(propose_alerts(reports(5, day=TODAY - timedelta(days=13)), **rule)) == 1


def test_alert_rule_on_100_simulated_patterns():
    """E14: 100 simulated report patterns, half true clusters and half random noise."""
    rng = random.Random(42)
    rule = dict(today=TODAY, min_users=5, window_days=14)
    prefixes = [f"L{d}{c}" for d in range(1, 10) for c in "ABCEGH"]
    labels = ["tomato_late_blight", "tomato_early_blight", "apple_scab", "corn_common_rust"]
    correct = false_alarms = 0
    for i in range(100):
        cluster = i % 2 == 0
        if cluster:  # 5 to 9 users, same label and prefix, within the window
            n = rng.randint(5, 9)
            data = [{"user_id": f"c{i}-{u}", "crop": "tomato", "label": "tomato_late_blight", "postal_prefix": "K7L",
                     "reported_on": TODAY - timedelta(days=rng.randint(0, 13))} for u in range(n)]
        else:  # 30 reports scattered over labels, prefixes and 60 days
            data = [{"user_id": f"n{i}-{u}", "crop": "tomato", "label": rng.choice(labels),
                     "postal_prefix": rng.choice(prefixes), "reported_on": TODAY - timedelta(days=rng.randint(0, 59))}
                    for u in range(30)]
        fired = bool(propose_alerts(data, **rule))
        correct += fired == cluster
        false_alarms += fired and not cluster
    assert correct == 100 and false_alarms == 0  # E14 pass: 100% correct, false alarms <= 5%


def test_shared_scans_become_an_alert_only_after_admin_approval(client, model):
    model.probs = [0.02, 0.02, 0.92, 0.02, 0.02]  # tomato late blight
    for n in range(5):
        res = scan_and_share(client, other_user(client, n + 10), "L1H 7K4", seed=n)
        assert res.status_code == 200
    gardener = other_user(client, 99)
    before = {a["id"] for a in client.get("/outbreaks?postal_code=L1H", headers=gardener).json()["alerts"]}
    headers = admin_headers(client)
    pending = client.get("/admin/alerts", headers=headers).json()
    assert len(pending) == 1 and pending[0]["status"] == "pending" and pending[0]["users"] == 5
    assert pending[0]["id"] not in before  # not shown while it waits for review
    client.post(f"/admin/alerts/{pending[0]['id']}", json={"decision": "approve"}, headers=headers)
    shown = client.get("/outbreaks?postal_code=L1H", headers=gardener).json()["alerts"]
    assert any(a["id"] == pending[0]["id"] and a["report_count"] == 5 for a in shown)
    # Reviewed once: no duplicate alert for the same wave of reports.
    assert len(client.get("/admin/alerts", headers=headers).json()) == 1


def test_sharing_is_opt_in(client, auth):
    assert scan(client, auth).status_code == 201  # a scan alone shares nothing
    from app import deps

    assert deps.store.recent_reports(365) == []


def scan_and_share(client, headers, postal, seed=0):
    """Scan, then opt in with the share button on the result page (POST /scans/{id}/share)."""
    scan_id = scan(client, headers, seed=seed).json()["id"]
    return client.post(f"/scans/{scan_id}/share", json={"postal_code": postal}, headers=headers)
