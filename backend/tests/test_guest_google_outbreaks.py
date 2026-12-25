"""Guest mode, Google sign-in, sharing scans, and outbreak alerts built from shared scans."""
from dataclasses import replace

from app.api import admin as admin_api
from app.api import auth as auth_api
from app.api import outbreaks as outbreaks_api
from app.config import settings
from tests.conftest import scan
from tests.test_pdr_features import admin_headers as make_admin


def use_settings(monkeypatch, module, **changes):
    """Settings are frozen, so tests swap in a changed copy for one module."""
    monkeypatch.setattr(module, "settings", replace(settings, **changes))


def guest(client):
    res = client.post("/auth/guest")
    assert res.status_code == 201
    body = res.json()
    assert body["is_guest"] and body["email"] == ""
    return body["token"], {"Authorization": f"Bearer {body['token']}"}


def account(client, email):
    res = client.post("/auth/signup", json={"email": email, "password": "correct-horse"})
    return {"Authorization": f"Bearer {res.json()['token']}"}


# --- Guest mode -------------------------------------------------------------
def test_guest_can_scan_and_see_results_but_not_save(client):
    _, headers = guest(client)
    result = scan(client, headers).json()
    assert result["status"] == "diagnosed"
    assert client.get(f"/scans/{result['id']}", headers=headers).status_code == 200
    assert client.get(f"/scans/{result['id']}/photos/0", headers=headers).status_code == 200
    assert client.get("/outbreaks", params={"postal_code": "L1H"}, headers=headers).status_code == 200

    blocked = client.post("/plants", json={"name": "Balcony", "scan_id": result["id"]}, headers=headers)
    assert blocked.status_code == 403 and blocked.json()["code"] == "account_required"
    assert client.get("/plants", headers=headers).json()["code"] == "account_required"


def test_signing_up_keeps_the_guest_scans(client):
    token, headers = guest(client)
    result = scan(client, headers).json()
    res = client.post("/auth/signup", json={"email": "new@example.com", "password": "correct-horse", "guest_token": token})
    assert res.status_code == 201 and not res.json()["is_guest"]
    mine = {"Authorization": f"Bearer {res.json()['token']}"}

    assert client.get(f"/scans/{result['id']}", headers=mine).status_code == 200
    assert client.post("/plants", json={"name": "Balcony", "scan_id": result["id"]}, headers=mine).status_code == 201
    # The guest session is gone once its scans have moved.
    assert client.get(f"/scans/{result['id']}", headers=headers).json()["code"] == "session_expired"


def test_logging_in_keeps_the_guest_scans(client):
    account(client, "old@example.com")
    token, headers = guest(client)
    result = scan(client, headers).json()
    res = client.post("/auth/login", json={"email": "old@example.com", "password": "correct-horse", "guest_token": token})
    mine = {"Authorization": f"Bearer {res.json()['token']}"}
    assert client.get(f"/scans/{result['id']}", headers=mine).status_code == 200


def test_a_real_account_token_cannot_be_claimed(client, auth):
    result = scan(client, auth).json()
    other_token = auth["Authorization"][7:]
    res = client.post("/auth/signup", json={"email": "thief@example.com", "password": "correct-horse", "guest_token": other_token})
    thief = {"Authorization": f"Bearer {res.json()['token']}"}
    assert client.get(f"/scans/{result['id']}", headers=thief).status_code == 404
    assert client.get(f"/scans/{result['id']}", headers=auth).status_code == 200


# --- Google sign-in -----------------------------------------------------------
def google_claims(**extra):
    return {"iss": "https://accounts.google.com", "sub": "google-123", "email": "Grower@Gmail.com",
            "email_verified": True, **extra}


def test_google_sign_in_creates_then_reuses_the_account(client, monkeypatch):
    use_settings(monkeypatch, auth_api, google_client_id="test-client-id")
    monkeypatch.setattr(auth_api, "verify_google_token", lambda credential, client_id: google_claims())
    first = client.post("/auth/google", json={"credential": "token"}).json()
    second = client.post("/auth/google", json={"credential": "token"}).json()
    assert first["email"] == "grower@gmail.com" and first["user_id"] == second["user_id"]
    # A Google-only account has no password.
    res = client.post("/auth/login", json={"email": "grower@gmail.com", "password": "anything-at-all"})
    assert res.json()["code"] == "use_google"


def test_google_links_an_existing_email_account_and_keeps_guest_scans(client, monkeypatch):
    use_settings(monkeypatch, auth_api, google_client_id="test-client-id")
    monkeypatch.setattr(auth_api, "verify_google_token", lambda credential, client_id: google_claims())
    existing = client.post("/auth/signup", json={"email": "grower@gmail.com", "password": "correct-horse"}).json()
    token, headers = guest(client)
    result = scan(client, headers).json()
    session = client.post("/auth/google", json={"credential": "token", "guest_token": token}).json()
    assert session["user_id"] == existing["user_id"]
    assert client.get(f"/scans/{result['id']}", headers={"Authorization": f"Bearer {session['token']}"}).status_code == 200


def test_google_sign_in_errors(client, monkeypatch):
    assert client.post("/auth/google", json={"credential": "x"}).json()["code"] == "google_not_configured"
    use_settings(monkeypatch, auth_api, google_client_id="test-client-id")

    def bad(credential, client_id):
        raise ValueError("bad signature")

    monkeypatch.setattr(auth_api, "verify_google_token", bad)
    assert client.post("/auth/google", json={"credential": "x"}).json()["code"] == "google_token_invalid"
    monkeypatch.setattr(auth_api, "verify_google_token", lambda c, i: google_claims(email_verified=False))
    assert client.post("/auth/google", json={"credential": "x"}).json()["code"] == "google_email_unverified"


# --- Sharing and outbreak alerts ---------------------------------------------
def share(client, headers, scan_id, postal="L1H 7K4"):
    return client.post(f"/scans/{scan_id}/share", json={"postal_code": postal}, headers=headers)


def test_alert_needs_enough_people_and_admin_approval(client, monkeypatch):
    # The PDR rule is 5 people in 14 days (test_pdr_features.py); 2 keeps this test short.
    use_settings(monkeypatch, outbreaks_api, outbreak_sample_data=False)
    use_settings(monkeypatch, admin_api, outbreak_min_reporters=2)
    first, second = account(client, "a@example.com"), account(client, "b@example.com")

    result = scan(client, first).json()  # the test model always answers early blight
    res = share(client, first, result["id"])
    assert res.status_code == 200 and res.json()["shared_postal_prefix"] == "L1H"
    assert share(client, first, result["id"]).json()["code"] == "already_shared"
    # The same person sharing again does not raise an alert on their own.
    share(client, first, scan(client, first, seed=1).json()["id"])
    body = client.get("/outbreaks", params={"postal_code": "L1H"}, headers=first).json()
    assert body["alerts"] == [] and not body["is_sample_data"]

    share(client, second, scan(client, second, seed=2).json()["id"], postal="L1G")  # next door
    body = client.get("/outbreaks", params={"postal_code": "L1H"}, headers=first).json()
    assert len(body["alerts"]) == 0  # 2 people, but in different postal areas

    third = account(client, "c@example.com")
    share(client, third, scan(client, third, seed=3).json()["id"])
    body = client.get("/outbreaks", params={"postal_code": "L1H"}, headers=first).json()
    assert body["alerts"] == []  # enough people, but no administrator has approved it yet

    admin_headers = make_admin(client)
    [pending] = client.get("/admin/alerts", headers=admin_headers).json()
    assert pending["status"] == "pending" and pending["users"] == 2
    assert client.post(f"/admin/alerts/{pending['id']}", json={"decision": "approve"}, headers=admin_headers).status_code == 200
    body = client.get("/outbreaks", params={"postal_code": "L1H"}, headers=first).json()
    [alert] = body["alerts"]
    assert alert["label"] == "tomato_early_blight" and alert["report_count"] == 2
    assert alert["area"] == "yours" and not alert["is_sample"]
    assert alert["location"] and body["center"] and alert["tips"] and alert["summary"]
    # Seen from next door it is a nearby alert; far away it is not shown.
    assert client.get("/outbreaks", params={"postal_code": "L1G"}, headers=first).json()["alerts"][0]["area"] == "nearby"
    assert client.get("/outbreaks", params={"postal_code": "K1A"}, headers=first).json()["alerts"] == []


def test_share_rules(client, auth, model):
    _, guest_headers = guest(client)
    guest_scan = scan(client, guest_headers).json()
    assert share(client, guest_headers, guest_scan["id"]).json()["code"] == "account_required"

    model.probs = [0.95, 0.0125, 0.0125, 0.0125, 0.0125]  # healthy
    healthy = scan(client, auth).json()
    assert share(client, auth, healthy["id"]).json()["code"] == "nothing_to_share"
    model.probs = None
    sick = scan(client, auth).json()
    assert share(client, auth, sick["id"], postal="V6B").json()["code"] == "outside_ontario"
    assert share(client, auth, "missing").status_code == 404


def test_outbreak_crop_filter(client, auth):
    body = client.get("/outbreaks", params={"postal_code": "L1H", "crop": "apple"}, headers=auth).json()
    assert body["alerts"] and all(a["crop"] == "apple" for a in body["alerts"])
