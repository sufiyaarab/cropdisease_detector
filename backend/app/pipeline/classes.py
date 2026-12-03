"""The classes each model head can predict, and which head diagnoses which crop.

The order of each list is part of the model contract (contracts/model_io.md):
the real model must output its scores in exactly this order.

Heads:
  - one disease head per crop with disease data (tomato, apple, corn, wheat, barley, soybean)
  - "general": a symptom head (healthy, leaf spot, rust, ...) that works on any plant. Plants without
    their own disease head (oats, canola, the house plants) are diagnosed with it.
  - the plant head (PLANT_CLASSES): which plant is in the photo.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class ClassInfo:
    label: str
    display_name: str
    category: str  # "disease", "pest" or "healthy"


GENERAL = "general"

CLASSES: dict[str, list[ClassInfo]] = {
    "tomato": [
        ClassInfo("tomato_healthy", "Healthy tomato leaf", "healthy"),
        ClassInfo("tomato_early_blight", "Early blight", "disease"),
        ClassInfo("tomato_late_blight", "Late blight", "disease"),
        ClassInfo("tomato_septoria_leaf_spot", "Septoria leaf spot", "disease"),
        ClassInfo("tomato_spider_mites", "Two-spotted spider mite damage", "pest"),
    ],
    "apple": [
        ClassInfo("apple_healthy", "Healthy apple leaf", "healthy"),
        ClassInfo("apple_scab", "Apple scab", "disease"),
        ClassInfo("apple_cedar_rust", "Cedar apple rust", "disease"),
        ClassInfo("apple_black_rot", "Black rot (frogeye leaf spot)", "disease"),
    ],
    "corn": [
        ClassInfo("corn_healthy", "Healthy corn leaf", "healthy"),
        ClassInfo("corn_northern_leaf_blight", "Northern corn leaf blight", "disease"),
        ClassInfo("corn_common_rust", "Common rust", "disease"),
        ClassInfo("corn_gray_leaf_spot", "Gray leaf spot", "disease"),
    ],
    "wheat": [
        ClassInfo("wheat_healthy", "Healthy wheat leaf", "healthy"),
        ClassInfo("wheat_stripe_rust", "Stripe rust (yellow rust)", "disease"),
        ClassInfo("wheat_leaf_rust", "Leaf rust (brown rust)", "disease"),
        ClassInfo("wheat_septoria", "Septoria leaf blotch", "disease"),
        ClassInfo("wheat_powdery_mildew", "Powdery mildew", "disease"),
    ],
    "barley": [
        ClassInfo("barley_healthy", "Healthy barley leaf", "healthy"),
        ClassInfo("barley_net_blotch", "Net blotch", "disease"),
        ClassInfo("barley_scald", "Scald", "disease"),
    ],
    "soybean": [
        ClassInfo("soybean_healthy", "Healthy soybean leaf", "healthy"),
        ClassInfo("soybean_bacterial_blight", "Bacterial blight", "disease"),
        ClassInfo("soybean_cercospora_leaf_blight", "Cercospora leaf blight", "disease"),
        ClassInfo("soybean_downy_mildew", "Downy mildew", "disease"),
        ClassInfo("soybean_frogeye_leaf_spot", "Frogeye leaf spot", "disease"),
    ],
    GENERAL: [
        ClassInfo("symptom_healthy", "Looks healthy", "healthy"),
        ClassInfo("symptom_leaf_spot", "Leaf spots (fungal or bacterial)", "disease"),
        ClassInfo("symptom_rust", "Rust (orange or brown pustules)", "disease"),
        ClassInfo("symptom_mildew", "Mildew (white or grey coating)", "disease"),
        ClassInfo("symptom_blight", "Blight (large dead patches)", "disease"),
        ClassInfo("symptom_virus", "Virus-like mottling or curling", "disease"),
        ClassInfo("symptom_pest_damage", "Pest damage", "pest"),
        ClassInfo("symptom_yellowing", "Yellowing (nutrients, water or light)", "disease"),
        ClassInfo("symptom_wilting_browning", "Wilting or browning (water, rot or scorch)", "disease"),
    ],
}

# Plants diagnosed by the general symptom head only (no disease head of their own yet).
GENERAL_ONLY: list[str] = ["oats", "canola", "money_tree", "snake_plant", "rattlesnake_plant", "succulent"]

# Every plant the user can pick, in the plant head's order. "other_plant" = a plant the app doesn't support.
CROPS: list[str] = [c for c in CLASSES if c != GENERAL] + GENERAL_ONLY
PLANT_CLASSES: list[str] = [*CROPS, "other_plant"]


def head_for(crop: str) -> str:
    """The model head that diagnoses this crop: its own disease head, or the general symptom head.
    A head name ("general", "tomato", ...) maps to itself."""
    if crop in CLASSES:
        return crop
    if crop in GENERAL_ONLY:
        return GENERAL
    raise ValueError(f"Unsupported crop: {crop}")


def classes_for(crop: str) -> list[ClassInfo]:
    return CLASSES[head_for(crop)]


BY_LABEL: dict[str, ClassInfo] = {c.label: c for items in CLASSES.values() for c in items}
