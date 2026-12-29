"""Administrator-maintained treatment table (ER-05, CR-10, E6).

Every step carries the two checks from the PDR, and both are worked out from the
entry's own fields every time, never stored as a yes/no that can go stale:

  legal check        practice: a non-chemical practice, or a named legal basis.
                     product:  on Ontario's Allowable List, naming the list version
                               the app is set to (ALLOWABLE_LIST_VERSION), or a named
                               O. Reg. 63/09 exception.
  suitability check  a source (product label or OMAFRA guide) that recommends the
                     step for this problem, who reviewed it, and a review date no
                     older than REVIEW_VALID_DAYS. A missing or expired review fails.

A product is never shown unless both checks pass. A practice that passes the legal
check but not yet the suitability check is shown only as a marked draft while
SHOW_DRAFT_STEPS=true (development), and hidden otherwise.

Every change made by an administrator gets a new version number and a log entry
(who, when), so the version shown with a care plan can be traced to its review.
"""
import copy
import json
from datetime import date, datetime, timezone
from pathlib import Path

from app.config import settings

SEED_FILE = Path(__file__).parent.parent / "data" / "treatments.json"


def check_step(step: dict, today: date | None = None, list_version: str | None = None,
               valid_days: int | None = None) -> tuple[bool, bool, list[str]]:
    """Returns (legal_ok, suitable_ok, problems) for one step."""
    today = today or datetime.now(timezone.utc).date()
    list_version = settings.allowable_list_version if list_version is None else list_version
    valid_days = settings.review_valid_days if valid_days is None else valid_days
    problems: list[str] = []

    basis, ref = step.get("legal_basis"), (step.get("legal_reference") or "").strip()
    if basis is None:
        problems.append("No legal basis")
        legal_ok = False
    elif basis == "non_chemical_practice":
        legal_ok = step["kind"] == "practice"
        if not legal_ok:
            problems.append("A product cannot use the non-chemical practice basis")
    elif basis == "allowable_list":
        legal_ok = bool(ref) and bool(list_version) and step.get("allowable_list_version") == list_version
        if not ref:
            problems.append("Allowable List entry not named")
        if not list_version:
            problems.append("The app has no Allowable List version set (ALLOWABLE_LIST_VERSION)")
        elif step.get("allowable_list_version") != list_version:
            problems.append(f"Reviewed against list version '{step.get('allowable_list_version') or 'none'}', "
                            f"current is '{list_version}'")
    else:  # o_reg_63_09_exception
        legal_ok = bool(ref)
        if not ref:
            problems.append("O. Reg. 63/09 exception not named")

    reviewed_on = step.get("reviewed_on")
    if isinstance(reviewed_on, str):
        reviewed_on = date.fromisoformat(reviewed_on)
    suitable_ok = True
    if not (step.get("suitability_source") or "").strip():
        problems.append("No suitability source (product label or OMAFRA guide)")
        suitable_ok = False
    if not (step.get("reviewed_by") or "").strip() or reviewed_on is None:
        problems.append("Not reviewed yet")
        suitable_ok = False
    elif reviewed_on > today:
        problems.append("Review date is in the future")
        suitable_ok = False
    elif (today - reviewed_on).days > valid_days:
        problems.append(f"Review expired ({reviewed_on.isoformat()})")
        suitable_ok = False
    return legal_ok, suitable_ok, problems


class TreatmentTable:
    def __init__(self, seed: dict | None = None) -> None:
        data = seed if seed is not None else json.loads(SEED_FILE.read_text())
        self.entries: dict[str, dict] = {label: {"version": 1, **copy.deepcopy(e)} for label, e in data.items()}
        self.log: list[dict] = []

    def apply_changes(self, changes: list[dict]) -> None:
        """Replays administrator edits saved in the database (oldest first), so they survive restarts."""
        for c in changes:
            self.entries[c["label"]] = {"version": c["version"], "summary": c["entry"]["summary"],
                                        "steps": c["entry"]["steps"]}
            self.log.append({"label": c["label"], "version": c["version"], "changed_by": c["changed_by"],
                             "changed_at": c["changed_at"]})

    def get(self, label: str) -> dict | None:
        return self.entries.get(label)

    def replace(self, label: str, entry: dict, changed_by: str) -> dict:
        version = self.entries[label]["version"] + 1 if label in self.entries else 1
        steps = [{**s, "reviewed_on": s["reviewed_on"].isoformat() if isinstance(s.get("reviewed_on"), date)
                  else s.get("reviewed_on")} for s in entry["steps"]]
        self.entries[label] = {"version": version, "summary": entry["summary"], "steps": steps}
        change = {"label": label, "version": version, "changed_by": changed_by,
                  "changed_at": datetime.now(timezone.utc)}
        self.log.append(change)
        return change


table = TreatmentTable()
