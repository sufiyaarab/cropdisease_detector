import json
import math
import re
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, Depends, Query

from app.config import settings
from app.deps import current_user, get_store
from app.errors import AppError
from app.pipeline.classes import BY_LABEL
from app.schemas import LatLng, OutbreakAlert, OutbreakResponse
from app.store import Store
from app.treatment.engine import build_care_plan

router = APIRouter(prefix="/outbreaks", tags=["outbreaks"])
DATA = Path(__file__).parent.parent / "data"
_SAMPLES = json.loads((DATA / "outbreaks.json").read_text())
# Centre of each postal area (forward sortation area). Built by scripts/build_fsa_centroids.py.
_CENTROIDS: dict[str, list[float]] = json.loads((DATA / "fsa_centroids.json").read_text())["centroids"]

# First three characters of a Canadian postal code (the "forward sortation area").
FSA = re.compile(r"^[ABCEGHJ-NPRSTVXY][0-9][ABCEGHJ-NPRSTV-Z]")
ONTARIO_LETTERS = "KLMNP"
NEARBY_KM = 25.0


def postal_prefix(raw: str) -> str:
    """Accepts 'L1H', 'l1h 7k4' or 'L1H7K4' and returns 'L1H'. Only the prefix is ever used."""
    cleaned = re.sub(r"[\s-]", "", raw).upper()
    if not FSA.match(cleaned) or len(cleaned) not in (3, 6):
        raise AppError(422, "invalid_postal_code", "Enter a Canadian postal code, like L1H or L1H 7K4.")
    if cleaned[0] not in ONTARIO_LETTERS:
        raise AppError(422, "outside_ontario", "Outbreak alerts only cover Ontario postal codes for now.")
    return cleaned[:3]


def location(prefix: str) -> LatLng | None:
    point = _CENTROIDS.get(prefix)
    return LatLng(lat=point[0], lng=point[1]) if point else None


def _km(a: LatLng, b: LatLng) -> float:
    """Distance between two points on the earth (haversine)."""
    lat1, lat2 = math.radians(a.lat), math.radians(b.lat)
    dlat, dlng = lat2 - lat1, math.radians(b.lng - a.lng)
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlng / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def area_of(searched: str, other: str) -> str | None:
    """'yours' for the searched area, 'nearby' within NEARBY_KM (or the same first two characters
    when a centre is unknown), otherwise None."""
    if other == searched:
        return "yours"
    a, b = location(searched), location(other)
    if a and b:
        return "nearby" if _km(a, b) <= NEARBY_KM else None
    return "nearby" if other[:2] == searched[:2] else None


@lru_cache(maxsize=None)
def _advice(label: str) -> tuple[str, tuple[str, ...]]:
    plan = build_care_plan(label)
    if plan is None:
        return "", ()
    return plan.summary, tuple(step.title for step in plan.steps[:3])


def _alert(id: str, crop: str, label: str, prefix: str, reported_on, count: int, note: str, area: str,
           is_sample: bool) -> OutbreakAlert:
    info = BY_LABEL[label]
    summary, tips = _advice(label)
    return OutbreakAlert(
        id=id, crop=crop, label=label, display_name=info.display_name, category=info.category,
        postal_prefix=prefix, reported_on=reported_on, report_count=count, note=note, area=area,
        is_sample=is_sample, location=location(prefix), summary=summary, tips=list(tips),
    )


def real_alerts(store: Store, searched: str) -> list[OutbreakAlert]:
    groups: dict[tuple[str, str], dict] = {}
    for report in store.recent_reports(settings.outbreak_window_days):
        if report["label"] not in BY_LABEL or area_of(searched, report["postal_prefix"]) is None:
            continue
        group = groups.setdefault((report["postal_prefix"], report["label"]),
                                  {"crop": report["crop"], "users": set(), "latest": report["reported_on"]})
        group["users"].add(report["user_id"])
        group["latest"] = max(group["latest"], report["reported_on"])
    return [
        _alert(f"{prefix}-{label}", g["crop"], label, prefix, g["latest"], len(g["users"]),
               "Shared by people using the app.", area_of(searched, prefix), False)
        for (prefix, label), g in groups.items()
        if len(g["users"]) >= settings.outbreak_min_reporters
    ]


def sample_alerts(searched: str) -> list[OutbreakAlert]:
    found = []
    for s in _SAMPLES:
        area = area_of(searched, s["postal_prefix"])
        if area:
            found.append(_alert(s["id"], s["crop"], s["label"], s["postal_prefix"], s["reported_on"],
                                s["report_count"], s["note"], area, True))
    return found


@router.get("", response_model=OutbreakResponse)
def list_outbreaks(
    postal_code: str = Query(max_length=10),
    crop: str | None = Query(default=None, max_length=40),
    _: dict = Depends(current_user),
    store: Store = Depends(get_store),
) -> OutbreakResponse:
    prefix = postal_prefix(postal_code)
    alerts = real_alerts(store, prefix)
    if settings.outbreak_sample_data:
        alerts += sample_alerts(prefix)
    if crop:
        alerts = [a for a in alerts if a.crop == crop]
    # Your area first, then the newest, then the most reported.
    alerts.sort(key=lambda a: (a.area != "yours", -a.reported_on.toordinal(), -a.report_count))
    return OutbreakResponse(
        postal_prefix=prefix,
        center=location(prefix),
        window_days=settings.outbreak_window_days,
        alerts=alerts,
        is_sample_data=any(a.is_sample for a in alerts),
    )
