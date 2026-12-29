"""Requests for crops or conditions the app does not support yet (ER-13, E18).

A request is recorded when a user asks for one from the scan page, and also
automatically when a scan names a crop the app does not support. Administrators
see a summary grouped by name, so the next model update can focus on what is
asked for most.
"""
import re

from fastapi import APIRouter, Depends

from app.deps import current_user, get_store
from app.schemas import SupportRequest, SupportRequestCreate
from app.store import Store

router = APIRouter(prefix="/requests", tags=["requests"])


def normalise(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip().lower().replace("_", " "))


@router.post("", response_model=SupportRequest, status_code=201)
def create_request(body: SupportRequestCreate, user: dict = Depends(current_user),
                   store: Store = Depends(get_store)) -> SupportRequest:
    item = store.add_request(user["id"], body.kind, normalise(body.name), source="user", scan_id=body.scan_id)
    return SupportRequest(**item)
