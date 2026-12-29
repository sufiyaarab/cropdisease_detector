"""Bi-weekly plant update reminders.

Run once a day (POST /jobs/reminders, called by .github/workflows/reminders.yml). Each run:

  1. Finds plants with no new photo and no reminder for REMINDER_INTERVAL_DAYS (14) days.
     Claiming a plant marks it reminded in the same database step, so a run that is retried or
     overlaps another never reminds twice.
  2. Adds an in-app notification per plant (the bell in the top bar).
  3. Sends each person ONE summary email listing all their due plants, unless they turned
     email reminders off. A failed email is logged and counted; the in-app reminder still stands.
  4. Cleans up expired sessions and old guest scans, which keeps the free database small.

A plant someone keeps updating is never reminded about. One left alone gets a reminder every
two weeks until it gets a new photo.
"""
import base64
import hashlib
import hmac
import html
import logging
import secrets
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from string import Template

from app.notify.email import Email, EmailSender
from app.store import now_utc

log = logging.getLogger("uvicorn.error")
_fallback_secret = secrets.token_bytes(32)


def _key(secret_key: str) -> bytes:
    return secret_key.encode() if secret_key else _fallback_secret


def unsubscribe_token(user_id: str, secret_key: str) -> str:
    """Signed, so nobody can turn off someone else's emails by guessing a link."""
    sig = hmac.new(_key(secret_key), f"unsubscribe:{user_id}".encode(), hashlib.sha256).digest()
    return f"{user_id}.{base64.urlsafe_b64encode(sig[:18]).decode()}"


def user_from_unsubscribe_token(token: str, secret_key: str) -> str | None:
    user_id, _, _ = token.partition(".")
    return user_id if user_id and hmac.compare_digest(unsubscribe_token(user_id, secret_key), token) else None


TEMPLATE = Template((Path(__file__).parent / "templates" / "reminder.html").read_text())


def reminder_email(user: dict, plants: list[dict], settings) -> Email:
    count = len(plants)
    subject = f"Time to check on {plants[0]['name']}" if count == 1 else f"Time to check on your {count} plants"
    token = unsubscribe_token(user["id"], settings.secret_key)
    unsubscribe = f"{settings.api_public_url}/notifications/unsubscribe?token={token}"
    garden = f"{settings.app_url}/plants"
    days = settings.reminder_interval_days
    lines = [f"- {p['name']}: {settings.app_url}/plants/{p['id']}" for p in plants]
    text = (f"Hi,\n\nIt's been {days} days or more since these plants had a new photo check:\n\n"
            + "\n".join(lines)
            + "\n\nTaking a new photo keeps each plant's care plan up to date and helps catch problems early.\n"
            + f"All your plants: {garden}\n\nCrop Disease Monitor\n\n"
            + "If this landed in Promotions or Spam, move it to your inbox so the next reminder arrives there too.\n"
            + f"Turn off these emails: {unsubscribe}\n")
    links = [(html.escape(settings.app_url + "/plants/" + p["id"]), html.escape(p["name"])) for p in plants]
    items = "".join(f'<li style="margin:4px 0"><a href="{url}" style="color:#23522c">{name}</a></li>'
                    for url, name in links)
    body = TEMPLATE.substitute(subject=html.escape(subject), days=days, items=items, garden_url=html.escape(garden),
                               unsubscribe_url=html.escape(unsubscribe))
    return Email(to=user["email"], subject=subject, text=text, html=body, unsubscribe_url=unsubscribe)


def run_reminders(store, sender: EmailSender, settings, now: datetime | None = None) -> dict:
    now = now or now_utc()
    due = store.claim_due_plants(now, settings.reminder_interval_days)
    by_user: dict[str, list[dict]] = defaultdict(list)
    for plant in due:
        by_user[plant["owner"]].append(plant)
        days = (now - plant["last_update_at"]).days
        store.add_notification(
            plant["owner"], "plant_update", f"Time to check on {plant['name']}",
            f"No new photo for {days} days. Take one to keep its care plan up to date.",
            link=f"/plants/{plant['id']}", plant_id=plant["id"])
    emailed = failed = 0
    for user_id, plants in by_user.items():
        user = plants[0]["user"]
        if not user["email_reminders"] or not user["email"]:
            continue
        try:
            sender.send(reminder_email(user, plants, settings))
            store.mark_emailed(user_id, now)
            emailed += 1
        except Exception:  # one bad address must not stop everyone else's reminders
            log.exception("Reminder email to user %s failed", user_id)
            failed += 1
    cleaned = store.cleanup(now)
    result = {"plants_reminded": len(due), "people": len(by_user), "emails_sent": emailed, "emails_failed": failed,
              "expired_sessions_removed": cleaned["sessions"], "old_guests_removed": cleaned["guests"]}
    log.info("Reminder job: %s", result)
    return result
