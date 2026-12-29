"""In-app notifications (the bell), email reminder settings, unsubscribe, and the daily reminder job."""
import secrets

from fastapi import APIRouter, Depends, Header, Query
from fastapi.responses import HTMLResponse

from app.config import settings
from app.deps import get_email_sender, get_store, registered_user
from app.errors import AppError
from app.notify.email import EmailSender
from app.notify.reminders import run_reminders, user_from_unsubscribe_token
from app.schemas import MarkRead, Notification, NotificationList, Preferences, PreferencesUpdate, ReminderJobResult
from app.store import Store

router = APIRouter(tags=["notifications"])


def _note(n: dict) -> Notification:
    return Notification(**{k: n[k] for k in ("id", "kind", "title", "body", "link", "plant_id", "created_at")},
                        read=n["read_at"] is not None)


@router.get("/notifications", response_model=NotificationList)
def list_notifications(user: dict = Depends(registered_user), store: Store = Depends(get_store)) -> NotificationList:
    return NotificationList(unread=store.unread_count(user["id"]),
                            items=[_note(n) for n in store.notifications_for(user["id"])])


@router.post("/notifications/read", response_model=NotificationList)
def mark_read(body: MarkRead, user: dict = Depends(registered_user), store: Store = Depends(get_store)):
    store.mark_read(user["id"], body.ids)
    return list_notifications(user, store)


@router.get("/me/preferences", response_model=Preferences)
def get_preferences(user: dict = Depends(registered_user)) -> Preferences:
    return Preferences(email=user["email"], email_reminders=user["email_reminders"],
                       reminder_interval_days=settings.reminder_interval_days)


@router.put("/me/preferences", response_model=Preferences)
def save_preferences(body: PreferencesUpdate, user: dict = Depends(registered_user),
                     store: Store = Depends(get_store)) -> Preferences:
    store.set_email_reminders(user["id"], body.email_reminders)
    return get_preferences({**user, "email_reminders": body.email_reminders})


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>{title}</title></head><body style="font-family:system-ui,sans-serif;background:#f5f7f5;color:#1c2420;
display:grid;place-items:center;min-height:90vh;margin:0"><main style="background:#fff;border:1px solid #d5ddd7;
border-radius:12px;padding:24px;max-width:420px;text-align:center"><h1 style="font-size:20px">{title}</h1><p>{text}</p>
<p><a href="{app}" style="color:#23522c;font-weight:600">Open Crop Disease Monitor</a></p></main></body></html>"""


def _unsubscribe(token: str, store: Store) -> HTMLResponse:
    user_id = user_from_unsubscribe_token(token, settings.secret_key)
    if user_id is None or store.get_user(user_id) is None:
        return HTMLResponse(PAGE.format(title="This link doesn't work", app=settings.app_url,
                                        text="It may be old. You can turn email reminders off from the bell menu "
                                             "in the app."), status_code=400)
    store.set_email_reminders(user_id, False)
    return HTMLResponse(PAGE.format(title="You're unsubscribed", app=settings.app_url,
                                    text="You won't get plant reminder emails anymore. Reminders still show in "
                                         "the app, and you can turn emails back on from the bell menu."))


@router.get("/notifications/unsubscribe", response_class=HTMLResponse, include_in_schema=False)
def unsubscribe_page(token: str = Query(max_length=200), store: Store = Depends(get_store)) -> HTMLResponse:
    return _unsubscribe(token, store)


@router.post("/notifications/unsubscribe", response_class=HTMLResponse, include_in_schema=False)
def unsubscribe_one_click(token: str = Query(max_length=200), store: Store = Depends(get_store)) -> HTMLResponse:
    """Email apps' one-click unsubscribe button (List-Unsubscribe-Post)."""
    return _unsubscribe(token, store)


@router.post("/jobs/reminders", response_model=ReminderJobResult, tags=["jobs"])
def reminders_job(authorization: str | None = Header(default=None), store: Store = Depends(get_store),
                  sender: EmailSender = Depends(get_email_sender)) -> ReminderJobResult:
    """Called once a day by the scheduler with `Authorization: Bearer <CRON_SECRET>`. Safe to call again."""
    if not settings.cron_secret:
        raise AppError(503, "job_disabled", "Set CRON_SECRET on the server to turn on the reminder job.")
    given = (authorization or "")[7:] if (authorization or "").lower().startswith("bearer ") else ""
    if not secrets.compare_digest(given.encode(), settings.cron_secret.encode()):
        raise AppError(401, "bad_job_secret", "Wrong job secret.")
    return ReminderJobResult(**run_reminders(store, sender, settings))
