import { describe, expect, it } from "vitest";
import { normalizeWeights, redistributeWeights } from "./weights";

describe("normalizeWeights", () => {
  it("rescales a positive vector to exactly one", () => {
    const result = normalizeWeights({ a: 2, b: 1, c: 1 }, ["a", "b", "c"]);
    expect(result.a + result.b + result.c).toBeCloseTo(1, 12);
    expect(result.a).toBeCloseTo(0.5, 12);
  });

  it("clips negative weights to zero", () => {
    const result = normalizeWeights({ a: -1, b: 1 }, ["a", "b"]);
    expect(result.a).toBe(0);
    expect(result.b).toBe(1);
  });

  it("falls back to equal weights when everything is zero", () => {
    const result = normalizeWeights({ a: 0, b: 0, c: 0 }, ["a", "b", "c"]);
    expect(result.a).toBeCloseTo(1 / 3, 12);
    expect(result.b).toBeCloseTo(1 / 3, 12);
    expect(result.c).toBeCloseTo(1 - 2 / 3, 12);
  });

  it("ignores criteria that are not active", () => {
    const result = normalizeWeights({ a: 1, b: 1, occ: 5 }, ["a", "b"]);
    expect(Object.keys(result).sort()).toEqual(["a", "b"]);
    expect(result.a + result.b).toBeCloseTo(1, 12);
  });
});

describe("redistributeWeights", () => {
  it("sets the dragged weight and rescales the rest proportionally", () => {
    // Remaining 0.4 is shared in the original 0.4 : 0.2 ratio (2 : 1).
    const result = redistributeWeights({ a: 0.4, b: 0.4, c: 0.2 }, ["a", "b", "c"], "a", 0.6);
    expect(result.a).toBeCloseTo(0.6, 12);
    expect(result.b).toBeCloseTo(0.2666666667, 9);
    expect(result.c).toBeCloseTo(0.1333333333, 9);
    expect(result.a + result.b + result.c).toBeCloseTo(1, 12);
  });

  it("splits equally when the other weights are all zero", () => {
    const result = redistributeWeights({ a: 1, b: 0, c: 0 }, ["a", "b", "c"], "a", 0.5);
    expect(result.a).toBeCloseTo(0.5, 12);
    expect(result.b).toBeCloseTo(0.25, 12);
    expect(result.c).toBeCloseTo(0.25, 12);
  });

  it("allows a criterion to take the entire weight", () => {
    const result = redistributeWeights({ a: 0.5, b: 0.5 }, ["a", "b"], "a", 1);
    expect(result.a).toBeCloseTo(1, 12);
    expect(result.b).toBeCloseTo(0, 12);
  });

  it("clamps out-of-range input", () => {
    const result = redistributeWeights({ a: 0.5, b: 0.5 }, ["a", "b"], "a", 3);
    expect(result.a).toBeCloseTo(1, 12);
    const negative = redistributeWeights({ a: 0.5, b: 0.5 }, ["a", "b"], "a", -2);
    expect(negative.a).toBeCloseTo(0, 12);
  });
});
