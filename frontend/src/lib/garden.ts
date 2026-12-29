import type { PlantSummary } from "../api/types";

/** What the plant's name stake says about its newest photo check. */
export function healthText(plant: Pick<PlantSummary, "health" | "latest">): string {
  switch (plant.health) {
    case "healthy": return "Healthy";
    case "problem": return plant.latest?.display_name ?? "Needs care";
    case "unsure": return "Not sure yet";
    default: return "No check yet";
  }
}

/** The list with one item moved to a new index. Returns the same array when nothing changes. */
export function moved<T extends { id: string }>(items: T[], id: string, to: number): T[] {
  const from = items.findIndex((p) => p.id === id);
  if (from < 0 || to < 0 || to >= items.length || from === to) return items;
  const next = [...items];
  const [item] = next.splice(from, 1);
  next.splice(to, 0, item);
  return next;
}
