// The bell in the top bar: plant reminders and other notices, plus the email reminder switch.
// Checks for new notifications when the page opens, every minute while the tab is visible,
// and whenever the tab comes back into focus.
import { useCallback, useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { api, ApiError } from "../api/client";
import type { AppNotification, NotificationList, Preferences } from "../api/types";

const POLL_MS = 60_000;

export function timeAgo(iso: string, now = Date.now()): string {
  const seconds = Math.round((new Date(iso).getTime() - now) / 1000);
  const rtf = new Intl.RelativeTimeFormat(undefined, { numeric: "auto" });
  const steps: [Intl.RelativeTimeFormatUnit, number][] = [["day", 86400], ["hour", 3600], ["minute", 60]];
  for (const [unit, size] of steps) {
    if (Math.abs(seconds) >= size) return rtf.format(Math.round(seconds / size), unit);
  }
  return "just now";
}

function BellIcon() {
  return (
    <svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
      <path d="M12 3a6 6 0 0 0-6 6v3.6L4.3 16a1 1 0 0 0 .9 1.5h13.6a1 1 0 0 0 .9-1.5L18 12.6V9a6 6 0 0 0-6-6Z"
        fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinejoin="round" />
      <path d="M9.5 19.5a2.6 2.6 0 0 0 5 0" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" />
    </svg>
  );
}

export function NotificationBell() {
  const [list, setList] = useState<NotificationList | null>(null);
  const [open, setOpen] = useState(false);
  const [prefs, setPrefs] = useState<Preferences | null>(null);
  const [error, setError] = useState<string | null>(null);
  const box = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  const navigate = useNavigate();
  const location = useLocation();

  const refresh = useCallback(() => {
    api.notifications().then(setList).catch(() => { /* keep the last list; the bell is not critical */ });
  }, []);

  useEffect(() => {
    refresh();
    const timer = window.setInterval(() => { if (document.visibilityState === "visible") refresh(); }, POLL_MS);
    const onFocus = () => refresh();
    window.addEventListener("focus", onFocus);
    return () => { window.clearInterval(timer); window.removeEventListener("focus", onFocus); };
  }, [refresh]);

  useEffect(() => { setOpen(false); }, [location.pathname]);

  useEffect(() => {
    if (!open) return;
    api.getPreferences().then(setPrefs).catch(() => setPrefs(null));
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") { setOpen(false); button.current?.focus(); } };
    const onClick = (e: MouseEvent) => { if (box.current && !box.current.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("keydown", onKey);
    document.addEventListener("mousedown", onClick);
    return () => { document.removeEventListener("keydown", onKey); document.removeEventListener("mousedown", onClick); };
  }, [open]);

  async function openItem(item: AppNotification) {
    if (!item.read) api.markNotificationsRead([item.id]).then(setList).catch(() => {});
    setOpen(false);
    if (item.link) navigate(item.link);
  }

  async function markAll() {
    try {
      setList(await api.markNotificationsRead(null));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't update. Try again.");
    }
  }

  async function toggleEmails(on: boolean) {
    setError(null);
    try {
      setPrefs(await api.savePreferences(on));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't save. Try again.");
    }
  }

  const unread = list?.unread ?? 0;
  return (
    <div className="bell" ref={box}>
      <button ref={button} type="button" className="bell-btn" aria-haspopup="dialog" aria-expanded={open}
        aria-label={unread ? `Notifications, ${unread} unread` : "Notifications"} onClick={() => setOpen(!open)}>
        <BellIcon />
        {unread > 0 && <span className="bell-count" aria-hidden="true">{unread > 9 ? "9+" : unread}</span>}
      </button>
      {open && (
        <div className="bell-panel" role="dialog" aria-label="Notifications">
          <div className="bell-head">
            <strong>Notifications</strong>
            {unread > 0 && <button type="button" className="link-btn" onClick={markAll}>Mark all as read</button>}
          </div>
          {!list || list.items.length === 0 ? (
            <p className="muted small bell-empty">
              Nothing yet. When a saved plant goes {prefs?.reminder_interval_days ?? 14} days without a new photo,
              a reminder shows up here.
            </p>
          ) : (
            <ul className="bell-list">
              {list.items.map((item) => (
                <li key={item.id}>
                  <button type="button" className={item.read ? "bell-item" : "bell-item unread"} onClick={() => openItem(item)}>
                    <strong>{item.title}</strong>
                    <span>{item.body}</span>
                    <time dateTime={item.created_at}>{timeAgo(item.created_at)}</time>
                  </button>
                </li>
              ))}
            </ul>
          )}
          {error && <p className="field-error small">{error}</p>}
          {prefs && (
            <label className="bell-pref">
              <input type="checkbox" checked={prefs.email_reminders} onChange={(e) => toggleEmails(e.target.checked)} />
              <span>Also email me reminders <span className="muted">({prefs.email})</span></span>
            </label>
          )}
          {prefs?.email_reminders && (
            <p className="muted small bell-tip">
              Reminder emails in Promotions or Spam? Move one to your inbox and the next ones will follow.
            </p>
          )}
        </div>
      )}
    </div>
  );
}
