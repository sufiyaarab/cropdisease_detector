"""Care plan engine.

Rule from Report 2 and the PDR (E6): nothing is shown unless it passes BOTH checks,
worked out in app/treatment/table.py:
  - legal check:       allowed for home gardeners in Ontario (Allowable List / O. Reg. 63/09)
  - suitability check: recommended for this problem by a cited source, reviewed and in date

The seed file contains only non-chemical practices, and they are still drafts
(no suitability source yet). While any shown step is a draft, the plan is
marked "draft" and carries a disclaimer. Set SHOW_DRAFT_STEPS=false in
production so unreviewed practices are hidden instead. Products are never shown
as drafts.
"""
import os

from app.pipeline.classes import BY_LABEL
from app.schemas import CarePlan, CareStep
from app.treatment.table import TreatmentTable, check_step

DRAFT_DISCLAIMER = (
    "Draft guidance for development. It has not been reviewed against Ontario (OMAFRA) "
    "recommendations yet, and it is not a substitute for advice from a local expert."
)
REVIEWED_DISCLAIMER = "General guidance for Ontario home gardens. Ask a local expert if the problem keeps spreading."


def build_care_plan(
    label: str, show_drafts: bool | None = None, table: TreatmentTable | None = None
) -> CarePlan | None:
    if table is None:
        from app.treatment.table import table
    entry = table.get(label)
    if entry is None:
        return None
    if show_drafts is None:
        show_drafts = os.getenv("SHOW_DRAFT_STEPS", "true").lower() == "true"

    steps: list[CareStep] = []
    any_draft = False
    for raw in entry["steps"]:
        legal_ok, suitable_ok, _ = check_step(raw)
        if not legal_ok:
            continue  # never shown, draft mode or not
        if not suitable_ok:
            if raw["kind"] == "product" or not show_drafts:
                continue  # a product needs both checks, always
            any_draft = True
            source = raw.get("draft_note") or "Draft: not yet reviewed against OMAFRA guidance."
        else:
            source = raw["suitability_source"]
        steps.append(CareStep(title=raw["title"], detail=raw["detail"], kind=raw["kind"], source=source))

    return CarePlan(
        label=label,
        display_name=BY_LABEL[label].display_name,
        summary=entry["summary"],
        steps=steps,
        review_status="draft" if any_draft else "reviewed",
        disclaimer=DRAFT_DISCLAIMER if any_draft else REVIEWED_DISCLAIMER,
        version=entry["version"],
    )
