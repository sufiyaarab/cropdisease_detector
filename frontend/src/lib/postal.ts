// Remembers the postal area (first 3 characters only) between visits, for outbreak alerts and sharing.
const KEY = "cdm.postal";

export function loadPostalCode(): string {
  try {
    return localStorage.getItem(KEY) ?? "";
  } catch {
    return "";
  }
}

export function storePostalCode(prefix: string): void {
  try {
    localStorage.setItem(KEY, prefix);
  } catch {
    // Private browsing: nothing to remember.
  }
}
