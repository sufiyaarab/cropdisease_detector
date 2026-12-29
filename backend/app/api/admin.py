"""Administrator screens: unsupported-crop requests (ER-13), the treatment table (ER-05, CR-10)
and area alerts waiting for review (ER-11). Every route needs the admin role."""
import uuid
from datetime import date

from fastapi import APIRouter, Depends

from app.alerts.rule import propose_alerts
from app.config import settings
from app.deps import admin_user, get_store
from app.errors import AppError
from app.pipeline.classes import BY_LABEL
from app.schemas import (
    AlertDecision,
    AlertReview,
    RequestSummary,
    RequestSummaryRow,
    StepCheck,
    TreatmentChange,
    TreatmentEntryCheck,
    TreatmentEntryIn,
    TreatmentReport,
)
from app.store import Store, now_utc
from app.treatment.table import TreatmentTable, check_step

router = APIRouter(prefix="/admin", tags=["admin"])


def get_table() -> TreatmentTable:
    from app.treatment.table import table

    return table


# Unsupported requests ----------------------------------------------------------
@router.get("/requests", response_model=RequestSummary)
def request_summary(_: dict = Depends(admin_user), store: Store = Depends(get_store)) -> RequestSummary:
    groups: dict[tuple[str, str], list[dict]] = {}
    requests = store.list_requests()
    for r in requests:
        groups.setdefault((r["kind"], r["name"]), []).append(r)
    rows = [
        RequestSummaryRow(kind=kind, name=name, requests=len(items), users=len({i["user_id"] for i in items}),
                          first_at=min(i["created_at"] for i in items), last_at=max(i["created_at"] for i in items))
        for (kind, name), items in groups.items()
    ]
    rows.sort(key=lambda r: (-r.users, -r.requests, r.name))
    return RequestSummary(total=len(requests), rows=rows)


# Treatment table ---------------------------------------------------------------
def _entry_check(label: str, entry: dict) -> TreatmentEntryCheck:
    steps = []
    for s in entry["steps"]:
        legal_ok, suitable_ok, problems = check_step(s)
        steps.append(StepCheck(title=s["title"], kind=s["kind"], legal_ok=legal_ok, suitable_ok=suitable_ok,
                               problems=problems))
    passing = sum(1 for s in steps if s.legal_ok and s.suitable_ok)
    return TreatmentEntryCheck(label=label, version=entry["version"], steps=steps, passing=passing, total=len(steps))


@router.get("/treatments", response_model=TreatmentReport)
def treatment_report(_: dict = Depends(admin_user), table: TreatmentTable = Depends(get_table)) -> TreatmentReport:
    entries = [_entry_check(label, e) for label, e in sorted(table.entries.items())]
    total = sum(e.total for e in entries)
    passing = sum(e.passing for e in entries)
    return TreatmentReport(
        allowable_list_version=settings.allowable_list_version,
        steps_total=total, steps_passing=passing, pass_rate=round(passing / total, 4) if total else 0.0,
        labels_with_plan=len(set(BY_LABEL) & set(table.entries)), labels_total=len(BY_LABEL), entries=entries,
    )


@router.get("/treatments/log", response_model=list[TreatmentChange])
def treatment_log(_: dict = Depends(admin_user), table: TreatmentTable = Depends(get_table)):
    return [TreatmentChange(**c) for c in reversed(table.log)]


@router.get("/treatments/{label}", response_model=TreatmentEntryIn)
def get_treatment(label: str, _: dict = Depends(admin_user), table: TreatmentTable = Depends(get_table)):
    entry = table.get(label)
    if entry is None:
        raise AppError(404, "unknown_label", "There is no treatment entry for that label.")
    return TreatmentEntryIn(summary=entry["summary"], steps=entry["steps"])


@router.put("/treatments/{label}", response_model=TreatmentChange)
def update_treatment(label: str, body: TreatmentEntryIn, user: dict = Depends(admin_user),
                     table: TreatmentTable = Depends(get_table), store: Store = Depends(get_store)) -> TreatmentChange:
    if label not in BY_LABEL:
        raise AppError(404, "unknown_label", "The model has no such label.")
    for i, step in enumerate(body.steps):
        if step.kind == "product" and step.legal_basis == "non_chemical_practice":
            raise AppError(422, "invalid_legal_basis", f"Step {i + 1} is a product, so it needs the Allowable "
                                                       "List or a named O. Reg. 63/09 exception.")
    change = table.replace(label, body.model_dump(), changed_by=user["email"])
    store.save_treatment_change(label, table.get(label), change)  # kept across restarts
    return TreatmentChange(**change)


# Area alerts -------------------------------------------------------------------
def refresh_alerts(store: Store, today: date | None = None) -> None:
    """Adds newly proposed alerts as pending. Existing ones keep their review status."""
    today = today or now_utc().date()  # UTC, the same calendar the reports are dated in
    reports = store.recent_reports(settings.outbreak_window_days, today)
    alerts = store.list_alerts()
    for p in propose_alerts(reports, today, settings.outbreak_min_reporters, settings.outbreak_window_days):
        pending = next((a for a in alerts if a["status"] == "pending"
                        and a["label"] == p.label and a["postal_prefix"] == p.postal_prefix), None)
        if pending:  # keep the counts current while it waits
            store.save_alert({**pending, "users": p.users, "first_report": p.first_report,
                              "last_report": p.last_report})
            continue
        decided = [a for a in alerts if a["label"] == p.label and a["postal_prefix"] == p.postal_prefix
                   and a["last_report"] >= p.first_report]
        if decided:
            continue  # already reviewed for this wave of reports
        store.save_alert({"id": str(uuid.uuid4()), "crop": p.crop, "label": p.label, "postal_prefix": p.postal_prefix,
                          "users": p.users, "first_report": p.first_report, "last_report": p.last_report,
                          "status": "pending"})


def _review(a: dict) -> AlertReview:
    return AlertReview(**a, display_name=BY_LABEL[a["label"]].display_name)


@router.get("/alerts", response_model=list[AlertReview])
def list_alerts(_: dict = Depends(admin_user), store: Store = Depends(get_store)):
    refresh_alerts(store)
    order = {"pending": 0, "approved": 1, "dismissed": 2}
    return [_review(a) for a in sorted(store.list_alerts(), key=lambda a: (order[a["status"]], a["postal_prefix"]))]


@router.post("/alerts/{alert_id}", response_model=AlertReview)
def decide_alert(alert_id: str, body: AlertDecision, _: dict = Depends(admin_user),
                 store: Store = Depends(get_store)) -> AlertReview:
    alert = store.get_alert(alert_id)
    if alert is None:
        raise AppError(404, "alert_not_found", "We could not find that alert.")
    if alert["status"] != "pending":
        raise AppError(409, "already_reviewed", "This alert has already been reviewed.")
    alert = store.save_alert({**alert, "status": "approved" if body.decision == "approve" else "dismissed"})
    return _review(alert)
