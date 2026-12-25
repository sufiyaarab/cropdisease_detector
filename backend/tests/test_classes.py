"""The crop list, the model heads and the content files stay in step."""
import json
from pathlib import Path
from typing import get_args

import numpy as np
from PIL import Image

from app.pipeline.classes import BY_LABEL, CLASSES, CROPS, GENERAL, GENERAL_ONLY, PLANT_CLASSES, head_for
from app.pipeline.diagnose import diagnose
from app.schemas import Crop

ML_CLASSES = Path(__file__).resolve().parents[2] / "ml" / "configs" / "classes.json"


def test_api_crops_match_the_plant_head():
    assert list(get_args(Crop)) == CROPS
    assert PLANT_CLASSES == CROPS + ["other_plant"]


def test_backend_matches_ml_config():
    raw = json.loads(ML_CLASSES.read_text())
    assert raw["plant"] == PLANT_CLASSES
    assert raw["general_only"] == GENERAL_ONLY
    assert raw["general"] == [c.label for c in CLASSES[GENERAL]]
    assert raw["disease"] == {h: [c.label for c in items] for h, items in CLASSES.items() if h != GENERAL}


def test_every_label_has_a_care_plan():
    data = json.loads((Path(__file__).resolve().parents[1] / "app/data/treatments.json").read_text())
    assert set(BY_LABEL) <= set(data)


def test_routing():
    assert head_for("wheat") == "wheat" and head_for("oats") == GENERAL and head_for("succulent") == GENERAL
    assert head_for("snake_plant") == "snake_plant" and head_for("aloe") == "aloe"
    assert all(items[0].category == "healthy" for items in CLASSES.values())


class GeneralOnlyModel:
    version = "t"

    def predict(self, image, crop):
        n = len(CLASSES[head_for(crop)])
        p = np.full(n, 0.02 / (n - 1))
        p[2] = 0.98  # symptom_rust
        return p


def test_general_only_crop_is_diagnosed_with_symptoms():
    img = Image.new("RGB", (300, 300), (40, 160, 40))
    found = diagnose([img], "oats", GeneralOnlyModel(), 0.70)
    assert found.status == "diagnosed" and found.top.label == "symptom_rust"
