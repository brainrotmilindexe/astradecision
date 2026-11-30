/**
 * Pure helpers for the NeoWs encounter tracker.
 *
 * Scientific honesty rules encoded here:
 * - radial distance comes from the measured close-approach distance;
 * - angular placement is deterministic but illustrative, because NeoWs does
 *   not publish a state vector;
 * - marker size is a visual encoding of the measured diameter, never a claim
 *   about apparent size.
 */

export const AU_KM = 149_597_870.7;
export const MOON_DISTANCE_AU = 0.00257;
export const EARTH_SCENE_RADIUS = 0.32;
export const SCENE_INNER_RADIUS = 0.46;
export const SCENE_OUTER_RADIUS = 3.05;

export type NeoCategory = "pha" | "close" | "standard";

export interface NeoApproachLike {
  id: string;
  neo_id: string;
  name: string;
  des: string;
  is_pha: boolean;
  diameter_min_km: number | null;
  diameter_max_km: number | null;
  diameter_mean_km: number | null;
  velocity_km_s: number;
  miss_distance_au: number;
  miss_distance_lunar: number | null;
  close_approach_date: string;
  close_approach_datetime: string | null;
  epoch_ms: number;
  jpl_url: string | null;
  position?: {
    status: "resolved" | "pending" | "unavailable";
    lat_deg?: number;
    lon_deg?: number;
    lat_text?: string;
    lon_text?: string;
  };
}

function hash01(value: string): number {
  let h = 2166136261;
  for (let i = 0; i < value.length; i += 1) {
    h ^= value.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return ((h >>> 0) % 100000) / 100000;
}

/** Map a measured distance into the scene while preserving ordering. */
export function encounterRadius(distanceAu: number, maxAu: number, logScale: boolean): number {
  const safeDistance = Math.max(0, distanceAu || 0);
  const safeMax = Math.max(maxAu, 0.000001);
  const clamped = Math.min(safeDistance, safeMax);
  if (!logScale) {
    const fraction = clamped / safeMax;
    return SCENE_INNER_RADIUS + fraction * (SCENE_OUTER_RADIUS - SCENE_INNER_RADIUS);
  }
  const scaled = Math.log10(1 + clamped / 0.001);
  const scaledMax = Math.log10(1 + safeMax / 0.001);
  const fraction = scaledMax > 0 ? scaled / scaledMax : 0;
  return SCENE_INNER_RADIUS + fraction * (SCENE_OUTER_RADIUS - SCENE_INNER_RADIUS);
}

/** Visual marker radius: monotonic in measured diameter, deliberately exaggerated. */
export function markerRadius(diameterKm: number | null | undefined, maxDiameterKm: number): number {
  if (!diameterKm || diameterKm <= 0) return 0.014;
  const max = Math.max(maxDiameterKm, diameterKm);
  const fraction = Math.log10(1 + diameterKm / 0.001) / Math.log10(1 + max / 0.001);
  return 0.014 + Math.min(1, Math.max(0, fraction)) * 0.03;
}

export function categoryOf(item: Pick<NeoApproachLike, "is_pha" | "miss_distance_lunar">): NeoCategory {
  if (item.is_pha) return "pha";
  if ((item.miss_distance_lunar ?? Number.POSITIVE_INFINITY) < 1) return "close";
  return "standard";
}

export function categoryColor(category: NeoCategory, selected = false): string {
  if (selected) return "var(--accent-3)";
  if (category === "pha") return "var(--error)";
  if (category === "close") return "var(--warning)";
  return "var(--accent)";
}

export function latLonToVector(latitudeDeg: number, longitudeDeg: number, radius: number): [number, number, number] {
  const lat = (latitudeDeg * Math.PI) / 180;
  const lon = (longitudeDeg * Math.PI) / 180;
  return [
    radius * Math.cos(lat) * Math.cos(lon),
    radius * Math.sin(lat),
    -radius * Math.cos(lat) * Math.sin(lon),
  ];
}

export function hasResolvedPosition(
  item: Pick<NeoApproachLike, "position">,
): item is NeoApproachLike & { position: { status: "resolved"; lat_deg: number; lon_deg: number } } {
  return (
    item.position?.status === "resolved" &&
    Number.isFinite(item.position.lat_deg) &&
    Number.isFinite(item.position.lon_deg)
  );
}

export function encounterPosition(
  item: NeoApproachLike,
  maxAu: number,
  logScale: boolean,
  index = 0,
): [number, number, number] {
  const radius = encounterRadius(item.miss_distance_au, maxAu, logScale);
  if (hasResolvedPosition(item)) {
    // Earth-fixed sub-point from JPL Horizons; the marker sits radially above it.
    return latLonToVector(item.position.lat_deg, item.position.lon_deg, radius);
  }
  // Deterministic pseudo-azimuth so unresolved markers do not jump between renders.
  const azimuth = hash01(`${item.neo_id}:${item.epoch_ms}`) * Math.PI * 2 + index * 0.618;
  const elevation = (hash01(`${item.neo_id}:elevation`) * 2 - 1) * 0.6;
  const horizontal = radius * Math.cos(elevation);
  return [
    horizontal * Math.cos(azimuth),
    radius * Math.sin(elevation),
    horizontal * Math.sin(azimuth),
  ];
}

export function distanceRings(maxAu: number, logScale: boolean): { radius: number; label: string }[] {
  const candidates = [
    { au: MOON_DISTANCE_AU, label: "Moon (0.0026 AU)" },
    { au: 0.05, label: "0.05 AU" },
    { au: 0.1, label: "0.1 AU" },
    { au: 0.2, label: "0.2 AU" },
    { au: 0.5, label: "0.5 AU" },
    { au: 1.0, label: "1 AU" },
  ];
  return candidates
    .filter((ring) => ring.au <= maxAu * 1.05)
    .map((ring) => ({ radius: encounterRadius(ring.au, maxAu, logScale), label: ring.label }));
}

export function formatUtcFromEpoch(epochMs: number): string {
  if (!Number.isFinite(epochMs)) return "—";
  const iso = new Date(epochMs).toISOString();
  return `${iso.slice(0, 10)} ${iso.slice(11, 16)} UTC`;
}

export function lunarLabel(lunar: number | null | undefined): string {
  if (lunar === null || lunar === undefined || !Number.isFinite(lunar)) return "—";
  return `${lunar.toFixed(2)} LD`;
}

export function distanceLabel(au: number | null | undefined): string {
  if (au === null || au === undefined || !Number.isFinite(au)) return "—";
  if (au < 0.01) return `${(au * AU_KM).toLocaleString(undefined, { maximumFractionDigits: 0 })} km`;
  return `${au.toFixed(4)} AU`;
}
