import { describe, expect, it } from "vitest";
import { CROP_OPTIONS, cropLabel, isSymptomsOnly } from "./crops";

describe("crops", () => {
  it("lists each crop once", () => {
    const values = CROP_OPTIONS.map((c) => c.value);
    expect(new Set(values).size).toBe(values.length);
    expect(values).toHaveLength(12);
  });

  it("gives readable names", () => {
    expect(cropLabel("money_tree")).toBe("Money tree");
    expect(cropLabel("tomato")).toBe("Tomato");
  });

  it("marks plants without their own disease list", () => {
    expect(isSymptomsOnly("oats")).toBe(true);
    expect(isSymptomsOnly("wheat")).toBe(false);
  });
});
