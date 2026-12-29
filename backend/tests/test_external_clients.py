"""Supabase Storage and Brevo clients, with the HTTP calls faked (no network in tests)."""
import pytest

from app.notify import email as email_mod
from app.notify.email import BrevoEmail, Email
from app.photos import SupabasePhotos


class FakeResponse:
    def __init__(self, status=200, content=b"", text=""):
        self.status_code, self.content, self.text = status, content, text

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


def test_supabase_photos_use_the_private_bucket(monkeypatch):
    photos = SupabasePhotos("https://abc.supabase.co/", "service-key", "scan-photos")
    calls = []
    monkeypatch.setattr(photos.http, "post", lambda url, **kw: calls.append(("post", url, kw)) or FakeResponse())
    monkeypatch.setattr(photos.http, "get", lambda url, **kw: calls.append(("get", url, kw)) or FakeResponse(content=b"jpg"))
    monkeypatch.setattr(photos.http, "delete", lambda url, **kw: calls.append(("delete", url, kw)) or FakeResponse())

    photos.put("u/s/0.jpg", b"jpg")
    assert photos.get("u/s/0.jpg") == b"jpg"
    photos.delete(["u/s/0.jpg"])
    assert calls[0][1] == "https://abc.supabase.co/storage/v1/object/scan-photos/u/s/0.jpg"
    assert calls[0][2]["headers"]["Content-Type"] == "image/jpeg"
    assert calls[1][1] == "https://abc.supabase.co/storage/v1/object/authenticated/scan-photos/u/s/0.jpg"
    assert calls[2][2]["json"] == {"prefixes": ["u/s/0.jpg"]}
    assert photos.http.headers["Authorization"] == "Bearer service-key"

    monkeypatch.setattr(photos.http, "get", lambda url, **kw: FakeResponse(status=400))
    assert photos.get("missing.jpg") is None


def test_brevo_sends_with_unsubscribe_headers(monkeypatch):
    sent = {}

    def fake_post(url, **kw):
        sent.update(url=url, **kw)
        return FakeResponse(status=201)

    monkeypatch.setattr(email_mod.requests, "post", fake_post)
    BrevoEmail("key", "garden@example.com", "Crop Disease Monitor").send(
        Email(to="a@example.com", subject="Hi", text="t", html="<p>h</p>", unsubscribe_url="https://api/x"))
    assert sent["url"] == "https://api.brevo.com/v3/smtp/email" and sent["headers"]["api-key"] == "key"
    assert sent["json"]["to"] == [{"email": "a@example.com"}]
    assert sent["json"]["headers"]["List-Unsubscribe"] == "<https://api/x>"

    monkeypatch.setattr(email_mod.requests, "post", lambda url, **kw: FakeResponse(status=401, text="bad key"))
    with pytest.raises(RuntimeError, match="401"):
        BrevoEmail("key", "garden@example.com", "x").send(Email("a@example.com", "s", "t", "h", "u"))
    with pytest.raises(RuntimeError, match="BREVO_API_KEY"):
        BrevoEmail("", "", "x")
