"""Garden (My plants), notifications, the reminder job, unsubscribe, and the Hugging Face model download."""
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import pytest

from app import deps
from app.api import notifications as notifications_api
from app.api import plants as plants_api
from app.config import settings
from app.notify.email import ConsoleEmail
from app.notify.reminders import run_reminders, unsubscribe_token, user_from_unsubscribe_token
from app.store import now_utc
from tests.conftest import scan

JOB = replace(settings, cron_secret="test-cron-secret", app_url="https://app.example", secret_key="s3cret",
              api_public_url="https://api.example")


@pytest.fixture
def emails(client):
    sender = ConsoleEmail()
    client.app.dependency_overrides[deps.get_email_sender] = lambda: sender
    return sender


def save_plant(client, auth, name="Balcony tomato", seed=0):
    scan_id = scan(client, auth, seed=seed).json()["id"]
    res = client.post("/plants", json={"name": name, "scan_id": scan_id}, headers=auth)
    assert res.status_code == 201
    return res.json()


# Garden ------------------------------------------------------------------------
def test_garden_settings_layout_and_planters(client, auth):
    garden = client.get("/garden", headers=auth).json()
    assert garden["plants"] == [] and garden["settings"]["theme"] == "meadow" and garden["reminder_interval_days"] == 14

    a, b = save_plant(client, auth, "A", seed=1), save_plant(client, auth, "B", seed=2)
    assert (a["position"], b["position"]) == (0, 1)
    assert a["health"] == "problem" and not a["needs_update"]  # the test model always finds early blight

    res = client.put("/garden/settings", headers=auth, json={"name": " Back yard ", "theme": "night",
                                                             "ground": "stone", "decorations": ["pond", "pond"]})
    assert res.json() == {"name": "Back yard", "theme": "night", "ground": "stone", "decorations": ["pond"]}
    bad = client.put("/garden/settings", headers=auth, json={"theme": "lava"})
    assert bad.status_code == 422

    layout = client.put("/garden/layout", headers=auth, json={"order": [b["id"], a["id"]]}).json()
    assert [p["name"] for p in layout["plants"]] == ["B", "A"]

    changed = client.patch(f"/plants/{a['id']}", headers=auth, json={"planter": "raised_bed", "name": " Roma "}).json()
    assert changed["planter"] == "raised_bed" and changed["name"] == "Roma"
    assert client.patch(f"/plants/{a['id']}", headers=auth, json={"name": "  "}).json()["code"] == "name_required"
    assert client.patch(f"/plants/{a['id']}", headers=auth, json={"planter": "bucket"}).status_code == 422


def test_garden_needs_an_account_and_is_private(client, auth):
    guest = {"Authorization": f"Bearer {client.post('/auth/guest').json()['token']}"}
    assert client.get("/garden", headers=guest).json()["code"] == "account_required"
    plant = save_plant(client, auth)
    other = {"Authorization": "Bearer " + client.post("/auth/signup", json={
        "email": "other@example.com", "password": "correct-horse"}).json()["token"]}
    assert client.patch(f"/plants/{plant['id']}", headers=other, json={"name": "Mine"}).status_code == 404
    client.put("/garden/layout", headers=other, json={"order": [plant["id"]]})
    assert client.get("/garden", headers=other).json()["plants"] == []


def test_needs_update_after_the_interval(client, auth, monkeypatch):
    save_plant(client, auth)
    monkeypatch.setattr(plants_api, "settings", replace(settings, reminder_interval_days=0))
    assert client.get("/garden", headers=auth).json()["plants"][0]["needs_update"] is True


# Reminder job ------------------------------------------------------------------
def test_reminder_job_notifies_in_app_and_emails_once(client, auth, emails):
    plant = save_plant(client, auth)
    store = deps.store
    result = run_reminders(store, emails, JOB, now=now_utc() + timedelta(days=15))
    assert result["plants_reminded"] == 1 and result["emails_sent"] == 1

    [email] = emails.sent
    assert email.to == "gardener@example.com" and email.subject == "Time to check on Balcony tomato"
    assert f"https://app.example/plants/{plant['id']}" in email.text and "unsubscribe?token=" in email.unsubscribe_url
    assert "Balcony tomato" in email.html and "<script" not in email.html

    bell = client.get("/notifications", headers=auth).json()
    assert bell["unread"] == 1 and bell["items"][0]["link"] == f"/plants/{plant['id']}"
    assert bell["items"][0]["title"] == "Time to check on Balcony tomato"

    again = run_reminders(store, emails, JOB, now=now_utc() + timedelta(days=15))
    assert again["plants_reminded"] == 0 and len(emails.sent) == 1  # nothing twice

    read = client.post("/notifications/read", headers=auth, json={"ids": None}).json()
    assert read["unread"] == 0 and read["items"][0]["read"] is True


def test_one_email_per_person_and_opt_out(client, auth, emails):
    save_plant(client, auth, "A", seed=1)
    save_plant(client, auth, "B", seed=2)
    res = client.put("/me/preferences", headers=auth, json={"email_reminders": False}).json()
    assert res == {"email": "gardener@example.com", "email_reminders": False, "reminder_interval_days": 14}
    result = run_reminders(deps.store, emails, JOB, now=now_utc() + timedelta(days=15))
    assert result == {**result, "plants_reminded": 2, "people": 1, "emails_sent": 0}
    assert emails.sent == [] and client.get("/notifications", headers=auth).json()["unread"] == 2

    client.put("/me/preferences", headers=auth, json={"email_reminders": True})
    run_reminders(deps.store, emails, JOB, now=now_utc() + timedelta(days=30))
    assert [e.subject for e in emails.sent] == ["Time to check on your 2 plants"]


def test_a_failing_email_does_not_stop_the_job(client, auth):
    save_plant(client, auth)

    class Broken:
        def send(self, email):
            raise RuntimeError("provider down")

    result = run_reminders(deps.store, Broken(), JOB, now=now_utc() + timedelta(days=15))
    assert result["emails_failed"] == 1 and client.get("/notifications", headers=auth).json()["unread"] == 1


def test_job_endpoint_needs_the_secret(client, auth, emails, monkeypatch):
    assert client.post("/jobs/reminders").json()["code"] == "job_disabled"
    monkeypatch.setattr(notifications_api, "settings", JOB)
    assert client.post("/jobs/reminders", headers={"Authorization": "Bearer wrong"}).json()["code"] == "bad_job_secret"
    res = client.post("/jobs/reminders", headers={"Authorization": "Bearer test-cron-secret"})
    assert res.status_code == 200 and res.json()["plants_reminded"] == 0


def test_unsubscribe_link(client, auth, monkeypatch):
    monkeypatch.setattr(notifications_api, "settings", JOB)
    user_id = deps.store.get_user_by_email("gardener@example.com")["id"]
    token = unsubscribe_token(user_id, "s3cret")
    assert user_from_unsubscribe_token(token, "s3cret") == user_id
    assert user_from_unsubscribe_token(token, "other-key") is None
    assert user_from_unsubscribe_token(f"{user_id}.forged", "s3cret") is None

    page = client.get("/notifications/unsubscribe", params={"token": token})
    assert page.status_code == 200 and "unsubscribed" in page.text
    assert client.get("/me/preferences", headers=auth).json()["email_reminders"] is False
    assert client.post("/notifications/unsubscribe", params={"token": "nope.nope"}).status_code == 400


def test_guests_have_no_bell(client):
    guest = {"Authorization": f"Bearer {client.post('/auth/guest').json()['token']}"}
    assert client.get("/notifications", headers=guest).json()["code"] == "account_required"


# Model from Hugging Face -------------------------------------------------------
def test_model_is_downloaded_once_when_missing(tmp_path, monkeypatch):
    calls = []

    def fake_download(repo_id, revision, local_dir, allow_patterns, token):
        calls.append((repo_id, revision, allow_patterns, token))
        for name in deps.REQUIRED_MODEL_FILES:
            (Path(local_dir) / name).write_text("{}")

    import huggingface_hub

    monkeypatch.setattr(huggingface_hub, "snapshot_download", fake_download)
    folder = tmp_path / "v0.4"
    folder.mkdir()
    monkeypatch.setattr(deps, "settings", replace(settings, model_dir=str(folder), hf_model_repo="org/model",
                                                   hf_model_revision="v0.4", hf_token="hf_x"))
    assert deps.ensure_model_files() == str(folder)
    assert deps.ensure_model_files() == str(folder)  # files present now: no second download
    assert calls == [("org/model", "v0.4", ["model.tflite", "*.json"], "hf_x")]
