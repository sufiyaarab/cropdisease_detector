import hashlib
import secrets
import uuid
from datetime import date, datetime, timedelta, timezone

from app.schemas import ScanResult


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _hash(password: str, salt: bytes) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 200_000)


# Ready-made account for local testing, because accounts are wiped on every restart.
# The same values are in frontend/src/pages/LoginPage.tsx.
DEMO_EMAIL = "demo@example.com"
DEMO_PASSWORD = "demo-password"
# Ready-made administrator for local testing (treatment reviews, plant requests, alert reviews).
DEMO_ADMIN_EMAIL = "admin@example.com"
DEMO_ADMIN_PASSWORD = "admin-password"


class Store:
    def __init__(self) -> None:
        self.users: dict[str, dict] = {}  # key -> user. Key is the email, or "guest:<id>" for guests
        self.tokens: dict[str, str] = {}  # token -> user key
        self.scans: dict[str, dict] = {}  # scan id -> {owner, result, photos}
        self.plants: dict[str, dict] = {}  # plant id -> plant
        self.reports: list[dict] = []  # outbreak reports shared from scans
        self.requests: list[dict] = []  # requests for unsupported plants or problems (ER-13)
        self.alerts: dict[str, dict] = {}  # alert id -> area alert waiting for or after admin review (ER-11)

    def seed_demo_user(self) -> None:
        self.create_user(DEMO_EMAIL, DEMO_PASSWORD)
        self.create_user(DEMO_ADMIN_EMAIL, DEMO_ADMIN_PASSWORD, role="admin")

    # users ---------------------------------------------------------------
    def create_user(self, email: str, password: str | None, role: str = "gardener") -> dict | None:
        """password=None makes an account that can only sign in with Google."""
        if email in self.users:
            return None
        salt = secrets.token_bytes(16)
        user = {
            "id": str(uuid.uuid4()),
            "email": email,
            "is_guest": False,
            "salt": salt,
            "hash": _hash(password, salt) if password is not None else None,
            "google_sub": None,
            "role": role,
        }
        self.users[email] = user
        return user

    def create_guest(self) -> dict:
        """A temporary user for people who try the app without an account. They can scan, not save plants."""
        guest_id = str(uuid.uuid4())
        user = {"id": guest_id, "email": "", "is_guest": True, "salt": b"", "hash": None, "google_sub": None,
                "role": "gardener"}
        self.users[f"guest:{guest_id}"] = user
        return user

    def check_password(self, email: str, password: str) -> dict | None:
        user = self.users.get(email)
        if user and user["hash"] is not None and secrets.compare_digest(user["hash"], _hash(password, user["salt"])):
            return user
        return None

    def google_user(self, sub: str, email: str) -> dict:
        """Finds or creates the account for a Google sign-in. Google has verified the email, so an
        existing account with the same email is linked to this Google account."""
        for user in self.users.values():
            if user["google_sub"] == sub:
                return user
        user = self.users.get(email) or self.create_user(email, None)
        user["google_sub"] = sub
        return user

    def _key(self, user: dict) -> str:
        return f"guest:{user['id']}" if user["is_guest"] else user["email"]

    def new_token(self, user: dict) -> str:
        token = secrets.token_urlsafe(32)
        self.tokens[token] = self._key(user)
        return token

    def user_for_token(self, token: str) -> dict | None:
        return self.users.get(self.tokens.get(token, ""))

    def drop_token(self, token: str) -> None:
        self.tokens.pop(token, None)

    def claim_guest(self, guest_token: str, owner_id: str) -> int:
        """Moves a guest's scans and reports to a real account after they sign up or log in.
        Returns how many scans moved. Unknown or non-guest tokens move nothing."""
        guest = self.user_for_token(guest_token)
        if guest is None or not guest["is_guest"]:
            return 0
        moved = 0
        for scan in self.scans.values():
            if scan["owner"] == guest["id"]:
                scan["owner"] = owner_id
                moved += 1
        for item in [*self.reports, *self.requests]:
            if item["user_id"] == guest["id"]:
                item["user_id"] = owner_id
        self.drop_token(guest_token)
        self.users.pop(self._key(guest), None)
        return moved

    # scans ---------------------------------------------------------------
    def save_scan(self, owner_id: str, result: ScanResult, photos: list[bytes]) -> None:
        self.scans[result.id] = {"owner": owner_id, "result": result, "photos": photos}

    def get_scan(self, owner_id: str, scan_id: str) -> dict | None:
        scan = self.scans.get(scan_id)
        return scan if scan and scan["owner"] == owner_id else None

    def scans_for_plant(self, plant_id: str) -> list[ScanResult]:
        found = [s["result"] for s in self.scans.values() if s["result"].plant_id == plant_id]
        return sorted(found, key=lambda r: r.created_at, reverse=True)

    # plants --------------------------------------------------------------
    def create_plant(self, owner_id: str, name: str, crop: str) -> dict:
        plant = {"id": str(uuid.uuid4()), "owner": owner_id, "name": name, "crop": crop, "created_at": _now()}
        self.plants[plant["id"]] = plant
        return plant

    def get_plant(self, owner_id: str, plant_id: str) -> dict | None:
        plant = self.plants.get(plant_id)
        return plant if plant and plant["owner"] == owner_id else None

    def plants_for(self, owner_id: str) -> list[dict]:
        mine = [p for p in self.plants.values() if p["owner"] == owner_id]
        return sorted(mine, key=lambda p: p["created_at"], reverse=True)

    def delete_plant(self, plant_id: str) -> None:
        self.plants.pop(plant_id, None)
        for scan in self.scans.values():
            if scan["result"].plant_id == plant_id:
                scan["result"].plant_id = None

    # outbreak reports ----------------------------------------------------
    def add_report(self, user_id: str, scan_id: str, crop: str, label: str, postal_prefix: str) -> dict:
        """Only the label, crop, date and the first 3 characters of the postal code are kept. Never an address."""
        report = {
            "user_id": user_id,
            "scan_id": scan_id,
            "crop": crop,
            "label": label,
            "postal_prefix": postal_prefix,
            "reported_on": _now().date(),
        }
        self.reports.append(report)
        return report

    def recent_reports(self, days: int, today: date | None = None) -> list[dict]:
        since = (today or _now().date()) - timedelta(days=days)
        return [r for r in self.reports if r["reported_on"] >= since]

    # requests for unsupported plants or problems (ER-13) --------------------
    def add_request(self, user_id: str, kind: str, name: str, source: str, scan_id: str | None = None) -> dict:
        item = {"id": str(uuid.uuid4()), "user_id": user_id, "kind": kind, "name": name, "source": source,
                "scan_id": scan_id, "created_at": _now()}
        self.requests.append(item)
        return item
