"""Where the app keeps its data.

Two stores implement the same methods:

  Store           (this file) in memory. Used for local development and tests. Wiped on restart.
  PostgresStore   (app/store_pg.py) Supabase / any PostgreSQL. Used when DATABASE_URL is set.

Routes only call the methods below, never a store's internals, so both stores behave the same.
tests/test_store_contract.py runs the same checks against both.
"""
import copy
import hashlib
import itertools
import secrets
import uuid
from datetime import date, datetime, timedelta, timezone

from app.schemas import ScanResult


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def hash_password(password: str, salt: bytes) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 200_000)


def hash_token(token: str) -> bytes:
    """Session tokens are stored hashed, so a leaked database can't be used to sign in."""
    return hashlib.sha256(token.encode()).digest()


# Ready-made accounts for local testing. The same values are in frontend/src/pages/LoginPage.tsx.
# Only created when SEED_DEMO_USER=true (never in production).
DEMO_EMAIL = "demo@example.com"
DEMO_PASSWORD = "demo-password"
DEMO_ADMIN_EMAIL = "admin@example.com"
DEMO_ADMIN_PASSWORD = "admin-password"

GARDEN_DEFAULTS = {"name": "", "theme": "meadow", "ground": "grass", "decorations": ["fence", "flowers"]}


def last_activity(plant: dict, scans: list[ScanResult]) -> datetime:
    """When the plant was last updated: its newest photo check, or when it was saved."""
    return max([plant["created_at"], *(s.created_at for s in scans)])


class Store:
    def __init__(self, session_days: int = 30, guest_days: int = 7) -> None:
        self.session_days = session_days
        self.guest_days = guest_days
        self._users: dict[str, dict] = {}  # user id -> user
        self._tokens: dict[bytes, dict] = {}  # token hash -> {user_id, expires_at}
        self._scans: dict[str, dict] = {}  # scan id -> {owner, result, photos}
        self._plants: dict[str, dict] = {}  # plant id -> plant
        self._reports: list[dict] = []  # outbreak reports shared from scans
        self._requests: list[dict] = []  # requests for unsupported plants or problems (ER-13)
        self._alerts: dict[str, dict] = {}  # alert id -> area alert under or after admin review (ER-11)
        self._notifications: dict[str, dict] = {}  # notification id -> notification
        self._treatments: list[dict] = []  # administrator edits to the treatment table, oldest first
        self._seq = itertools.count()  # tie-breaker: clocks on Windows can give two items the same timestamp

    def seed_demo_user(self) -> None:
        self.create_user(DEMO_EMAIL, DEMO_PASSWORD)
        self.create_user(DEMO_ADMIN_EMAIL, DEMO_ADMIN_PASSWORD, role="admin")

    # users ---------------------------------------------------------------
    def _new_user(self, email: str, is_guest: bool, password: str | None, role: str) -> dict:
        salt = secrets.token_bytes(16)
        return {
            "id": str(uuid.uuid4()),
            "email": email,
            "is_guest": is_guest,
            "salt": salt,
            "hash": hash_password(password, salt) if password is not None else None,
            "google_sub": None,
            "role": role,
            "email_reminders": True,
            "garden": copy.deepcopy(GARDEN_DEFAULTS),
            "created_at": now_utc(),
            "last_emailed_at": None,
        }

    def create_user(self, email: str, password: str | None, role: str = "gardener") -> dict | None:
        """password=None makes an account that can only sign in with Google. None if the email is taken."""
        if self.get_user_by_email(email):
            return None
        user = self._new_user(email, False, password, role)
        self._users[user["id"]] = user
        return user

    def create_guest(self) -> dict:
        """A temporary user for people who try the app without an account. They can scan, not save plants."""
        user = self._new_user("", True, None, "gardener")
        self._users[user["id"]] = user
        return user

    def get_user(self, user_id: str) -> dict | None:
        return self._users.get(user_id)

    def get_user_by_email(self, email: str) -> dict | None:
        return next((u for u in self._users.values() if not u["is_guest"] and u["email"] == email), None)

    def check_password(self, email: str, password: str) -> dict | None:
        user = self.get_user_by_email(email)
        if user and user["hash"] is not None and secrets.compare_digest(user["hash"],
                                                                         hash_password(password, user["salt"])):
            return user
        return None

    def google_user(self, sub: str, email: str) -> dict:
        """Finds or creates the account for a Google sign-in. Google has verified the email, so an
        existing account with the same email is linked to this Google account."""
        for user in self._users.values():
            if user["google_sub"] == sub:
                return user
        user = self.get_user_by_email(email) or self.create_user(email, None)
        user["google_sub"] = sub
        return user

    def set_email_reminders(self, user_id: str, enabled: bool) -> None:
        self._users[user_id]["email_reminders"] = enabled

    # sessions ------------------------------------------------------------
    def new_token(self, user: dict) -> str:
        token = secrets.token_urlsafe(32)
        days = self.guest_days if user["is_guest"] else self.session_days
        self._tokens[hash_token(token)] = {"user_id": user["id"], "expires_at": now_utc() + timedelta(days=days)}
        return token

    def user_for_token(self, token: str) -> dict | None:
        session = self._tokens.get(hash_token(token))
        if session is None or session["expires_at"] <= now_utc():
            return None
        return self._users.get(session["user_id"])

    def drop_token(self, token: str) -> None:
        self._tokens.pop(hash_token(token), None)

    def claim_guest(self, guest_token: str, owner_id: str) -> int:
        """Moves a guest's scans and reports to a real account after they sign up or log in.
        Returns how many scans moved. Unknown or non-guest tokens move nothing."""
        guest = self.user_for_token(guest_token)
        if guest is None or not guest["is_guest"]:
            return 0
        moved = 0
        for scan in self._scans.values():
            if scan["owner"] == guest["id"]:
                scan["owner"] = owner_id
                moved += 1
        for item in [*self._reports, *self._requests]:
            if item["user_id"] == guest["id"]:
                item["user_id"] = owner_id
        self._delete_user(guest["id"])
        return moved

    def _delete_user(self, user_id: str) -> None:
        self._users.pop(user_id, None)
        self._tokens = {h: s for h, s in self._tokens.items() if s["user_id"] != user_id}
        self._scans = {i: s for i, s in self._scans.items() if s["owner"] != user_id}
        self._notifications = {i: n for i, n in self._notifications.items() if n["user_id"] != user_id}

    def cleanup(self, now: datetime | None = None) -> dict:
        """Removes expired sessions and guests whose sessions have all expired (with their scans)."""
        now = now or now_utc()
        before = len(self._tokens)
        self._tokens = {h: s for h, s in self._tokens.items() if s["expires_at"] > now}
        active = {s["user_id"] for s in self._tokens.values()}
        stale = [u["id"] for u in self._users.values()
                 if u["is_guest"] and u["id"] not in active and u["created_at"] < now - timedelta(days=self.guest_days)]
        for user_id in stale:
            self._delete_user(user_id)
        return {"sessions": before - len(self._tokens), "guests": len(stale)}

    # scans ---------------------------------------------------------------
    def save_scan(self, owner_id: str, result: ScanResult, photos: list[bytes]) -> None:
        self._scans[result.id] = {"owner": owner_id, "result": result.model_copy(deep=True), "photos": list(photos)}

    def get_scan(self, owner_id: str, scan_id: str) -> ScanResult | None:
        scan = self._scans.get(scan_id)
        return scan["result"].model_copy(deep=True) if scan and scan["owner"] == owner_id else None

    def update_scan(self, owner_id: str, result: ScanResult) -> None:
        """Saves changes to a stored scan (linked plant, shared postal area, AI focus)."""
        scan = self._scans.get(result.id)
        if scan and scan["owner"] == owner_id:
            scan["result"] = result.model_copy(deep=True)

    def get_photo(self, owner_id: str, scan_id: str, index: int) -> bytes | None:
        scan = self._scans.get(scan_id)
        if scan is None or scan["owner"] != owner_id or not 0 <= index < len(scan["photos"]):
            return None
        return scan["photos"][index]

    def get_photos(self, owner_id: str, scan_id: str) -> list[bytes]:
        scan = self._scans.get(scan_id)
        return list(scan["photos"]) if scan and scan["owner"] == owner_id else []

    def scans_for_plant(self, plant_id: str) -> list[ScanResult]:
        found = [s["result"].model_copy(deep=True) for s in self._scans.values() if s["result"].plant_id == plant_id]
        return sorted(found, key=lambda r: r.created_at, reverse=True)

    # plants --------------------------------------------------------------
    def create_plant(self, owner_id: str, name: str, crop: str) -> dict:
        mine = self.plants_for(owner_id)
        plant = {"id": str(uuid.uuid4()), "owner": owner_id, "name": name, "crop": crop, "created_at": now_utc(),
                 "planter": "terracotta", "position": max((p["position"] for p in mine), default=-1) + 1,
                 "last_reminded_at": None}
        self._plants[plant["id"]] = plant
        return dict(plant)

    def get_plant(self, owner_id: str, plant_id: str) -> dict | None:
        plant = self._plants.get(plant_id)
        return dict(plant) if plant and plant["owner"] == owner_id else None

    def plants_for(self, owner_id: str) -> list[dict]:
        """In garden order (the order the owner arranged them in), oldest first for ties."""
        mine = [dict(p) for p in self._plants.values() if p["owner"] == owner_id]
        return sorted(mine, key=lambda p: (p["position"], p["created_at"]))

    def update_plant(self, owner_id: str, plant_id: str, **fields) -> dict | None:
        """Changes name and/or planter. Unknown fields are ignored."""
        plant = self._plants.get(plant_id)
        if plant is None or plant["owner"] != owner_id:
            return None
        plant.update({k: v for k, v in fields.items() if k in ("name", "planter") and v is not None})
        return dict(plant)

    def reorder_plants(self, owner_id: str, plant_ids: list[str]) -> None:
        """Garden layout: plants listed get positions 0, 1, 2... in that order; the rest follow."""
        mine = self.plants_for(owner_id)
        known = {p["id"] for p in mine}
        order = list(dict.fromkeys(i for i in plant_ids if i in known))
        order += [p["id"] for p in mine if p["id"] not in order]
        for position, plant_id in enumerate(order):
            self._plants[plant_id]["position"] = position

    def delete_plant(self, plant_id: str) -> None:
        self._plants.pop(plant_id, None)
        for scan in self._scans.values():
            if scan["result"].plant_id == plant_id:
                scan["result"].plant_id = None
        self._notifications = {i: n for i, n in self._notifications.items() if n["plant_id"] != plant_id}

    # garden --------------------------------------------------------------
    def get_garden(self, owner_id: str) -> dict:
        return {**GARDEN_DEFAULTS, **copy.deepcopy(self._users[owner_id]["garden"])}

    def save_garden(self, owner_id: str, garden: dict) -> dict:
        self._users[owner_id]["garden"] = copy.deepcopy(garden)
        return self.get_garden(owner_id)

    # outbreak reports ----------------------------------------------------
    def add_report(self, user_id: str, scan_id: str, crop: str, label: str, postal_prefix: str) -> dict:
        """Only the label, crop, date and the first 3 characters of the postal code are kept. Never an address."""
        report = {"user_id": user_id, "scan_id": scan_id, "crop": crop, "label": label,
                  "postal_prefix": postal_prefix, "reported_on": now_utc().date()}
        self._reports.append(report)
        return dict(report)

    def recent_reports(self, days: int, today: date | None = None) -> list[dict]:
        since = (today or now_utc().date()) - timedelta(days=days)
        return [dict(r) for r in self._reports if r["reported_on"] >= since]

    # requests for unsupported plants or problems (ER-13) --------------------
    def add_request(self, user_id: str, kind: str, name: str, source: str, scan_id: str | None = None) -> dict:
        item = {"id": str(uuid.uuid4()), "user_id": user_id, "kind": kind, "name": name, "source": source,
                "scan_id": scan_id, "created_at": now_utc()}
        self._requests.append(item)
        return dict(item)

    def list_requests(self) -> list[dict]:
        return [dict(r) for r in self._requests]

    # area alerts (ER-11) -------------------------------------------------
    def list_alerts(self) -> list[dict]:
        return [dict(a) for a in self._alerts.values()]

    def get_alert(self, alert_id: str) -> dict | None:
        alert = self._alerts.get(alert_id)
        return dict(alert) if alert else None

    def save_alert(self, alert: dict) -> dict:
        """Creates or replaces an alert (keyed by its id)."""
        self._alerts[alert["id"]] = dict(alert)
        return dict(alert)

    # treatment table edits (ER-05) ---------------------------------------
    def save_treatment_change(self, label: str, entry: dict, change: dict) -> None:
        self._treatments.append({"label": label, "entry": copy.deepcopy(entry), **change})

    def treatment_changes(self) -> list[dict]:
        return copy.deepcopy(self._treatments)

    # notifications -------------------------------------------------------
    def add_notification(self, user_id: str, kind: str, title: str, body: str, link: str | None = None,
                         plant_id: str | None = None) -> dict:
        item = {"id": str(uuid.uuid4()), "user_id": user_id, "kind": kind, "title": title, "body": body,
                "link": link, "plant_id": plant_id, "created_at": now_utc(), "read_at": None, "_seq": next(self._seq)}
        self._notifications[item["id"]] = item
        return {k: v for k, v in item.items() if k != "_seq"}

    def notifications_for(self, user_id: str, limit: int = 30) -> list[dict]:
        mine = [dict(n) for n in self._notifications.values() if n["user_id"] == user_id]
        mine.sort(key=lambda n: (n["created_at"], n["_seq"]), reverse=True)
        return [{k: v for k, v in n.items() if k != "_seq"} for n in mine[:limit]]

    def unread_count(self, user_id: str) -> int:
        return sum(1 for n in self._notifications.values() if n["user_id"] == user_id and n["read_at"] is None)

    def mark_read(self, user_id: str, ids: list[str] | None = None) -> None:
        """Marks the given notifications (or all of them, when ids is None) as read."""
        for n in self._notifications.values():
            if n["user_id"] == user_id and n["read_at"] is None and (ids is None or n["id"] in ids):
                n["read_at"] = now_utc()

    # bi-weekly reminders -------------------------------------------------
    def claim_due_plants(self, now: datetime, interval_days: int) -> list[dict]:
        """Plants of registered users not updated or reminded about for `interval_days`.

        Each returned plant is marked reminded at `now` in the same step, so two job runs at the
        same time never remind twice. Returns plant dicts with "last_update_at" and "user" added.
        """
        cutoff = now - timedelta(days=interval_days)
        due = []
        for plant in self._plants.values():
            user = self._users.get(plant["owner"])
            if user is None or user["is_guest"]:
                continue
            updated = last_activity(plant, self.scans_for_plant(plant["id"]))
            if max(updated, plant["last_reminded_at"] or updated) <= cutoff:
                plant["last_reminded_at"] = now
                due.append({**plant, "last_update_at": updated, "user": dict(user)})
        return sorted(due, key=lambda p: (p["owner"], p["position"]))

    def mark_emailed(self, user_id: str, at: datetime) -> None:
        self._users[user_id]["last_emailed_at"] = at
