"""Shapes of everything the API sends and receives.

FastAPI turns these into contracts/openapi.json, which the frontend types mirror.
Change a shape here only together with frontend/src/api/types.ts.
"""
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

# Must match CROPS in app/pipeline/classes.py (a test checks it).
Crop = Literal["tomato", "apple", "corn", "wheat", "barley", "soybean",
               "oats", "canola", "money_tree", "snake_plant", "rattlesnake_plant", "succulent"]
Category = Literal["disease", "pest", "healthy"]
ScanStatus = Literal["diagnosed", "not_sure", "rejected"]


class ApiError(BaseModel):
    code: str
    message: str


class Credentials(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(min_length=8, max_length=128)
    # The guest session the person was using, if any. Its scans move to the account.
    guest_token: str | None = Field(default=None, max_length=200)


class GoogleCredential(BaseModel):
    """The ID token from "Sign in with Google" (Google Identity Services)."""

    credential: str = Field(max_length=4096)
    guest_token: str | None = Field(default=None, max_length=200)


class Session(BaseModel):
    token: str
    user_id: str
    email: str  # empty for guests
    is_guest: bool = False


class PhotoIssue(BaseModel):
    """One reason a photo was not accepted, written for the gardener."""

    photo_index: int
    code: str
    message: str
    tip: str


class Candidate(BaseModel):
    label: str
    display_name: str
    category: Category
    confidence: float


class CareStep(BaseModel):
    title: str
    detail: str
    kind: Literal["practice", "product"]
    source: str


class CarePlan(BaseModel):
    label: str
    display_name: str
    summary: str
    steps: list[CareStep]
    review_status: Literal["draft", "reviewed"]
    disclaimer: str


SeverityLevel = Literal["none", "mild", "moderate", "severe"]


class SpotBox(BaseModel):
    """A spot found on the photo, as a box in 0..1 photo coordinates (x, y = top left)."""

    x: float
    y: float
    w: float
    h: float


class Severity(BaseModel):
    """Estimated share of the leaf with spots. A colour count for now, so always labelled an estimate."""

    leaf_pct: float
    level: SeverityLevel
    photo_index: int
    spots: list[SpotBox] = []
    method: Literal["colour_estimate"] = "colour_estimate"


class Attention(BaseModel):
    """Where the model looked: grid rows over the photo, 0 = did not matter, 1 = mattered most."""

    photo_index: int
    grid: list[list[float]]
    method: Literal["occlusion"] = "occlusion"


class LeafLook(BaseModel):
    """Inputs for the frontend's leaf drawings: leaf shape and what the spots look like."""

    leaf: Literal["tomato", "apple", "corn"]
    lesion: str
    where: Literal["lower", "upper", "all"]


class DiseaseVisuals(BaseModel):
    label: str
    look: LeafLook
    examples: list[str]  # captions for: close-up, whole leaf, where on the plant
    stages: list[str]  # early, spreading, severe; empty for healthy labels
    source: str


class ScanResult(BaseModel):
    id: str
    status: ScanStatus
    crop: Crop
    created_at: datetime
    photo_count: int
    issues: list[PhotoIssue] = []
    top: Candidate | None = None
    candidates: list[Candidate] = []
    care_plan: CarePlan | None = None
    model_version: str | None = None
    plant_id: str | None = None
    # Set when this scan belongs to a saved plant and its diagnosis differs
    # from the plant's previous diagnosed scan.
    changed_from: str | None = None
    # Set on diagnosed scans.
    severity: Severity | None = None
    visuals: DiseaseVisuals | None = None
    attention: Attention | None = None
    # Set once the owner shares this result with local outbreak alerts (first 3 postal code characters).
    shared_postal_prefix: str | None = None


class ShareRequest(BaseModel):
    postal_code: str = Field(max_length=10)


class PlantCreate(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    scan_id: str


class PlantSummary(BaseModel):
    id: str
    name: str
    crop: Crop
    created_at: datetime
    scan_count: int
    latest: Candidate | None = None
    latest_scan_at: datetime | None = None


class PlantDetail(PlantSummary):
    care_plan: CarePlan | None = None
    scans: list[ScanResult] = []


class LatLng(BaseModel):
    lat: float
    lng: float


class OutbreakAlert(BaseModel):
    id: str
    crop: Crop
    label: str
    display_name: str
    category: Category
    postal_prefix: str
    reported_on: date  # most recent report
    report_count: int  # different people who reported it (real alerts) or the sample's count
    note: str
    area: Literal["yours", "nearby"]  # the searched postal area, or a neighbouring one
    is_sample: bool
    location: LatLng | None = None  # centre of the postal area, for the map (approximate)
    summary: str = ""  # one line about the problem, from the care plan
    tips: list[str] = []  # short prevention steps, from the care plan


class OutbreakResponse(BaseModel):
    postal_prefix: str
    center: LatLng | None = None  # centre of the searched postal area, when known
    window_days: int
    alerts: list[OutbreakAlert]
    is_sample_data: bool  # true when any alert shown is a sample
