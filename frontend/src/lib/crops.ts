// Every plant the app supports, in the order the backend lists them (CROPS in backend/app/pipeline/classes.py).
import type { Crop } from "../api/types";

export interface CropOption {
  value: Crop;
  label: string;
  group: "crop" | "house";
  /** true: no disease list of its own yet, so results name the symptom (leaf spot, rust, ...), not the disease. */
  symptomsOnly: boolean;
  /** Other names people search for ("maize", "sansevieria"). */
  aliases?: string[];
}

export const CROP_OPTIONS: CropOption[] = [
  { value: "tomato", label: "Tomato", group: "crop", symptomsOnly: false },
  { value: "apple", label: "Apple", group: "crop", symptomsOnly: false },
  { value: "corn", label: "Corn", group: "crop", symptomsOnly: false, aliases: ["maize"] },
  { value: "wheat", label: "Wheat", group: "crop", symptomsOnly: false },
  { value: "barley", label: "Barley", group: "crop", symptomsOnly: false },
  { value: "soybean", label: "Soybean", group: "crop", symptomsOnly: false, aliases: ["soy", "soya"] },
  { value: "snake_plant", label: "Snake plant", group: "house", symptomsOnly: false, aliases: ["sansevieria", "dracaena"] },
  { value: "aloe", label: "Aloe vera", group: "house", symptomsOnly: false },
  { value: "oats", label: "Oats", group: "crop", symptomsOnly: true, aliases: ["oat"] },
  { value: "canola", label: "Canola", group: "crop", symptomsOnly: true, aliases: ["rapeseed"] },
  { value: "money_tree", label: "Money tree", group: "house", symptomsOnly: true, aliases: ["pachira"] },
  { value: "rattlesnake_plant", label: "Rattlesnake plant", group: "house", symptomsOnly: true, aliases: ["calathea", "goeppertia", "prayer plant"] },
  { value: "succulent", label: "Succulent", group: "house", symptomsOnly: true, aliases: ["echeveria", "jade", "cactus"] },
];

const BY_VALUE = new Map(CROP_OPTIONS.map((c) => [c.value, c]));

/** Display name for a crop value ("money_tree" -> "Money tree"). */
export function cropLabel(crop: Crop): string {
  return BY_VALUE.get(crop)?.label ?? crop;
}

export function isSymptomsOnly(crop: Crop): boolean {
  return BY_VALUE.get(crop)?.symptomsOnly ?? false;
}

export const CROP_GROUPS = [
  { key: "crop", title: "Garden and field crops" },
  { key: "house", title: "House plants" },
] as const;

function normalise(text: string): string {
  return text.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-z ]/g, " ").trim();
}

/** Plants whose name or other name contains the search text, for the plant picker's search box. */
export function matchCrops(query: string): CropOption[] {
  const q = normalise(query);
  if (!q) return CROP_OPTIONS;
  return CROP_OPTIONS.filter((c) => [c.label, ...(c.aliases ?? [])].some((name) => normalise(name).includes(q)));
}

const LAST_CROP_KEY = "cdm.lastCrop";

/** The plant picked last time, so the picker can offer it first. */
export function loadLastCrop(): Crop | null {
  try {
    const value = localStorage.getItem(LAST_CROP_KEY);
    return value && BY_VALUE.has(value as Crop) ? (value as Crop) : null;
  } catch {
    return null;
  }
}

export function storeLastCrop(crop: Crop): void {
  try {
    localStorage.setItem(LAST_CROP_KEY, crop);
  } catch {
    // Private browsing: nothing to remember.
  }
}
