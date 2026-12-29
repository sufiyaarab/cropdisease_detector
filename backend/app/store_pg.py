"""PostgreSQL store (Supabase in production). Same methods as app.store.Store.

Connections come from a small pool. Supabase: use the *Session pooler* connection string
(IPv4), because Render can't reach Supabase's IPv6-only direct connection. Prepared
statements are turned off so the transaction pooler (port 6543) works too.
"""
import copy
import json
import secrets
import uuid
from datetime import date, datetime, timedelta

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from app.photos import DatabasePhotos, PhotoStore
from app.schemas import ScanResult
from app.store import (
    DEMO_ADMIN_EMAIL,
    DEMO_ADMIN_PASSWORD,
    DEMO_EMAIL,
    DEMO_PASSWORD,
    GARDEN_DEFAULTS,
    hash_password,
    hash_token,
    now_utc,
)

USER_COLUMNS = ("id, email, is_guest, password_salt, password_hash, google_sub, role, email_reminders, garden, "
                "created_at, last_emailed_at")
PLANT_COLUMNS = "id, user_id, name, crop, planter, position, created_at, last_reminded_at"


def _user(row: dict | None) -> dict | None:
    if row is None:
        return None
    return {
        "id": str(row["id"]),
        "email": row["email"] or "",
        "is_guest": row["is_guest"],
        "salt": bytes(row["password_salt"]) if row["password_salt"] is not None else b"",
        "hash": bytes(row["password_hash"]) if row["password_hash"] is not None else None,
        "google_sub": row["google_sub"],
        "role": row["role"],
        "email_reminders": row["email_reminders"],
        "garden": row["garden"] or {},
        "created_at": row["created_at"],
        "last_emailed_at": row["last_emailed_at"],
    }


def _plant(row: dict | None) -> dict | None:
    if row is None:
        return None
    return {"id": str(row["id"]), "owner": str(row["user_id"]), "name": row["name"], "crop": row["crop"],
            "planter": row["planter"], "position": row["position"], "created_at": row["created_at"],
            "last_reminded_at": row["last_reminded_at"]}


def _scan_json(result: ScanResult) -> Jsonb:
    return Jsonb(json.loads(result.model_dump_json()))


def _ids(rows) -> dict:
    """uuid columns come back as UUID objects; the app uses strings everywhere."""
    return {k: (str(v) if isinstance(v, uuid.UUID) else v) for k, v in rows.items()}


class PostgresStore:
    def __init__(self, database_url: str, photos: PhotoStore | None = None, session_days: int = 30,
                 guest_days: int = 7, pool_size: int = 4, auto_migrate: bool = True) -> None:
        self.session_days = session_days
        self.guest_days = guest_days
        self.pool = ConnectionPool(
            database_url, min_size=1, max_size=pool_size, open=True, check=ConnectionPool.check_connection,
            kwargs={"row_factory": dict_row, "prepare_threshold": None},
        )
        if auto_migrate:
            from app.db_migrate import migrate

            with self.pool.connection() as conn:
                conn.commit()
                conn.autocommit = True
                try:
                    migrate(conn)
                finally:
                    conn.autocommit = False
        self.photos: PhotoStore = photos or DatabasePhotos(self.pool)

    def close(self) -> None:
        self.pool.close()

    def _one(self, sql: str, params=()) -> dict | None:
        with self.pool.connection() as conn:
            return conn.execute(sql, params).fetchone()

    def _all(self, sql: str, params=()) -> list[dict]:
        with self.pool.connection() as conn:
            return conn.execute(sql, params).fetchall()

    def _run(self, sql: str, params=()) -> int:
        with self.pool.connection() as conn:
            return conn.execute(sql, params).rowcount

    def seed_demo_user(self) -> None:
        self.create_user(DEMO_EMAIL, DEMO_PASSWORD)
        self.create_user(DEMO_ADMIN_EMAIL, DEMO_ADMIN_PASSWORD, role="admin")

    # users ---------------------------------------------------------------
    def create_user(self, email: str, password: str | None, role: str = "gardener") -> dict | None:
        salt = secrets.token_bytes(16)
        row = self._one(
            f"insert into app.users (id, email, password_salt, password_hash, role, garden) "
            f"values (%s, %s, %s, %s, %s, %s) on conflict (email) do nothing returning {USER_COLUMNS}",
            (uuid.uuid4(), email, salt, hash_password(password, salt) if password is not None else None, role,
             Jsonb(GARDEN_DEFAULTS)),
        )
        return _user(row)

    def create_guest(self) -> dict:
        return _user(self._one(f"insert into app.users (id, is_guest, garden) values (%s, true, %s) "
                               f"returning {USER_COLUMNS}", (uuid.uuid4(), Jsonb(GARDEN_DEFAULTS))))

    def get_user(self, user_id: str) -> dict | None:
        return _user(self._one(f"select {USER_COLUMNS} from app.users where id = %s", (user_id,)))

    def get_user_by_email(self, email: str) -> dict | None:
        return _user(self._one(f"select {USER_COLUMNS} from app.users where email = %s", (email,)))

    def check_password(self, email: str, password: str) -> dict | None:
        user = self.get_user_by_email(email)
        if user and user["hash"] is not None and secrets.compare_digest(user["hash"],
                                                                         hash_password(password, user["salt"])):
            return user
        return None

    def google_user(self, sub: str, email: str) -> dict:
        with self.pool.connection() as conn:
            row = conn.execute(f"select {USER_COLUMNS} from app.users where google_sub = %s", (sub,)).fetchone()
            if row:
                return _user(row)
            row = conn.execute(f"update app.users set google_sub = %s where email = %s and not is_guest "
                               f"returning {USER_COLUMNS}", (sub, email)).fetchone()
            if row:
                return _user(row)
            row = conn.execute(f"insert into app.users (id, email, google_sub, garden) values (%s, %s, %s, %s) "
                               f"returning {USER_COLUMNS}", (uuid.uuid4(), email, sub, Jsonb(GARDEN_DEFAULTS)))
            return _user(row.fetchone())

    def set_email_reminders(self, user_id: str, enabled: bool) -> None:
        self._run("update app.users set email_reminders = %s where id = %s", (enabled, user_id))

    # sessions ------------------------------------------------------------
    def new_token(self, user: dict) -> str:
        token = secrets.token_urlsafe(32)
        days = self.guest_days if user["is_guest"] else self.session_days
        self._run("insert into app.sessions (token_hash, user_id, expires_at) values (%s, %s, %s)",
                  (hash_token(token), user["id"], now_utc() + timedelta(days=days)))
        return token

    def user_for_token(self, token: str) -> dict | None:
        cols = ", ".join(f"u.{c.strip()}" for c in USER_COLUMNS.split(","))
        return _user(self._one(f"select {cols} from app.sessions s join app.users u on u.id = s.user_id "
                               f"where s.token_hash = %s and s.expires_at > now()", (hash_token(token),)))

    def drop_token(self, token: str) -> None:
        self._run("delete from app.sessions where token_hash = %s", (hash_token(token),))

    def claim_guest(self, guest_token: str, owner_id: str) -> int:
        guest = self.user_for_token(guest_token)
        if guest is None or not guest["is_guest"]:
            return 0
        with self.pool.connection() as conn:
            moved = conn.execute("update app.scans set user_id = %s where user_id = %s",
                                 (owner_id, guest["id"])).rowcount
            conn.execute("update app.reports set user_id = %s where user_id = %s", (owner_id, guest["id"]))
            conn.execute("update app.requests set user_id = %s where user_id = %s", (owner_id, guest["id"]))
            conn.execute("delete from app.users where id = %s", (guest["id"],))  # sessions go with it
        return moved

    def cleanup(self, now: datetime | None = None) -> dict:
        now = now or now_utc()
        with self.pool.connection() as conn:
            sessions = conn.execute("delete from app.sessions where expires_at <= %s", (now,)).rowcount
            stale = conn.execute(
                "select u.id, coalesce(array_agg(p) filter (where p is not null), '{}') as paths "
                "from app.users u left join app.scans s on s.user_id = u.id "
                "left join lateral unnest(s.photo_paths) p on true "
                "where u.is_guest and u.created_at < %s "
                "and not exists (select 1 from app.sessions x where x.user_id = u.id) group by u.id",
                (now - timedelta(days=self.guest_days),)).fetchall()
            if stale:
                conn.execute("delete from app.users where id = any(%s)", ([r["id"] for r in stale],))
        self.photos.delete([p for r in stale for p in r["paths"]])
        return {"sessions": sessions, "guests": len(stale)}

    # scans ---------------------------------------------------------------
    def save_scan(self, owner_id: str, result: ScanResult, photos: list[bytes]) -> None:
        paths = [f"{owner_id}/{result.id}/{i}.jpg" for i in range(len(photos))]
        for path, data in zip(paths, photos, strict=True):
            self.photos.put(path, data)
        self._run("insert into app.scans (id, user_id, plant_id, crop, status, result, photo_paths, created_at) "
                  "values (%s, %s, %s, %s, %s, %s, %s, %s)",
                  (result.id, owner_id, result.plant_id, result.crop, result.status, _scan_json(result), paths,
                   result.created_at))

    def _scan_row(self, owner_id: str, scan_id: str) -> dict | None:
        try:
            uuid.UUID(scan_id)
        except ValueError:
            return None
        return self._one("select result, photo_paths from app.scans where id = %s and user_id = %s",
                         (scan_id, owner_id))

    def get_scan(self, owner_id: str, scan_id: str) -> ScanResult | None:
        row = self._scan_row(owner_id, scan_id)
        return ScanResult.model_validate(row["result"]) if row else None

    def update_scan(self, owner_id: str, result: ScanResult) -> None:
        self._run("update app.scans set result = %s, plant_id = %s where id = %s and user_id = %s",
                  (_scan_json(result), result.plant_id, result.id, owner_id))

    def get_photo(self, owner_id: str, scan_id: str, index: int) -> bytes | None:
        row = self._scan_row(owner_id, scan_id)
        if row is None or not 0 <= index < len(row["photo_paths"]):
            return None
        return self.photos.get(row["photo_paths"][index])

    def get_photos(self, owner_id: str, scan_id: str) -> list[bytes]:
        row = self._scan_row(owner_id, scan_id)
        return [p for p in (self.photos.get(path) for path in row["photo_paths"]) if p is not None] if row else []

    def scans_for_plant(self, plant_id: str) -> list[ScanResult]:
        rows = self._all("select result from app.scans where plant_id = %s order by created_at desc", (plant_id,))
        return [ScanResult.model_validate(r["result"]) for r in rows]

    # plants --------------------------------------------------------------
    def create_plant(self, owner_id: str, name: str, crop: str) -> dict:
        return _plant(self._one(
            f"insert into app.plants (id, user_id, name, crop, position) values (%s, %s, %s, %s, "
            f"(select coalesce(max(position), -1) + 1 from app.plants where user_id = %s)) returning {PLANT_COLUMNS}",
            (uuid.uuid4(), owner_id, name, crop, owner_id)))

    def get_plant(self, owner_id: str, plant_id: str) -> dict | None:
        try:
            uuid.UUID(plant_id)
        except ValueError:
            return None
        return _plant(self._one(f"select {PLANT_COLUMNS} from app.plants where id = %s and user_id = %s",
                                (plant_id, owner_id)))

    def plants_for(self, owner_id: str) -> list[dict]:
        return [_plant(r) for r in self._all(f"select {PLANT_COLUMNS} from app.plants where user_id = %s "
                                             f"order by position, created_at", (owner_id,))]

    def update_plant(self, owner_id: str, plant_id: str, **fields) -> dict | None:
        if self.get_plant(owner_id, plant_id) is None:
            return None
        return _plant(self._one(
            f"update app.plants set name = coalesce(%s, name), planter = coalesce(%s, planter) "
            f"where id = %s and user_id = %s returning {PLANT_COLUMNS}",
            (fields.get("name"), fields.get("planter"), plant_id, owner_id)))

    def reorder_plants(self, owner_id: str, plant_ids: list[str]) -> None:
        mine = self.plants_for(owner_id)
        known = {p["id"] for p in mine}
        order = list(dict.fromkeys(i for i in plant_ids if i in known))
        order += [p["id"] for p in mine if p["id"] not in order]
        if order:
            self._run("update app.plants p set position = o.position from "
                      "unnest(%s::uuid[], %s::int[]) as o(id, position) where p.id = o.id and p.user_id = %s",
                      (order, list(range(len(order))), owner_id))

    def delete_plant(self, plant_id: str) -> None:
        with self.pool.connection() as conn:
            # The plant link lives in both the column and the stored result; clear both.
            conn.execute("update app.scans set plant_id = null, result = jsonb_set(result, '{plant_id}', 'null') "
                         "where plant_id = %s", (plant_id,))
            conn.execute("delete from app.plants where id = %s", (plant_id,))  # notifications go with it

    # garden --------------------------------------------------------------
    def get_garden(self, owner_id: str) -> dict:
        row = self._one("select garden from app.users where id = %s", (owner_id,))
        return {**GARDEN_DEFAULTS, **((row or {}).get("garden") or {})}

    def save_garden(self, owner_id: str, garden: dict) -> dict:
        self._run("update app.users set garden = %s where id = %s", (Jsonb(garden), owner_id))
        return self.get_garden(owner_id)

    # outbreak reports ----------------------------------------------------
    def add_report(self, user_id: str, scan_id: str, crop: str, label: str, postal_prefix: str) -> dict:
        row = self._one("insert into app.reports (user_id, scan_id, crop, label, postal_prefix, reported_on) "
                        "values (%s, %s, %s, %s, %s, %s) "
                        "returning user_id, scan_id, crop, label, postal_prefix, reported_on",
                        (user_id, scan_id, crop, label, postal_prefix, now_utc().date()))
        return _ids(row)

    def recent_reports(self, days: int, today: date | None = None) -> list[dict]:
        since = (today or now_utc().date()) - timedelta(days=days)
        rows = self._all("select user_id, scan_id, crop, label, postal_prefix, reported_on from app.reports "
                         "where reported_on >= %s", (since,))
        return [_ids(r) for r in rows]

    # requests ------------------------------------------------------------
    def add_request(self, user_id: str, kind: str, name: str, source: str, scan_id: str | None = None) -> dict:
        row = self._one("insert into app.requests (id, user_id, kind, name, source, scan_id) "
                        "values (%s, %s, %s, %s, %s, %s) returning id, user_id, kind, name, source, scan_id, "
                        "created_at", (uuid.uuid4(), user_id, kind, name, source, scan_id))
        return _ids(row)

    def list_requests(self) -> list[dict]:
        return [_ids(r) for r in self._all("select id, user_id, kind, name, source, scan_id, created_at "
                                           "from app.requests order by created_at")]

    # area alerts ---------------------------------------------------------
    ALERT_COLUMNS = "id, crop, label, postal_prefix, users, first_report, last_report, status"

    def list_alerts(self) -> list[dict]:
        return [_ids(r) for r in self._all(f"select {self.ALERT_COLUMNS} from app.alerts order by created_at")]

    def get_alert(self, alert_id: str) -> dict | None:
        try:
            uuid.UUID(alert_id)
        except ValueError:
            return None
        row = self._one(f"select {self.ALERT_COLUMNS} from app.alerts where id = %s", (alert_id,))
        return _ids(row) if row else None

    def save_alert(self, alert: dict) -> dict:
        row = self._one(
            f"insert into app.alerts ({self.ALERT_COLUMNS}) values (%(id)s, %(crop)s, %(label)s, %(postal_prefix)s, "
            f"%(users)s, %(first_report)s, %(last_report)s, %(status)s) on conflict (id) do update set "
            f"users = excluded.users, first_report = excluded.first_report, last_report = excluded.last_report, "
            f"status = excluded.status returning {self.ALERT_COLUMNS}", alert)
        return _ids(row)

    # treatment table edits -----------------------------------------------
    def save_treatment_change(self, label: str, entry: dict, change: dict) -> None:
        self._run("insert into app.treatment_changes (label, version, entry, changed_by, changed_at) "
                  "values (%s, %s, %s, %s, %s)",
                  (label, change["version"], Jsonb(json.loads(json.dumps(entry, default=str))), change["changed_by"],
                   change["changed_at"]))

    def treatment_changes(self) -> list[dict]:
        rows = self._all("select label, version, entry, changed_by, changed_at from app.treatment_changes order by id")
        return [copy.deepcopy(dict(r)) for r in rows]

    # notifications -------------------------------------------------------
    NOTE_COLUMNS = "id, user_id, kind, title, body, link, plant_id, created_at, read_at"

    def add_notification(self, user_id: str, kind: str, title: str, body: str, link: str | None = None,
                         plant_id: str | None = None) -> dict:
        row = self._one(f"insert into app.notifications (id, user_id, kind, title, body, link, plant_id) "
                        f"values (%s, %s, %s, %s, %s, %s, %s) returning {self.NOTE_COLUMNS}",
                        (uuid.uuid4(), user_id, kind, title, body, link, plant_id))
        return _ids(row)

    def notifications_for(self, user_id: str, limit: int = 30) -> list[dict]:
        rows = self._all(f"select {self.NOTE_COLUMNS} from app.notifications where user_id = %s "
                         f"order by created_at desc limit %s", (user_id, limit))
        return [_ids(r) for r in rows]

    def unread_count(self, user_id: str) -> int:
        return self._one("select count(*) as n from app.notifications where user_id = %s and read_at is null",
                         (user_id,))["n"]

    def mark_read(self, user_id: str, ids: list[str] | None = None) -> None:
        if ids is None:
            self._run("update app.notifications set read_at = now() where user_id = %s and read_at is null",
                      (user_id,))
            return
        valid = []
        for i in ids:
            try:
                valid.append(uuid.UUID(i))
            except ValueError:
                continue
        if valid:
            self._run("update app.notifications set read_at = now() "
                      "where user_id = %s and read_at is null and id = any(%s)", (user_id, valid))

    # bi-weekly reminders -------------------------------------------------
    def claim_due_plants(self, now: datetime, interval_days: int) -> list[dict]:
        cutoff = now - timedelta(days=interval_days)
        cols = ", ".join(f"p.{c.strip()}" for c in PLANT_COLUMNS.split(","))
        with self.pool.connection() as conn:
            rows = conn.execute(
                f"""
                with activity as (
                  select p.id, greatest(p.created_at, coalesce(max(s.created_at), p.created_at)) as last_update_at
                  from app.plants p
                  join app.users u on u.id = p.user_id and not u.is_guest
                  left join app.scans s on s.plant_id = p.id
                  group by p.id
                ), due as (
                  select p.id, a.last_update_at from app.plants p join activity a on a.id = p.id
                  where greatest(a.last_update_at, coalesce(p.last_reminded_at, a.last_update_at)) <= %(cutoff)s
                  for update of p skip locked
                )
                update app.plants p set last_reminded_at = %(now)s from due
                where p.id = due.id and (p.last_reminded_at is null or p.last_reminded_at <= %(cutoff)s)
                returning {cols}, due.last_update_at
                """, {"cutoff": cutoff, "now": now}).fetchall()
            owners = {r["user_id"] for r in rows}
            users = {str(u["id"]): _user(u) for u in conn.execute(
                f"select {USER_COLUMNS} from app.users where id = any(%s)", (list(owners),)).fetchall()}
        due = [{**_plant(r), "last_update_at": r["last_update_at"], "user": users[str(r["user_id"])]} for r in rows]
        return sorted(due, key=lambda p: (p["owner"], p["position"]))

    def mark_emailed(self, user_id: str, at: datetime) -> None:
        self._run("update app.users set last_emailed_at = %s where id = %s", (at, user_id))
