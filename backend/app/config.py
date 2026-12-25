import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

load_dotenv()  # reads backend/.env if it exists


def _float(name: str, default: float) -> float:
    return float(os.getenv(name, default))


def _int(name: str, default: int) -> int:
    return int(os.getenv(name, default))


@dataclass(frozen=True)
class Settings:
    allowed_origins: list[str] = field(
        default_factory=lambda: os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",")
    )
    # Below this calibrated confidence the app says "not sure" (Report 2, final concept).
    confidence_threshold: float = _float("CONFIDENCE_THRESHOLD", 0.70)
    # Photos with several leaves: also check overlapping close-up tiles, so a small sick leaf isn't lost when the
    # whole photo is shrunk to 224 px. Needs the trained model (it uses the plant head to skip tiles without the crop).
    tile_scan: bool = os.getenv("TILE_SCAN", "true").lower() == "true"
    tile_grid: int = _int("TILE_GRID", 3)  # 3 = 3 x 3 tiles, each half the photo's width and height
    tile_min_plant: float = _float("TILE_MIN_PLANT", 0.50)  # a tile counts only if the plant head sees the crop
    model_version: str = os.getenv("MODEL_VERSION", "stub-0.1")
    # The trained model: a folder made by ml/src/train.py (model.tflite + classes/calibration/preprocess json).
    use_stub_model: bool = os.getenv("USE_STUB_MODEL", "true").lower() == "true"
    model_dir: str = os.getenv("MODEL_DIR", "")
    # Local development only: creates a ready-made account at start-up. Set to false in production.
    seed_demo_user: bool = os.getenv("SEED_DEMO_USER", "true").lower() == "true"
    # Sign in with Google: the OAuth client ID from Google Cloud (docs/google-sign-in.md). Empty = Google sign-in off.
    google_client_id: str = os.getenv("GOOGLE_CLIENT_ID", "")

    # Local outbreaks (ER-11, E14 in the PDR). An alert is proposed once this many different accounts have
    # shared the same problem in the same postal area within the window, so one person can't create an
    # alert or be singled out. An administrator approves every alert before anyone sees it.
    outbreak_window_days: int = _int("OUTBREAK_WINDOW_DAYS", 14)
    outbreak_min_reporters: int = _int("OUTBREAK_MIN_REPORTERS", 5)
    # Also show the sample alerts in backend/app/data/outbreaks.json (marked as samples). Set to false in production.
    outbreak_sample_data: bool = os.getenv("OUTBREAK_SAMPLE_DATA", "true").lower() == "true"

    # "Where the model looked" heatmap on disease results: 49 extra model runs per scan.
    show_attention: bool = os.getenv("SHOW_ATTENTION", "true").lower() == "true"

    # Accounts with these emails get the admin role at sign-up (comma separated).
    admin_emails: list[str] = field(
        default_factory=lambda: [e.strip().lower() for e in os.getenv("ADMIN_EMAILS", "").split(",") if e.strip()]
    )
    # Heatmap on demand (E1): the 49 extra model runs happen only when the user asks for "AI focus".
    attention_on_demand: bool = os.getenv("ATTENTION_ON_DEMAND", "true").lower() == "true"
    # Treatment review (E6): Allowable List version that product entries must name, and how long a review lasts.
    allowable_list_version: str = os.getenv("ALLOWABLE_LIST_VERSION", "")
    review_valid_days: int = _int("REVIEW_VALID_DAYS", 365)

    # Photo validation limits. Tune these with real field photos.
    max_photos: int = _int("MAX_PHOTOS", 3)
    max_upload_bytes: int = _int("MAX_UPLOAD_BYTES", 8 * 1024 * 1024)
    min_side_px: int = _int("MIN_SIDE_PX", 224)
    min_sharpness: float = _float("MIN_SHARPNESS", 40.0)
    min_brightness: float = _float("MIN_BRIGHTNESS", 40.0)
    max_brightness: float = _float("MAX_BRIGHTNESS", 225.0)
    min_plant_ratio: float = _float("MIN_PLANT_RATIO", 0.12)


settings = Settings()
