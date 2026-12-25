"""Shared objects the endpoints depend on: the store, the model, the current user."""
from fastapi import Header

from app.config import settings
from app.errors import AppError
from app.pipeline.model import Classifier, StubClassifier
from app.store import Store

store = Store()
if settings.seed_demo_user:
    store.seed_demo_user()


def load_model() -> Classifier:
    """The trained model when MODEL_DIR is set and USE_STUB_MODEL=false, otherwise the stub."""
    if not settings.use_stub_model and settings.model_dir:
        from app.pipeline.tflite_model import TFLiteClassifier

        return TFLiteClassifier(settings.model_dir)
    return StubClassifier(version=settings.model_version)


model: Classifier = load_model()


def get_store() -> Store:
    return store


def get_model() -> Classifier:
    return model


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
