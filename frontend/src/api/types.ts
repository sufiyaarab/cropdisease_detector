// Mirrors backend/app/schemas.py. Change both files together
// (the source of truth is contracts/openapi.json).

// Must match Crop in backend/app/schemas.py.
export type Crop =
  | "tomato" | "apple" | "corn" | "wheat" | "barley" | "soybean"
  | "oats" | "canola" | "money_tree" | "snake_plant" | "rattlesnake_plant" | "succulent";

/** Crops with leaf drawings (disease pictures). Other crops get results without pictures for now. */
export type DrawnLeaf = "tomato" | "apple" | "corn";
export type Category = "disease" | "pest" | "healthy";
export type ScanStatus = "diagnosed" | "not_sure" | "rejected";

export interface Session {
  token: string;
  user_id: string;
  /** Empty for guests. */
  email: string;
  /** Guests can scan and check outbreaks, but need an account to save plants. */
  is_guest: boolean;
  role?: "gardener" | "admin";
}

export interface PhotoIssue {
  photo_index: number;
  code: string;
  message: string;
  tip: string;
}

export interface Candidate {
  label: string;
  display_name: string;
  category: Category;
  confidence: number;
}

export interface CareStep {
  title: string;
  detail: string;
  kind: "practice" | "product";
  source: string;
}

export interface CarePlan {
  label: string;
  display_name: string;
  summary: string;
  steps: CareStep[];
  review_status: "draft" | "reviewed";
  disclaimer: string;
  version: number;
}

export type SeverityLevel = "none" | "mild" | "moderate" | "severe";

export interface SpotBox {
  x: number;
  y: number;
  w: number;
  h: number;
}

export interface Severity {
  leaf_pct: number;
  level: SeverityLevel;
  photo_index: number;
  spots: SpotBox[];
  method: "colour_estimate";
}

export interface Attention {
  photo_index: number;
  grid: number[][];
  method: "occlusion";
}

export interface LeafLook {
  leaf: DrawnLeaf;
  lesion: string;
  where: "lower" | "upper" | "all";
}

export interface DiseaseVisuals {
  label: string;
  look: LeafLook;
  examples: string[];
  stages: string[];
  source: string;
}

export interface ScanResult {
  id: string;
  status: ScanStatus;
  crop: Crop;
  created_at: string;
  photo_count: number;
  issues: PhotoIssue[];
  top: Candidate | null;
  candidates: Candidate[];
  care_plan: CarePlan | null;
  model_version: string | null;
  plant_id: string | null;
  changed_from: string | null;
  severity: Severity | null;
  visuals: DiseaseVisuals | null;
  attention: Attention | null;
  /** Set once the owner shared this result with local outbreak alerts. */
  shared_postal_prefix: string | null;
}

export type Planter = "terracotta" | "glazed" | "wooden_box" | "raised_bed" | "hanging" | "stone";
export type GardenTheme = "meadow" | "sunset" | "night" | "greenhouse" | "zen";
export type GardenGround = "grass" | "soil" | "stone" | "sand";
export type Decoration = "fence" | "flowers" | "butterflies" | "lanterns" | "pond" | "birdhouse" | "stepping_stones";
/** From the newest photo check: no problem, a disease or pest, the model wasn't sure, or no checks yet. */
export type PlantHealth = "healthy" | "problem" | "unsure" | "unchecked";

export interface PlantSummary {
  id: string;
  name: string;
  crop: Crop;
  created_at: string;
  scan_count: number;
  latest: Candidate | null;
  latest_scan_at: string | null;
  planter: Planter;
  /** Order in the garden, 0 = first. */
  position: number;
  health: PlantHealth;
  /** Newest photo check, or when the plant was saved. */
  last_update_at: string;
  /** No new photo for the reminder interval (14 days). */
  needs_update: boolean;
}

export interface GardenSettings {
  name: string;
  theme: GardenTheme;
  ground: GardenGround;
  decorations: Decoration[];
}

export interface Garden {
  settings: GardenSettings;
  plants: PlantSummary[];
  reminder_interval_days: number;
}

export interface AppNotification {
  id: string;
  kind: string;
  title: string;
  body: string;
  /** App path to open, e.g. /plants/<id>. */
  link: string | null;
  plant_id: string | null;
  created_at: string;
  read: boolean;
}

export interface NotificationList {
  unread: number;
  items: AppNotification[];
}

export interface Preferences {
  email: string;
  email_reminders: boolean;
  reminder_interval_days: number;
}

export interface PlantDetail extends PlantSummary {
  care_plan: CarePlan | null;
  scans: ScanResult[];
}

export interface LatLng {
  lat: number;
  lng: number;
}

export interface OutbreakAlert {
  id: string;
  crop: Crop;
  label: string;
  display_name: string;
  category: Category;
  postal_prefix: string;
  /** Most recent report (YYYY-MM-DD). */
  reported_on: string;
  /** Different people who reported it (or the sample's count). */
  report_count: number;
  note: string;
  /** The searched postal area, or a neighbouring one. */
  area: "yours" | "nearby";
  is_sample: boolean;
  /** Approximate centre of the postal area, for the map. */
  location: LatLng | null;
  summary: string;
  tips: string[];
}

export interface OutbreakResponse {
  postal_prefix: string;
  center: LatLng | null;
  window_days: number;
  alerts: OutbreakAlert[];
  /** true when any alert shown is a sample. */
  is_sample_data: boolean;
}

// Unsupported crop or condition requests (ER-13)
export interface SupportRequest {
  id: string;
  kind: "crop" | "condition";
  name: string;
  created_at: string;
}

export interface RequestSummaryRow {
  kind: "crop" | "condition";
  name: string;
  requests: number;
  users: number;
  first_at: string;
  last_at: string;
}

export interface RequestSummary {
  total: number;
  rows: RequestSummaryRow[];
}

// Treatment table review (ER-05, E6)
export interface StepCheck {
  title: string;
  kind: "practice" | "product";
  legal_ok: boolean;
  suitable_ok: boolean;
  problems: string[];
}

export interface TreatmentEntryCheck {
  label: string;
  version: number;
  steps: StepCheck[];
  passing: number;
  total: number;
}

export interface TreatmentReport {
  allowable_list_version: string;
  steps_total: number;
  steps_passing: number;
  pass_rate: number;
  labels_with_plan: number;
  labels_total: number;
  entries: TreatmentEntryCheck[];
}

export interface TreatmentChange {
  label: string;
  version: number;
  changed_by: string;
  changed_at: string;
}

// Area alerts waiting for review (ER-11, E14)
export interface AlertReview {
  id: string;
  crop: Crop;
  label: string;
  display_name: string;
  postal_prefix: string;
  users: number;
  first_report: string;
  last_report: string;
  status: "pending" | "approved" | "dismissed";
}
