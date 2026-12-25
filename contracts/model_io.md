# Model interface

This is the agreement between the ML code (`ml/`) and the backend (`backend/app/pipeline/`).
The backend is written against it using a stub, so the real model can be swapped in later.

## What the backend calls

```python
class Classifier(Protocol):
    version: str
    def predict(self, image: PIL.Image.Image, crop: str) -> np.ndarray: ...
```

- **image**: RGB photo that already passed validation. The classifier does its own resize (224 x 224) and normalisation, using the same settings as training.
- **crop**: any value of `CROPS` in `backend/app/pipeline/classes.py` (tomato, apple, corn, wheat, barley, soybean,
  snake_plant, aloe, oats, canola, money_tree, rattlesnake_plant, succulent). `head_for(crop)` picks the head: the crop's own
  disease head when it has one, otherwise the `general` symptom head.
- **returns**: probabilities that sum to 1, one per class, **after temperature scaling**, in the exact order of `classes_for(crop)` in `backend/app/pipeline/classes.py`.

The trained model (`TFLiteClassifier`) also has `predict_plant(image)`: probabilities for which plant is in the photo,
in `PLANT_CLASSES` order (`CROPS`, then `other_plant`). The app doesn't use it yet; the plan is to ask the
user to confirm the crop when it disagrees with their choice or is under 0.70, and to show no diagnosis for `other_plant`.

## Model outputs

One shared EfficientNet-B0 backbone and one small head per output, each giving logits:

| Output | Classes | Trained on |
| --- | --- | --- |
| `plant` | `PLANT_CLASSES` | every photo whose plant is known (other_plant = plants we don't support) |
| `tomato`, `apple`, `corn`, `wheat`, `barley`, `soybean`, `snake_plant`, `aloe` | `CLASSES[crop]` | photos of that crop with a known disease |
| `general` | `symptom_healthy`, `symptom_leaf_spot`, `symptom_rust`, `symptom_mildew`, `symptom_blight`, `symptom_virus`, `symptom_pest_damage`, `symptom_yellowing`, `symptom_wilting_browning` | every photo whose symptom is known, any plant (crop diseases are mapped with `general_map`) |

Crops without their own disease head (oats, canola, money_tree, rattlesnake_plant, succulent:
`GENERAL_ONLY`) are diagnosed with the `general` head. A crop moves to its own head when enough labelled disease
photos exist for it.

Probabilities = softmax(logits / T), with T per head from `calibration.json`.

## What ML publishes with every model version (Hugging Face Hub)

| File | Contents |
| --- | --- |
| `model.tflite` | EfficientNet-B0 with the plant head, the crop heads and the general head (outputs named plant / tomato / apple / corn / wheat / barley / soybean / snake_plant / aloe / general, logits). Made by `ml/src/train.py`, loaded by `backend/app/pipeline/tflite_model.py` |
| `classes.json` | `plant` list, `disease` lists per crop, `general_only`, `general` and `general_map`, same order as the outputs |
| `calibration.json` | `temperature` per head; `healthy_threshold` per crop head and for `general` (optional, v0.2+) |
| `preprocess.json` | Input size, mean and standard deviation |
| `metrics.json` | Per head: precision, recall, F1, F2 per class, missed-disease and false-alarm rates, on field photos and per source |

## Rules

1. Changing a label or the order of a class list (disease, general or plant) is a contract change. Update `classes.py`, `ml/configs/classes.json`, `Crop` in `schemas.py` (and `contracts/openapi.json`, `frontend/src/api/types.ts`), the treatment data and this file in one pull request. `backend/tests/test_classes.py` checks that the backend and the ML config agree.
   - Adding a crop with disease data: new list under `disease`, its labels in `general_map`, add it to `plant` after the other disease crops, retrain.
   - Adding a plant without disease data: add it to `general_only` and to `plant` before `other_plant`, retrain. It is diagnosed with the general head.
2. The backend marks a result "not sure" when the top probability is under 0.70 (`CONFIDENCE_THRESHOLD`), or when
   the top class is healthy and its probability is under the head's `healthy_threshold` (a missed disease costs more
   than a false alarm). Model folders without `healthy_threshold` use 0.70 for healthy too.
3. Photos with several leaves: with `TILE_SCAN=true` the backend also runs the model on overlapping half-size tiles
   (`predict_with_plant`, one model run gives both the crop head and the plant head) and keeps a tile's answer only
   when the plant head sees the crop and the tile shows a disease at ≥ 0.70.
4. Tier 2: the YOLOv8n leaf detector crops the photo **before** `predict`. This interface does not change.
