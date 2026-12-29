// The only file that talks to the backend. Pages call these functions
// and never use fetch directly.
import type {
  AlertReview, Attention, Crop, Garden, GardenSettings, NotificationList, OutbreakResponse, PlantDetail, Planter,
  PlantSummary, Preferences, RequestSummary, ScanResult, Session, SupportRequest, TreatmentChange, TreatmentReport,
} from "./types";

const BASE = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";
const SESSION_KEY = "cdm.session";

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
  ) {
    super(message);
  }
}

export function loadSession(): Session | null {
  try {
    const raw = localStorage.getItem(SESSION_KEY);
    return raw ? (JSON.parse(raw) as Session) : null;
  } catch {
    return null;
  }
}

export function storeSession(session: Session | null): void {
  try {
    if (session) localStorage.setItem(SESSION_KEY, JSON.stringify(session));
    else localStorage.removeItem(SESSION_KEY);
  } catch {
    // Private browsing: the session just lasts until the tab closes.
  }
}

// Set by AuthContext so an expired session sends the user back to the login page.
let onSessionExpired: () => void = () => {};
export function setSessionExpiredHandler(handler: () => void): void {
  onSessionExpired = handler;
}

async function request(path: string, init: RequestInit = {}): Promise<Response> {
  const session = loadSession();
  const headers = new Headers(init.headers);
  if (session) headers.set("Authorization", `Bearer ${session.token}`);

  let res: Response;
  try {
    res = await fetch(`${BASE}${path}`, { ...init, headers });
  } catch {
    throw new ApiError(0, "offline", "We could not reach the server. Check your connection and try again.");
  }
  if (res.ok) return res;

  let code = "server_error";
  let message = "Something went wrong on our side. Please try again.";
  try {
    const body = await res.json();
    if (typeof body.code === "string") code = body.code;
    if (typeof body.message === "string") message = body.message;
  } catch {
    // Keep the generic message.
  }
  if (res.status === 401 && session) onSessionExpired();
  throw new ApiError(res.status, code, message);
}

async function json<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await request(path, init);
  return res.status === 204 ? (undefined as T) : ((await res.json()) as T);
}

function send<T>(method: "POST" | "PUT" | "PATCH", path: string, body: unknown): Promise<T> {
  return json<T>(path, { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
}

function post<T>(path: string, body: unknown): Promise<T> {
  return send<T>("POST", path, body);
}

export const api = {
  // guestToken: the guest session being replaced, so its scans move to the account.
  signup: (email: string, password: string, guestToken?: string) =>
    post<Session>("/auth/signup", { email, password, guest_token: guestToken ?? null }),
  login: (email: string, password: string, guestToken?: string) =>
    post<Session>("/auth/login", { email, password, guest_token: guestToken ?? null }),
  google: (credential: string, guestToken?: string) =>
    post<Session>("/auth/google", { credential, guest_token: guestToken ?? null }),
  guest: () => post<Session>("/auth/guest", {}),
  logout: () => json<void>("/auth/logout", { method: "POST" }),

  createScan(crop: Crop, photos: Blob[], plantId?: string): Promise<ScanResult> {
    const form = new FormData();
    form.set("crop", crop);
    if (plantId) form.set("plant_id", plantId);
    photos.forEach((photo, i) => form.append("photos", photo, `photo-${i + 1}.jpg`));
    return json<ScanResult>("/scans", { method: "POST", body: form });
  },
  getScan: (id: string) => json<ScanResult>(`/scans/${encodeURIComponent(id)}`),
  shareScan: (id: string, postalCode: string) =>
    post<ScanResult>(`/scans/${encodeURIComponent(id)}/share`, { postal_code: postalCode }),
  async getScanPhoto(scanId: string, index: number): Promise<Blob> {
    return (await request(`/scans/${encodeURIComponent(scanId)}/photos/${index}`)).blob();
  },

  makeAttention: (scanId: string) =>
    json<Attention>(`/scans/${encodeURIComponent(scanId)}/attention`, { method: "POST" }),
  requestSupport: (kind: "crop" | "condition", name: string) => post<SupportRequest>("/requests", { kind, name }),

  savePlant: (name: string, scanId: string) => post<PlantSummary>("/plants", { name, scan_id: scanId }),
  listPlants: () => json<PlantSummary[]>("/plants"),
  getPlant: (id: string) => json<PlantDetail>(`/plants/${encodeURIComponent(id)}`),
  deletePlant: (id: string) => json<void>(`/plants/${encodeURIComponent(id)}`, { method: "DELETE" }),
  updatePlant: (id: string, changes: { name?: string; planter?: Planter }) =>
    send<PlantSummary>("PATCH", `/plants/${encodeURIComponent(id)}`, changes),

  // Garden view of My plants
  getGarden: () => json<Garden>("/garden"),
  saveGardenSettings: (settings: GardenSettings) => send<GardenSettings>("PUT", "/garden/settings", settings),
  saveGardenLayout: (order: string[]) => send<Garden>("PUT", "/garden/layout", { order }),

  // Notifications (the bell) and email reminder settings
  notifications: () => json<NotificationList>("/notifications"),
  markNotificationsRead: (ids: string[] | null) => post<NotificationList>("/notifications/read", { ids }),
  getPreferences: () => json<Preferences>("/me/preferences"),
  savePreferences: (emailReminders: boolean) =>
    send<Preferences>("PUT", "/me/preferences", { email_reminders: emailReminders }),

  outbreaks: (postalCode: string) =>
    json<OutbreakResponse>(`/outbreaks?postal_code=${encodeURIComponent(postalCode)}`),

  // Administrators only
  adminRequests: () => json<RequestSummary>("/admin/requests"),
  adminTreatments: () => json<TreatmentReport>("/admin/treatments"),
  adminGetTreatment: (label: string) => json<unknown>(`/admin/treatments/${encodeURIComponent(label)}`),
  adminTreatmentLog: () => json<TreatmentChange[]>("/admin/treatments/log"),
  adminUpdateTreatment: (label: string, entry: unknown) =>
    json<TreatmentChange>(`/admin/treatments/${encodeURIComponent(label)}`, {
      method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(entry),
    }),
  adminAlerts: () => json<AlertReview[]>("/admin/alerts"),
  adminDecideAlert: (id: string, decision: "approve" | "dismiss") =>
    post<AlertReview>(`/admin/alerts/${encodeURIComponent(id)}`, { decision }),
};
