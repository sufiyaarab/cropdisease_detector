"""Class lists and the data-folder naming convention (shared by training, metrics and the data scripts).

Heads of the model (configs/classes.json):
  plant    which plant is in the photo (every photo with a known plant)
  <crop>   one disease head per crop that has disease data (tomato, apple, corn, wheat, barley, soybean, snake_plant, aloe)
  general  symptom head (healthy, leaf spot, rust, mildew, ...) for every plant, trained on every photo
           whose symptom is known. Plants without their own disease head (oats, canola, most house plants)
           are diagnosed with this head only.

A training photo lives in data/<folder>/, and the folder name says what is known about it:
  data/wheat_stripe_rust/       a disease label: plant=wheat, wheat head=stripe rust, general=rust (general_map)
  data/oats__rust/              <plant>__<symptom>: plant=oats, general=rust, no disease head
  data/other_plant__blight/     same, for plants the app doesn't support (still teaches the general head)
  data/succulent/               a bare plant: plant=succulent only (species photos, health unknown)
  data/other_plant/             same, other plants
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OTHER = "other_plant"
GENERAL = "general"
SEP = "__"


def load_raw() -> dict:
    return json.loads((ROOT / "configs/classes.json").read_text())


def check(raw: dict) -> None:
    crops, general_only = list(raw["disease"]), list(raw.get("general_only", []))
    assert raw["plant"] == crops + general_only + [OTHER], (
        "plant list must be the disease crops, then the general_only plants, then other_plant")
    assert raw["general"][0] == "symptom_healthy", "general head: symptom_healthy must be first"
    for labels in raw["disease"].values():
        assert labels[0].endswith("_healthy"), f"{labels[0]}: the healthy class must be first in every disease head"
    every = [lab for labels in raw["disease"].values() for lab in labels]
    missing = [lab for lab in every if lab not in raw["general_map"]]
    assert not missing, f"general_map has no symptom for {missing}"
    bad = {v for v in raw["general_map"].values() if v not in raw["general"]}
    assert not bad, f"general_map uses unknown symptoms {bad}"


def heads(raw: dict) -> dict[str, list[str]]:
    """Every output of the model, in export order: plant, the crop heads, general."""
    return {"plant": raw["plant"], **raw["disease"], GENERAL: raw["general"]}


def symptom_short(label: str) -> str:
    return label.removeprefix("symptom_")


def valid_folders(raw: dict) -> set[str]:
    """Every folder name data/ may contain."""
    disease = {lab for labels in raw["disease"].values() for lab in labels}
    plants = set(raw["plant"])
    combos = {f"{p}{SEP}{symptom_short(s)}" for p in plants for s in raw["general"]}
    return disease | plants | combos


def targets_for(folder: str, raw: dict) -> dict[str, int] | None:
    """Training targets for a data folder: {head: class index, or -1 = this photo doesn't train that head}.
    None if the folder name isn't one of ours."""
    t = {h: -1 for h in heads(raw)}
    for crop, labels in raw["disease"].items():
        if folder in labels:
            t["plant"] = raw["plant"].index(crop)
            t[crop] = labels.index(folder)
            t[GENERAL] = raw["general"].index(raw["general_map"][folder])
            return t
    plant, _, symptom = folder.partition(SEP)
    if plant not in raw["plant"]:
        return None
    t["plant"] = raw["plant"].index(plant)
    if symptom:
        full = f"symptom_{symptom}"
        if full not in raw["general"]:
            return None
        t[GENERAL] = raw["general"].index(full)
    return t
