"""Area alert rule (ER-11, E14).

An alert is proposed when at least `min_users` DIFFERENT users shared the same
diagnosis (label) in the same postal prefix within `window_days`. Only opt-in
shared scans count, and they hold label + date + postal prefix only, never GPS.
A proposed alert is never shown to anyone until an administrator approves it.

One user scanning the same plant ten times counts once, so a single worried
gardener cannot trigger an alert.
"""
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta


@dataclass(frozen=True)
class Proposed:
    crop: str
    label: str
    postal_prefix: str
    users: int
    first_report: date
    last_report: date


def _day(value: datetime | date) -> date:
    return value.date() if isinstance(value, datetime) else value


def propose_alerts(reports: list[dict], today: date, min_users: int, window_days: int) -> list[Proposed]:
    """reports: dicts with user_id, crop, label, postal_prefix, reported_on (as kept by Store.add_report)."""
    start = today - timedelta(days=window_days - 1)  # window_days calendar days, today included
    groups: dict[tuple[str, str, str], dict[str, date]] = defaultdict(dict)
    for r in reports:
        day = _day(r["reported_on"])
        if start <= day <= today:
            users = groups[(r["crop"], r["label"], r["postal_prefix"])]
            users[r["user_id"]] = max(day, users.get(r["user_id"], day))
    found = []
    for (crop, label, prefix), users in groups.items():
        if len(users) >= min_users:
            days = sorted(users.values())
            found.append(Proposed(crop, label, prefix, len(users), days[0], days[-1]))
    return sorted(found, key=lambda p: (p.postal_prefix, p.label))
