import { describe, expect, it } from "vitest";
import { timeAgo } from "../components/NotificationBell";
import { healthText, moved } from "./garden";

const items = [{ id: "a" }, { id: "b" }, { id: "c" }];

describe("garden helpers", () => {
  it("moves a plant to a new place", () => {
    expect(moved(items, "a", 2).map((i) => i.id)).toEqual(["b", "c", "a"]);
    expect(moved(items, "c", 0).map((i) => i.id)).toEqual(["c", "a", "b"]);
    expect(moved(items, "b", 1)).toBe(items);
    expect(moved(items, "b", 5)).toBe(items);
    expect(moved(items, "missing", 0)).toBe(items);
  });

  it("describes plant health in plain words", () => {
    expect(healthText({ health: "healthy", latest: null })).toBe("Healthy");
    expect(healthText({ health: "problem", latest: { label: "x", display_name: "Early blight", category: "disease", confidence: 0.9 } }))
      .toBe("Early blight");
    expect(healthText({ health: "unchecked", latest: null })).toBe("No check yet");
  });
});

describe("timeAgo", () => {
  it("says how long ago a notification arrived", () => {
    const now = Date.parse("2026-12-28T12:00:00Z");
    expect(timeAgo("2026-12-28T11:59:40Z", now)).toBe("just now");
    expect(timeAgo("2026-12-28T09:00:00Z", now)).toMatch(/3 hours ago/);
    expect(timeAgo("2026-12-26T12:00:00Z", now)).toMatch(/2 days ago/);
  });
});
