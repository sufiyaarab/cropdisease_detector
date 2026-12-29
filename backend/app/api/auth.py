import logging
import re

from fastapi import APIRouter, Depends

from app.config import settings
from app.deps import bearer_token, get_store
from app.errors import AppError
from app.schemas import Credentials, GoogleCredential, Session
from app.store import Store

router = APIRouter(prefix="/auth", tags=["auth"])
log = logging.getLogger("uvicorn.error")
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")
GOOGLE_ISSUERS = {"accounts.google.com", "https://accounts.google.com"}


def _clean_email(raw: str) -> str:
    email = raw.strip().lower()
    if not EMAIL.match(email):
        raise AppError(422, "invalid_email", "Enter a valid email address.")
    return email


def _session(store: Store, user: dict, guest_token: str | None) -> Session:
    if guest_token:
        store.claim_guest(guest_token, user["id"])
    return Session(token=store.new_token(user), user_id=user["id"], email=user["email"], is_guest=user["is_guest"],
                   role=user.get("role", "gardener"))


def verify_google_token(credential: str, client_id: str) -> dict:
    """Checks the token's signature, expiry and audience with Google's public keys. Returns its claims.
    Kept as its own function so tests can replace it."""
    from google.auth.transport import requests as google_requests
    from google.oauth2 import id_token

    return id_token.verify_oauth2_token(credential, google_requests.Request(), client_id, clock_skew_in_seconds=10)

@router.post("/signup", response_model=Session, status_code=201)
def signup(body: Credentials, store: Store = Depends(get_store)) -> Session:
    email = _clean_email(body.email)
    role = "admin" if email in settings.admin_emails else "gardener"
    user = store.create_user(email, body.password, role=role)
    if user is None:
        raise AppError(409, "email_taken", "An account with this email already exists. Try logging in.")
    return _session(store, user, body.guest_token)


@router.post("/login", response_model=Session)
def login(body: Credentials, store: Store = Depends(get_store)) -> Session:
    email = _clean_email(body.email)
    user = store.check_password(email, body.password)
    if user is None:
        existing = store.get_user_by_email(email)
        if existing and existing["hash"] is None:
            raise AppError(401, "use_google", "This account uses Google sign-in. Use \"Sign in with Google\".")
        raise AppError(401, "wrong_credentials", "Email or password is incorrect.")
    return _session(store, user, body.guest_token)


@router.post("/google", response_model=Session)
def google(body: GoogleCredential, store: Store = Depends(get_store)) -> Session:
    if not settings.google_client_id:
        raise AppError(503, "google_not_configured", "Google sign-in is not set up on this server yet.")
    try:
        claims = verify_google_token(body.credential, settings.google_client_id)
    except ValueError as error:
        log.warning("Google token rejected: %s", error)
        raise AppError(401, "google_token_invalid", "Google sign-in did not work. Please try again.") from None
    if claims.get("iss") not in GOOGLE_ISSUERS or not claims.get("sub"):
        raise AppError(401, "google_token_invalid", "Google sign-in did not work. Please try again.")
    if not claims.get("email") or not claims.get("email_verified"):
        raise AppError(401, "google_email_unverified", "Your Google account's email is not verified.")
    user = store.google_user(claims["sub"], claims["email"].lower())
    return _session(store, user, body.guest_token)


@router.post("/guest", response_model=Session, status_code=201)
def guest(store: Store = Depends(get_store)) -> Session:
    """Starts a guest session so people can use the app straight away, without an account."""
    return _session(store, store.create_guest(), None)


@router.post("/logout", status_code=204)
def logout(token: str = Depends(bearer_token), store: Store = Depends(get_store)) -> None:
    store.drop_token(token)
