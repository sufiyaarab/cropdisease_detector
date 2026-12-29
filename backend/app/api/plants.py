"""My Plants flow: the garden of saved plants -> plant page (photo history and results) -> new photo / care plan.

Needs an account: guests get 403 account_required.
"""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends

from app.config import settings
from app.deps import get_store, registered_user
from app.errors import AppError
from app.schemas import (
    Garden,
    GardenLayout,
    GardenSettings,
    PlantCreate,
    PlantDetail,
    PlantSummary,
    PlantUpdate,
    ScanResult,
)
from app.store import Store, last_activity

router = APIRouter(tags=["plants"])


def health_of(scans: list[ScanResult]) -> str:
    """From the newest photo check (scans are newest first)."""
    if not scans:
        return "unchecked"
    newest = scans[0]
    if newest.status != "diagnosed" or newest.top is None:
        return "unsure"
    return "healthy" if newest.top.category == "healthy" else "problem"


def summary(store: Store, plant: dict, scans: list[ScanResult] | None = None) -> dict:
    scans = store.scans_for_plant(plant["id"]) if scans is None else scans
    diagnosed = [s for s in scans if s.status == "diagnosed"]
    updated = last_activity(plant, scans)
    return {
        "id": plant["id"],
        "name": plant["name"],
        "crop": plant["crop"],
        "created_at": plant["created_at"],
        "scan_count": len(scans),
        "latest": diagnosed[0].top if diagnosed else None,
        "latest_scan_at": scans[0].created_at if scans else None,
        "planter": plant["planter"],
        "position": plant["position"],
        "health": health_of(scans),
        "last_update_at": updated,
        "needs_update": datetime.now(timezone.utc) - updated >= timedelta(days=settings.reminder_interval_days),
    }


def _owned(store: Store, user: dict, plant_id: str) -> dict:
    plant = store.get_plant(user["id"], plant_id)
    if plant is None:
        raise AppError(404, "plant_not_found", "We could not find that plant.")
    return plant


@router.post("/plants", response_model=PlantSummary, status_code=201)
def save_plant(body: PlantCreate, user: dict = Depends(registered_user), store: Store = Depends(get_store)):
    name = body.name.strip()
    if not name:
        raise AppError(422, "name_required", "Give your plant a name.")
    result = store.get_scan(user["id"], body.scan_id)
    if result is None:
        raise AppError(404, "scan_not_found", "We could not find that scan.")
    if result.plant_id is not None:
        raise AppError(409, "already_saved", "This scan is already saved to a plant.")
    plant = store.create_plant(user["id"], name, result.crop)
    result.plant_id = plant["id"]
    store.update_scan(user["id"], result)
    return summary(store, plant)


@router.get("/plants", response_model=list[PlantSummary])
def list_plants(user: dict = Depends(registered_user), store: Store = Depends(get_store)):
    return [summary(store, p) for p in store.plants_for(user["id"])]


@router.get("/plants/{plant_id}", response_model=PlantDetail)
def get_plant(plant_id: str, user: dict = Depends(registered_user), store: Store = Depends(get_store)):
    plant = _owned(store, user, plant_id)
    scans = store.scans_for_plant(plant_id)
    diagnosed = [s for s in scans if s.status == "diagnosed"]
    # The plant's care plan always follows its most recent confident diagnosis.
    return {**summary(store, plant, scans), "scans": scans,
            "care_plan": diagnosed[0].care_plan if diagnosed else None}


@router.patch("/plants/{plant_id}", response_model=PlantSummary)
def update_plant(plant_id: str, body: PlantUpdate, user: dict = Depends(registered_user),
                 store: Store = Depends(get_store)):
    """Rename a plant or change its planter in the garden."""
    _owned(store, user, plant_id)
    name = body.name.strip() if body.name is not None else None
    if name == "":
        raise AppError(422, "name_required", "Give your plant a name.")
    plant = store.update_plant(user["id"], plant_id, name=name, planter=body.planter)
    return summary(store, plant)


@router.delete("/plants/{plant_id}", status_code=204)
def delete_plant(plant_id: str, user: dict = Depends(registered_user), store: Store = Depends(get_store)) -> None:
    _owned(store, user, plant_id)
    store.delete_plant(plant_id)


# Garden -------------------------------------------------------------------------
def _garden(store: Store, user: dict) -> Garden:
    return Garden(settings=GardenSettings(**store.get_garden(user["id"])),
                  plants=[summary(store, p) for p in store.plants_for(user["id"])],
                  reminder_interval_days=settings.reminder_interval_days)


@router.get("/garden", response_model=Garden, tags=["garden"])
def get_garden(user: dict = Depends(registered_user), store: Store = Depends(get_store)) -> Garden:
    """The garden view of My plants: its look plus every plant, in the order the owner arranged them."""
    return _garden(store, user)


@router.put("/garden/settings", response_model=GardenSettings, tags=["garden"])
def save_garden_settings(body: GardenSettings, user: dict = Depends(registered_user),
                         store: Store = Depends(get_store)) -> GardenSettings:
    garden = {**body.model_dump(), "name": body.name.strip(), "decorations": list(dict.fromkeys(body.decorations))}
    return GardenSettings(**store.save_garden(user["id"], garden))


@router.put("/garden/layout", response_model=Garden, tags=["garden"])
def save_garden_layout(body: GardenLayout, user: dict = Depends(registered_user),
                       store: Store = Depends(get_store)) -> Garden:
    """Rearranges the garden. Unknown ids are ignored; plants left out keep their order after the rest."""
    store.reorder_plants(user["id"], body.order)
    return _garden(store, user)
