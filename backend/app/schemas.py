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
    role: Literal["gardener", "admin"] = "gardener"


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
    version: int = 1  # treatment table version of this entry, so a plan can be traced to its review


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


# Garden ("My plants"): how each person's garden looks. Only these values are accepted.
Planter = Literal["terracotta", "glazed", "wooden_box", "raised_bed", "hanging", "stone"]
GardenTheme = Literal["meadow", "sunset", "night", "greenhouse", "zen"]
GardenGround = Literal["grass", "soil", "stone", "sand"]
Decoration = Literal["fence", "flowers", "butterflies", "lanterns", "pond", "birdhouse", "stepping_stones"]
# From the plant's newest photo check: no problem, a disease or pest, the model wasn't sure, or no checks yet.
PlantHealth = Literal["healthy", "problem", "unsure", "unchecked"]


class PlantSummary(BaseModel):
    id: str
    name: str
    crop: Crop
    created_at: datetime
    scan_count: int
    latest: Candidate | None = None
    latest_scan_at: datetime | None = None
    planter: Planter = "terracotta"
    position: int = 0
    health: PlantHealth = "unchecked"
    last_update_at: datetime  # newest photo check, or when the plant was saved
    needs_update: bool = False  # no new photo for REMINDER_INTERVAL_DAYS


class PlantDetail(PlantSummary):
    care_plan: CarePlan | None = None
    scans: list[ScanResult] = []


class PlantUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=60)
    planter: Planter | None = None


class GardenSettings(BaseModel):
    name: str = Field(default="", max_length=40)
    theme: GardenTheme = "meadow"
    ground: GardenGround = "grass"
    decorations: list[Decoration] = Field(default_factory=lambda: ["fence", "flowers"], max_length=7)


class GardenLayout(BaseModel):
    order: list[str] = Field(max_length=500)  # plant ids, first = top left


class Garden(BaseModel):
    settings: GardenSettings
    plants: list[PlantSummary]
    reminder_interval_days: int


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


# Unsupported crop or condition requests (ER-13, E18) -------------------------
class SupportRequestCreate(BaseModel):
    kind: Literal["crop", "condition"]
    name: str = Field(min_length=1, max_length=60)
    scan_id: str | None = None


class SupportRequest(BaseModel):
    id: str
    kind: Literal["crop", "condition"]
    name: str
    created_at: datetime


class RequestSummaryRow(BaseModel):
    kind: Literal["crop", "condition"]
    name: str  # normalised: lower case, single spaces
    requests: int
    users: int
    first_at: datetime
    last_at: datetime


class RequestSummary(BaseModel):
    total: int
    rows: list[RequestSummaryRow]


# Treatment table administration (ER-05, CR-10, E6) ----------------------------
class TreatmentStepIn(BaseModel):
    title: str = Field(min_length=1, max_length=80)
    detail: str = Field(min_length=1, max_length=600)
    kind: Literal["practice", "product"]
    # Legal eligibility: what makes this step allowed for Ontario home gardeners.
    legal_basis: Literal["non_chemical_practice", "allowable_list", "o_reg_63_09_exception"] | None = None
    legal_reference: str = Field(default="", max_length=200)  # e.g. list entry name, or the exception that applies
    allowable_list_version: str = Field(default="", max_length=40)  # required when legal_basis = allowable_list
    # Suitability: a source that recommends this step for this problem (product label or OMAFRA guide).
    suitability_source: str = Field(default="", max_length=300)
    reviewed_by: str = Field(default="", max_length=80)
    reviewed_on: date | None = None


class TreatmentEntryIn(BaseModel):
    summary: str = Field(min_length=1, max_length=300)
    steps: list[TreatmentStepIn] = Field(min_length=1, max_length=12)


class StepCheck(BaseModel):
    title: str
    kind: Literal["practice", "product"]
    legal_ok: bool
    suitable_ok: bool
    problems: list[str]


class TreatmentEntryCheck(BaseModel):
    label: str
    version: int
    steps: list[StepCheck]
    passing: int
    total: int


class TreatmentReport(BaseModel):
    """E6: share of treatment steps that pass both checks. A product is never shown unless both pass."""

    allowable_list_version: str
    steps_total: int
    steps_passing: int
    pass_rate: float
    labels_with_plan: int
    labels_total: int
    entries: list[TreatmentEntryCheck]


class TreatmentChange(BaseModel):
    label: str
    version: int
    changed_by: str
    changed_at: datetime


# Area alerts (ER-11, E14) -------------------------------------------------------
class AlertReview(BaseModel):
    id: str
    crop: Crop
    label: str
    display_name: str
    postal_prefix: str
    users: int
    first_report: date
    last_report: date
    status: Literal["pending", "approved", "dismissed"]


class AlertDecision(BaseModel):
    decision: Literal["approve", "dismiss"]


# Notifications (the bell) and reminder settings ---------------------------------
class Notification(BaseModel):
    id: str
    kind: str  # "plant_update" for the bi-weekly reminder
    title: str
    body: str
    link: str | None = None  # app path to open, e.g. /plants/<id>
    plant_id: str | None = None
    created_at: datetime
    read: bool


class NotificationList(BaseModel):
    unread: int
    items: list[Notification]


class MarkRead(BaseModel):
    ids: list[str] | None = Field(default=None, max_length=200)  # null = mark everything read


class Preferences(BaseModel):
    email: str
    email_reminders: bool
    reminder_interval_days: int


class PreferencesUpdate(BaseModel):
    email_reminders: bool


class ReminderJobResult(BaseModel):
    plants_reminded: int
    people: int
    emails_sent: int
    emails_failed: int
    expired_sessions_removed: int
    old_guests_removed: int
