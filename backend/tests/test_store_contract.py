"""The in-memory Store and PostgresStore must behave the same. Every test here runs on both
(PostgreSQL only when TEST_DATABASE_URL is set; CI sets it)."""
import uuid
from datetime import timedelta

import pytest

from app.schemas import Candidate, ScanResult
from app.store import GARDEN_DEFAULTS, hash_token, now_utc
from tests.conftest import fresh_store


@pytest.fixture(params=["memory", "postgres"])
def store(request, pg_store):
    if request.param == "postgres" and pg_store is None:
        pytest.skip("set TEST_DATABASE_URL to run against PostgreSQL")
    return fresh_store(pg_store if request.param == "postgres" else None)


def make_scan(crop="tomato", plant_id=None, when=None, label="tomato_early_blight", category="disease"):
    top = Candidate(label=label, display_name="Early blight", category=category, confidence=0.9)
    return ScanResult(id=str(uuid.uuid4()), status="diagnosed", crop=crop, created_at=when or now_utc(),
                      photo_count=1, top=top, candidates=[top], plant_id=plant_id)


def test_sessions_are_hashed_and_expire(store):
    user = store.create_user("a@example.com", "correct-horse")
    token = store.new_token(user)
    assert store.user_for_token(token)["id"] == user["id"]
    if hasattr(store, "pool"):
        with store.pool.connection() as conn:
            stored = [bytes(r["token_hash"]) for r in conn.execute("select token_hash from app.sessions")]
        assert stored == [hash_token(token)] and token.encode() not in stored
    store.drop_token(token)
    assert store.user_for_token(token) is None

    days, store.session_days = store.session_days, 0
    try:
        assert store.user_for_token(store.new_token(user)) is None  # expired the moment it was made
    finally:
        store.session_days = days


def test_users_and_google_linking(store):
    assert store.create_user("a@example.com", "correct-horse")
    assert store.create_user("a@example.com", "other-password") is None
    assert store.check_password("a@example.com", "correct-horse")
    assert store.check_password("a@example.com", "wrong-password") is None
    linked = store.google_user("sub-1", "a@example.com")
    assert linked["email"] == "a@example.com" and store.google_user("sub-1", "a@example.com")["id"] == linked["id"]
    fresh = store.google_user("sub-2", "new@example.com")
    assert fresh["hash"] is None and store.get_user_by_email("new@example.com")["id"] == fresh["id"]
    store.set_email_reminders(fresh["id"], False)
    assert store.get_user(fresh["id"])["email_reminders"] is False


def test_scan_changes_need_update_scan(store):
    user = store.create_user("a@example.com", "correct-horse")
    result = make_scan()
    store.save_scan(user["id"], result, [b"jpeg-0", b"jpeg-1"])
    copy = store.get_scan(user["id"], result.id)
    copy.shared_postal_prefix = "L1H"
    assert store.get_scan(user["id"], result.id).shared_postal_prefix is None
    store.update_scan(user["id"], copy)
    assert store.get_scan(user["id"], result.id).shared_postal_prefix == "L1H"
    assert store.get_photo(user["id"], result.id, 1) == b"jpeg-1" and store.get_photo(user["id"], result.id, 2) is None
    assert store.get_photos(user["id"], result.id) == [b"jpeg-0", b"jpeg-1"]
    other = store.create_user("b@example.com", "correct-horse")
    assert store.get_scan(other["id"], result.id) is None and store.get_photo(other["id"], result.id, 0) is None
    assert store.get_scan(user["id"], "not-a-uuid") is None


def test_garden_layout_and_plants(store):
    user = store.create_user("a@example.com", "correct-horse")
    assert store.get_garden(user["id"]) == GARDEN_DEFAULTS
    saved = store.save_garden(user["id"], {"name": "Balcony", "theme": "night", "ground": "stone", "decorations": []})
    assert saved["theme"] == "night" and store.get_garden(user["id"])["decorations"] == []

    a, b, c = (store.create_plant(user["id"], name, "tomato") for name in ("A", "B", "C"))
    assert [p["position"] for p in (a, b, c)] == [0, 1, 2]
    store.reorder_plants(user["id"], [c["id"], "unknown", a["id"], c["id"]])
    assert [p["name"] for p in store.plants_for(user["id"])] == ["C", "A", "B"]
    renamed = store.update_plant(user["id"], b["id"], name="Basil", planter="hanging")
    assert renamed["name"] == "Basil" and renamed["planter"] == "hanging"
    assert store.update_plant(user["id"], b["id"], planter="stone")["name"] == "Basil"
    other = store.create_user("b@example.com", "correct-horse")
    assert store.update_plant(other["id"], b["id"], name="Stolen") is None and store.get_plant(other["id"], b["id"]) is None


def test_deleting_a_plant_unlinks_scans_and_removes_its_notifications(store):
    user = store.create_user("a@example.com", "correct-horse")
    plant = store.create_plant(user["id"], "Tomato", "tomato")
    result = make_scan(plant_id=plant["id"])
    store.save_scan(user["id"], result, [b"jpeg"])
    store.add_notification(user["id"], "plant_update", "Check Tomato", "body", link="/x", plant_id=plant["id"])
    store.add_notification(user["id"], "other", "Hello", "body")
    store.delete_plant(plant["id"])
    assert store.get_scan(user["id"], result.id).plant_id is None
    assert store.scans_for_plant(plant["id"]) == []
    assert [n["title"] for n in store.notifications_for(user["id"])] == ["Hello"]


def test_notifications(store):
    user = store.create_user("a@example.com", "correct-horse")
    first = store.add_notification(user["id"], "plant_update", "One", "body")
    store.add_notification(user["id"], "plant_update", "Two", "body")
    assert store.unread_count(user["id"]) == 2
    assert [n["title"] for n in store.notifications_for(user["id"])] == ["Two", "One"]
    store.mark_read(user["id"], [first["id"], "not-a-uuid"])
    assert store.unread_count(user["id"]) == 1
    store.mark_read(user["id"])
    assert store.unread_count(user["id"]) == 0


def test_reminders_every_interval_until_updated(store):
    user = store.create_user("a@example.com", "correct-horse")
    guest = store.create_guest()
    plant = store.create_plant(user["id"], "Tomato", "tomato")
    store.create_plant(guest["id"], "Guest plant", "tomato")  # guests never get reminders
    start = now_utc()

    assert store.claim_due_plants(start + timedelta(days=13), 14) == []
    [due] = store.claim_due_plants(start + timedelta(days=15), 14)
    assert due["id"] == plant["id"] and due["user"]["email"] == "a@example.com" and due["last_update_at"] <= start
    assert store.claim_due_plants(start + timedelta(days=15), 14) == []  # claimed: no double reminder
    assert store.claim_due_plants(start + timedelta(days=28), 14) == []
    assert len(store.claim_due_plants(start + timedelta(days=30), 14)) == 1  # every 14 days while ignored

    # A new photo check resets the clock.
    store.save_scan(user["id"], make_scan(plant_id=plant["id"], when=start + timedelta(days=35)), [b"jpeg"])
    assert store.claim_due_plants(start + timedelta(days=45), 14) == []
    assert len(store.claim_due_plants(start + timedelta(days=50), 14)) == 1


def test_cleanup_removes_expired_guests_but_keeps_accounts(store):
    user = store.create_user("a@example.com", "correct-horse")
    token = store.new_token(user)
    guest = store.create_guest()
    store.new_token(guest)
    result = make_scan()
    store.save_scan(guest["id"], result, [b"jpeg"])
    removed = store.cleanup(now_utc() + timedelta(days=store.guest_days + 1))
    assert removed == {"sessions": 1, "guests": 1}
    assert store.get_user(guest["id"]) is None and store.get_scan(guest["id"], result.id) is None
    assert store.user_for_token(token)["id"] == user["id"]


def test_claim_guest_moves_scans(store):
    guest = store.create_guest()
    token = store.new_token(guest)
    result = make_scan()
    store.save_scan(guest["id"], result, [b"jpeg"])
    user = store.create_user("a@example.com", "correct-horse")
    assert store.claim_guest(token, user["id"]) == 1
    assert store.get_scan(user["id"], result.id) is not None and store.get_user(guest["id"]) is None
    assert store.claim_guest(store.new_token(user), user["id"]) == 0  # a real account can't be claimed


def test_alerts_requests_and_treatment_changes(store):
    user = store.create_user("a@example.com", "correct-horse")
    store.add_request(user["id"], "crop", "banana", source="user")
    assert [r["name"] for r in store.list_requests()] == ["banana"]
    today = now_utc().date()
    alert = {"id": str(uuid.uuid4()), "crop": "tomato", "label": "tomato_late_blight", "postal_prefix": "L1H",
             "users": 5, "first_report": today, "last_report": today, "status": "pending"}
    store.save_alert(alert)
    store.save_alert({**alert, "status": "approved", "users": 6})
    assert store.get_alert(alert["id"])["status"] == "approved" and len(store.list_alerts()) == 1
    change = {"label": "tomato_late_blight", "version": 2, "changed_by": "admin@example.com", "changed_at": now_utc()}
    store.save_treatment_change("tomato_late_blight", {"summary": "s", "steps": []}, change)
    [saved] = store.treatment_changes()
    assert saved["version"] == 2 and saved["entry"]["summary"] == "s"
