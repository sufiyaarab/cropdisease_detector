"""Shared objects the endpoints depend on: the store, the model, the current user."""
import logging
from pathlib import Path

from fastapi import Header

from app.config import settings
from app.errors import AppError
from app.pipeline.model import Classifier, StubClassifier
from app.store import Store

log = logging.getLogger("uvicorn.error")
REQUIRED_MODEL_FILES = ("model.tflite", "classes.json", "calibration.json", "preprocess.json")


def make_store():
    """PostgreSQL (Supabase) when DATABASE_URL is set, otherwise the in-memory store."""
    if not settings.database_url:
        return Store(session_days=settings.session_days, guest_days=settings.guest_days)
    from app.store_pg import PostgresStore

    photos = None
    if settings.photo_store == "supabase":
        from app.photos import SupabasePhotos

        if not (settings.supabase_url and settings.supabase_service_role_key):
            raise RuntimeError("PHOTO_STORE=supabase needs SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY.")
        photos = SupabasePhotos(settings.supabase_url, settings.supabase_service_role_key, settings.supabase_bucket)
    return PostgresStore(settings.database_url, photos=photos, session_days=settings.session_days,
                         guest_days=settings.guest_days, auto_migrate=settings.auto_migrate)


def ensure_model_files() -> str:
    """Returns the model folder, downloading it from Hugging Face first when HF_MODEL_REPO is set
    and the folder doesn't have every file the app needs. All files come from one revision, so
    model.tflite and its json files always match."""
    folder = settings.model_dir or (f"models/{settings.hf_model_revision}" if settings.hf_model_repo else "")
    if not folder:
        return ""
    if settings.hf_model_repo and not all((Path(folder) / f).exists() for f in REQUIRED_MODEL_FILES):
        from huggingface_hub import snapshot_download

        log.info("Downloading model %s@%s into %s", settings.hf_model_repo, settings.hf_model_revision, folder)
        snapshot_download(repo_id=settings.hf_model_repo, revision=settings.hf_model_revision, local_dir=folder,
                          allow_patterns=["model.tflite", "*.json"], token=settings.hf_token or None)
    return folder


def load_model() -> Classifier:
    """The trained model when USE_STUB_MODEL=false (from MODEL_DIR or Hugging Face), otherwise the stub."""
    if not settings.use_stub_model:
        folder = ensure_model_files()
        if folder:
            from app.pipeline.tflite_model import TFLiteClassifier

            return TFLiteClassifier(folder)
    return StubClassifier(version=settings.model_version)


store = make_store()
if not settings.secret_key and settings.database_url:
    log.warning("SECRET_KEY is not set: unsubscribe links in emails stop working after every restart.")
if settings.seed_demo_user:
    store.seed_demo_user()
model: Classifier = load_model()


def get_store() -> Store:
    return store


def get_model() -> Classifier:
    return model


_email_sender = None


def get_email_sender():
    global _email_sender
    if _email_sender is None:
        from app.notify.email import make_sender

        _email_sender = make_sender(settings)
    return _email_sender


def bearer_token(authorization: str | None = Header(default=None)) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise AppError(401, "not_signed_in", "Please sign in to continue.")
    return authorization[7:].strip()


def current_user(authorization: str | None = Header(default=None)) -> dict:
    """Anyone with a session: a guest or a signed-in account."""
    user = store.user_for_token(bearer_token(authorization))
    if user is None:
        raise AppError(401, "session_expired", "Your session has ended. Please sign in again.")
    return user


def registered_user(authorization: str | None = Header(default=None)) -> dict:
    """Only signed-in accounts. Guests can scan, but saving plants and sharing reports need an account."""
    user = current_user(authorization)
    if user["is_guest"]:
        raise AppError(403, "account_required", "Create a free account or log in to save your plants.")
    return user


def admin_user(authorization: str | None = Header(default=None)) -> dict:
    """Only administrators (treatment table, plant requests, alert reviews)."""
    user = current_user(authorization)
    if user.get("role") != "admin":
        raise AppError(403, "admins_only", "Only administrators can do this.")
    return user
