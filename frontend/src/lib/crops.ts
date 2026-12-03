// Every plant the app supports, in the order the backend lists them (CROPS in backend/app/pipeline/classes.py).
import type { Crop } from "../api/types";

export interface CropOption {
  value: Crop;
  label: string;
  group: "crop" | "house";
  /** true: no disease list of its own yet, so results name the symptom (leaf spot, rust, ...), not the disease. */
  symptomsOnly: boolean;
}

export const CROP_OPTIONS: CropOption[] = [
  { value: "tomato", label: "Tomato", group: "crop", symptomsOnly: false },
  { value: "apple", label: "Apple", group: "crop", symptomsOnly: false },
  { value: "corn", label: "Corn", group: "crop", symptomsOnly: false },
  { value: "wheat", label: "Wheat", group: "crop", symptomsOnly: false },
  { value: "barley", label: "Barley", group: "crop", symptomsOnly: false },
  { value: "soybean", label: "Soybean", group: "crop", symptomsOnly: false },
  { value: "oats", label: "Oats", group: "crop", symptomsOnly: true },
  { value: "canola", label: "Canola", group: "crop", symptomsOnly: true },
  { value: "money_tree", label: "Money tree", group: "house", symptomsOnly: true },
  { value: "snake_plant", label: "Snake plant", group: "house", symptomsOnly: true },
  { value: "rattlesnake_plant", label: "Rattlesnake plant", group: "house", symptomsOnly: true },
  { value: "succulent", label: "Succulent", group: "house", symptomsOnly: true },
];

const BY_VALUE = new Map(CROP_OPTIONS.map((c) => [c.value, c]));

/** Display name for a crop value ("money_tree" -> "Money tree"). */
export function cropLabel(crop: Crop): string {
  return BY_VALUE.get(crop)?.label ?? crop;
}

export function isSymptomsOnly(crop: Crop): boolean {
  return BY_VALUE.get(crop)?.symptomsOnly ?? false;
}
