"""Copy PlantVillage into the training layout data/<folder>/*.jpg (folder names: see labels.py).

- Tomato, apple and corn disease folders -> their disease labels (crop head + plant head + general head).
- Soybean healthy -> soybean_healthy.
- Every other PlantVillage folder (other tomato diseases, pepper, potato, grape, ...) -> <plant>__<symptom>,
  e.g. other_plant__blight for potato late blight, tomato__virus for tomato mosaic. These photos teach the
  plant head and the general symptom head, so the symptom head sees far more diseases than our crop heads.
  Those folders are capped per folder (--other-per-folder) so no single crop dominates.

Get the images first (about 0.9 GB, colour photos only):
    git clone --depth 1 --filter=blob:none --sparse https://github.com/spMohanty/PlantVillage-Dataset
    cd PlantVillage-Dataset && git sparse-checkout set --no-cone "/raw/color/*"

Then:
    python ml/src/prepare_plantvillage.py PlantVillage-Dataset/raw/color data/ [--other-per-folder 250]
"""
import argparse
import random
import shutil
from pathlib import Path

import labels as L

# PlantVillage folder -> our data folder. Folders not listed go to other_plant (plant head only).
MAPPING = {
    # crop heads (all photos kept)
    "Tomato___healthy": "tomato_healthy",
    "Tomato___Early_blight": "tomato_early_blight",
    "Tomato___Late_blight": "tomato_late_blight",
    "Tomato___Septoria_leaf_spot": "tomato_septoria_leaf_spot",
    "Tomato___Spider_mites Two-spotted_spider_mite": "tomato_spider_mites",
    "Apple___healthy": "apple_healthy",
    "Apple___Apple_scab": "apple_scab",
    "Apple___Cedar_apple_rust": "apple_cedar_rust",
    "Apple___Black_rot": "apple_black_rot",
    "Corn_(maize)___healthy": "corn_healthy",
    "Corn_(maize)___Northern_Leaf_Blight": "corn_northern_leaf_blight",
    "Corn_(maize)___Common_rust_": "corn_common_rust",
    "Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot": "corn_gray_leaf_spot",
    "Soybean___healthy": "soybean_healthy",
}
# general head only (capped): diseases our crop heads don't cover, and other plants with a known symptom
SYMPTOM_ONLY = {
    "Tomato___Bacterial_spot": "tomato__leaf_spot",
    "Tomato___Target_Spot": "tomato__leaf_spot",
    "Tomato___Tomato_mosaic_virus": "tomato__virus",
    "Tomato___Tomato_Yellow_Leaf_Curl_Virus": "tomato__virus",
    "Pepper,_bell___healthy": "other_plant__healthy",
    "Pepper,_bell___Bacterial_spot": "other_plant__leaf_spot",
    "Potato___healthy": "other_plant__healthy",
    "Potato___Early_blight": "other_plant__leaf_spot",
    "Potato___Late_blight": "other_plant__blight",
    "Grape___healthy": "other_plant__healthy",
    "Grape___Black_rot": "other_plant__leaf_spot",
    "Grape___Esca_(Black_Measles)": "other_plant__leaf_spot",
    "Grape___Leaf_blight_(Isariopsis_Leaf_Spot)": "other_plant__leaf_spot",
    "Peach___healthy": "other_plant__healthy",
    "Peach___Bacterial_spot": "other_plant__leaf_spot",
    "Cherry_(including_sour)___healthy": "other_plant__healthy",
    "Cherry_(including_sour)___Powdery_mildew": "other_plant__mildew",
    "Squash___Powdery_mildew": "other_plant__mildew",
    "Strawberry___healthy": "other_plant__healthy",
    "Strawberry___Leaf_scorch": "other_plant__wilting_browning",
    "Orange___Haunglongbing_(Citrus_greening)": "other_plant__yellowing",
    "Blueberry___healthy": "other_plant__healthy",
    "Raspberry___healthy": "other_plant__healthy",
}
IMG_EXT = {".jpg", ".jpeg", ".png"}


def copy(files, out: Path, tag: str = "") -> None:
    out.mkdir(parents=True, exist_ok=True)
    for p in files:
        shutil.copy2(p, out / f"pv_{tag}{p.name}")


def main(src: Path, dst: Path, other_per_folder: int) -> None:
    raw = L.load_raw()
    valid = L.valid_folders(raw)
    bad = {v for v in {**MAPPING, **SYMPTOM_ONLY}.values() if v not in valid}
    assert not bad, f"not labels of ours: {bad}"
    folders = {d.name: d for d in src.iterdir() if d.is_dir()}
    for name in [n for n in {**MAPPING, **SYMPTOM_ONLY} if n not in folders]:
        print(f"  WARNING: PlantVillage folder {name!r} not found, skipped")

    for folder, label in MAPPING.items():
        if folder in folders:
            files = sorted(p for p in folders[folder].glob("*") if p.suffix.lower() in IMG_EXT)
            copy(files, dst / label)
            print(f"{label:32s} <- {folder:45s} {len(files):5d}")

    # Capped folders: a random sample per PlantVillage folder.
    rng = random.Random(42)
    for name, d in sorted(folders.items()):
        if name in MAPPING:
            continue
        label = SYMPTOM_ONLY.get(name, L.OTHER)
        files = sorted(p for p in d.glob("*") if p.suffix.lower() in IMG_EXT)
        rng.shuffle(files)
        tag = name.split("___")[0].split("_")[0].lower() + "_"
        copy(files[:other_per_folder], dst / label, tag)
        print(f"{label:32s} <- {name:45s} {min(len(files), other_per_folder):5d}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("src", type=Path)
    ap.add_argument("dst", type=Path)
    ap.add_argument("--other-per-folder", type=int, default=250)
    a = ap.parse_args()
    main(a.src, a.dst, a.other_per_folder)
