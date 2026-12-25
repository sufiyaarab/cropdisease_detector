import { describe, expect, it } from "vitest";
import { CROP_OPTIONS, cropLabel, isSymptomsOnly, matchCrops } from "./crops";

describe("crops", () => {
  it("lists each crop once", () => {
    const values = CROP_OPTIONS.map((c) => c.value);
    expect(new Set(values).size).toBe(values.length);
    expect(values).toHaveLength(13);
  });

  it("gives readable names", () => {
    expect(cropLabel("money_tree")).toBe("Money tree");
    expect(cropLabel("tomato")).toBe("Tomato");
  });

  it("marks plants without their own disease list", () => {
    expect(isSymptomsOnly("oats")).toBe(true);
    expect(isSymptomsOnly("wheat")).toBe(false);
    expect(isSymptomsOnly("aloe")).toBe(false);
  });

  it("finds plants by name or other name", () => {
    expect(matchCrops("").length).toBe(CROP_OPTIONS.length);
    expect(matchCrops("Tom").map((c) => c.value)).toEqual(["tomato"]);
    expect(matchCrops("maize").map((c) => c.value)).toEqual(["corn"]);
    expect(matchCrops("sansevieria").map((c) => c.value)).toEqual(["snake_plant"]);
    expect(matchCrops("snake").map((c) => c.value)).toEqual(["snake_plant", "rattlesnake_plant"]);
    expect(matchCrops("banana")).toEqual([]);
  });
});
