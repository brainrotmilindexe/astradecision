import { describe, expect, it } from "vitest";
import {
  SCENE_INNER_RADIUS,
  SCENE_OUTER_RADIUS,
  categoryOf,
  distanceRings,
  encounterPosition,
  encounterRadius,
  hasResolvedPosition,
  latLonToVector,
  markerRadius,
  MOON_DISTANCE_AU,
  type NeoApproachLike,
} from "./tracker";

const base: NeoApproachLike = {
  id: "1:100",
  neo_id: "1",
  name: "(2030 AB)",
  des: "2030 AB",
  is_pha: false,
  diameter_min_km: 0.01,
  diameter_max_km: 0.02,
  diameter_mean_km: 0.015,
  velocity_km_s: 12,
  miss_distance_au: 0.05,
  miss_distance_lunar: 19.4,
  close_approach_date: "2030-01-01",
  close_approach_datetime: "2030-Jan-01 12:00",
  epoch_ms: 1893456000000,
  jpl_url: "https://example.invalid",
};

describe("encounterRadius", () => {
  it("maps the nearest encounter inside the scene and preserves ordering", () => {
    const near = encounterRadius(0.01, 0.5, true);
    const far = encounterRadius(0.4, 0.5, true);
    expect(near).toBeGreaterThanOrEqual(SCENE_INNER_RADIUS);
    expect(far).toBeLessThanOrEqual(SCENE_OUTER_RADIUS);
    expect(far).toBeGreaterThan(near);
  });

  it("is monotonic in the measured distance for both scales", () => {
    for (const logScale of [true, false]) {
      const values = [0.002, 0.02, 0.2, 0.4].map((d) => encounterRadius(d, 0.5, logScale));
      expect(values).toEqual([...values].sort((a, b) => a - b));
    }
  });

  it("never divides by zero when the population has no distance", () => {
    expect(Number.isFinite(encounterRadius(0, 0, true))).toBe(true);
    expect(Number.isFinite(encounterRadius(0, 0, false))).toBe(true);
  });
});

describe("markerRadius", () => {
  it("increases with diameter and handles missing diameter", () => {
    const small = markerRadius(0.001, 1);
    const large = markerRadius(0.5, 1);
    expect(large).toBeGreaterThan(small);
    expect(markerRadius(null, 1)).toBeGreaterThan(0);
  });
});

describe("categoryOf", () => {
  it("prioritises PHA, then sub-lunar distance", () => {
    expect(categoryOf({ is_pha: true, miss_distance_lunar: 100 })).toBe("pha");
    expect(categoryOf({ is_pha: false, miss_distance_lunar: 0.8 })).toBe("close");
    expect(categoryOf({ is_pha: false, miss_distance_lunar: 10 })).toBe("standard");
    expect(categoryOf({ is_pha: false, miss_distance_lunar: null })).toBe("standard");
  });
});

describe("encounterPosition", () => {
  it("returns a finite position whose radius matches the distance mapping", () => {
    const position = encounterPosition(base, 0.5, true, 3);
    const radius = Math.hypot(...position);
    expect(Number.isFinite(radius)).toBe(true);
    expect(radius).toBeCloseTo(encounterRadius(base.miss_distance_au, 0.5, true), 6);
  });

  it("is deterministic for the same encounter", () => {
    expect(encounterPosition(base, 0.5, true, 1)).toEqual(encounterPosition(base, 0.5, true, 1));
  });

  it("does not treat angular placement as a physical coordinate", () => {
    // Same distance, different objects => different angles but identical radii.
    const other = { ...base, id: "2:200", neo_id: "2" };
    const a = encounterPosition(base, 0.5, true, 0);
    const b = encounterPosition(other, 0.5, true, 0);
    expect(Math.hypot(...a)).toBeCloseTo(Math.hypot(...b), 6);
    expect(a[0]).not.toBeCloseTo(b[0], 6);
  });
});

describe("Earth-fixed sub-points", () => {
  it("converts geocentric latitude/longitude to a scene vector", () => {
    const east = latLonToVector(0, 0, 2);
    expect(east[0]).toBeCloseTo(2, 9);
    expect(east[1]).toBeCloseTo(0, 9);
    const north = latLonToVector(90, 37, 3);
    expect(north[0]).toBeCloseTo(0, 9);
    expect(north[1]).toBeCloseTo(3, 9);
  });

  it("places a resolved marker radially above its real sub-point", () => {
    const resolved = {
      ...base,
      position: { status: "resolved" as const, lat_deg: 58.75, lon_deg: 2.71 },
    };
    expect(hasResolvedPosition(resolved)).toBe(true);
    const position = encounterPosition(resolved, 0.5, true, 0);
    const radius = encounterRadius(resolved.miss_distance_au, 0.5, true);
    const expected = latLonToVector(58.75, 2.71, radius);
    expect(position[0]).toBeCloseTo(expected[0], 9);
    expect(position[1]).toBeCloseTo(expected[1], 9);
    expect(position[2]).toBeCloseTo(expected[2], 9);
  });

  it("treats pending and unavailable positions as illustrative", () => {
    expect(hasResolvedPosition({ ...base, position: { status: "pending" } })).toBe(false);
    expect(hasResolvedPosition({ ...base, position: { status: "unavailable" } })).toBe(false);
    const pending = { ...base, position: { status: "pending" as const } };
    const illustrative = encounterPosition(pending, 0.5, true, 0);
    const resolved = { ...base, position: { status: "resolved" as const, lat_deg: 0, lon_deg: 0 } };
    expect(encounterPosition(resolved, 0.5, true, 0)).not.toEqual(illustrative);
  });
});

describe("distanceRings", () => {
  it("includes the Moon ring only when it fits the population scale", () => {
    const rings = distanceRings(0.5, true);
    expect(rings.some((ring) => ring.label.startsWith("Moon"))).toBe(true);
    expect(rings.every((ring) => ring.radius >= SCENE_INNER_RADIUS)).toBe(true);
    const tiny = distanceRings(MOON_DISTANCE_AU, true);
    expect(tiny.length).toBeGreaterThanOrEqual(1);
  });
});
