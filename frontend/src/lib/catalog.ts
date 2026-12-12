/** Client for the broad near-Earth object catalogue (/api/catalog/*).
 *
 * This domain is separate from the NHATS mission-target population: objects here
 * are not scored, ranked or filtered by mission accessibility.
 */

export type OrbitGroup = "Apollo" | "Amor" | "Aten" | "Atira";

export interface CatalogMeta {
  uid: string;
  status: string;
  created_at: string | null;
  completed_at: string | null;
  source: string;
  source_version: string;
  endpoint: string;
  query_fields: string[];
  query_params: Record<string, string>;
  reported_count: number | null;
  object_count: number;
  rejected_count: number;
  duplicate_count: number;
  checksum: string | null;
  raw_path: string | null;
  error: string | null;
}

export interface Summary {
  count: number;
  min?: number;
  median?: number;
  max?: number;
  mean?: number;
}

export interface Histogram {
  edges: number[];
  counts: number[];
  overflow?: number;
}

export interface CatalogStatistics {
  object_count: number;
  by_group: Record<string, number>;
  pha_count: number;
  diameter_available: number;
  diameter_coverage: number;
  albedo_available: number;
  named_objects: number;
  class_mismatches: number;
  with_condition_code: number;
  extreme_semimajor_axis: number;
  hyperbolic_like_eccentricity: number;
  a_au: Summary;
  e: Summary;
  i_deg: Summary;
  q_au: Summary;
  ad_au: Summary;
  diameter_km: Summary;
  histograms: { a_au: Histogram; e: Histogram; i_deg: Histogram };
  units: Record<string, string>;
}

export interface CatalogStatus {
  has_catalog: boolean;
  catalog: CatalogMeta | null;
  statistics?: CatalogStatistics;
  snapshots: number;
  refresh: {
    running: boolean;
    started_at: string | null;
    finished_at: string | null;
    error: string | null;
    uid: string | null;
  };
  domains?: Record<string, unknown>;
  message?: string;
}

export interface NeoRow {
  spkid: string;
  pdes: string;
  name: string | null;
  full_name: string;
  orbit_class: string | null;
  orbit_group: string;
  class_mismatch: boolean;
  pha: boolean | null;
  a_au: number | null;
  e: number | null;
  i_deg: number | null;
  om_deg: number | null;
  w_deg: number | null;
  ma_deg: number | null;
  q_au: number | null;
  ad_au: number | null;
  period_days: number | null;
  period_years: number | null;
  epoch_jd: number | null;
  h_mag: number | null;
  diameter_km: number | null;
  diameter_source: string;
  albedo: number | null;
  condition_code: number | null;
  missing_fields: string[];
  data_source: string;
}

export interface CatalogList {
  catalog: CatalogMeta;
  total: number;
  page: number;
  page_size: number;
  pages: number;
  sort: string;
  order: string;
  objects: NeoRow[];
}

export interface NeoDetail {
  object: NeoRow;
  published: Record<string, number | string | boolean | null>;
  derived: {
    orbit_group: string;
    period_years: number | null;
    class_mismatch: boolean;
    perihelion_km: number | null;
    aphelion_km: number | null;
    mean_orbital_speed_km_s: number | null;
  };
  provenance: {
    source: string;
    catalog_uid: string;
    retrieved_at: string | null;
    endpoint: string;
    query_fields: string[];
    checksum: string | null;
  };
  notes: string[];
}

export interface CatalogFilters {
  search?: string;
  group?: string;
  min_diameter?: number;
  max_diameter?: number;
  min_h?: number;
  max_h?: number;
  min_inclination?: number;
  max_inclination?: number;
  min_eccentricity?: number;
  max_eccentricity?: number;
  min_a?: number;
  max_a?: number;
  pha_only?: boolean;
  has_diameter?: boolean;
  class_mismatch?: boolean;
  sort?: string;
  order?: "asc" | "desc";
  page?: number;
  page_size?: number;
}

function queryString(filters: CatalogFilters): string {
  const params = new URLSearchParams();
  Object.entries(filters).forEach(([key, value]) => {
    if (value === undefined || value === null || value === "" || value === false) return;
    params.set(key, String(value));
  });
  return params.toString();
}

async function get<T>(path: string): Promise<T> {
  const response = await fetch(`/api${path}`);
  if (!response.ok) {
    let detail = `${response.status} ${response.statusText}`;
    try {
      const body = await response.json();
      if (typeof body.detail === "string") detail = body.detail;
      else if (body.detail) detail = JSON.stringify(body.detail);
    } catch {
      /* keep the status text */
    }
    throw new Error(detail);
  }
  return (await response.json()) as T;
}

export const catalogApi = {
  status: () => get<CatalogStatus>("/catalog/status"),
  groups: () => get<{ definitions: { name: string; code: string; criterion: string; description: string }[] }>("/catalog/groups"),
  list: (filters: CatalogFilters) => get<CatalogList>(`/catalog/objects?${queryString(filters)}`),
  object: (spkid: string) => get<NeoDetail>(`/catalog/objects/${encodeURIComponent(spkid)}`),
  exportUrl: (filters: CatalogFilters) => `/api/catalog/export.csv?${queryString(filters)}`,
  refresh: async () => {
    const response = await fetch("/api/catalog/refresh", { method: "POST" });
    if (!response.ok) throw new Error(`${response.status} ${response.statusText}`);
    return (await response.json()) as Record<string, unknown>;
  },
};

export function groupTone(group: string): "info" | "good" | "warn" | "neutral" {
  if (group === "Apollo") return "info";
  if (group === "Amor") return "good";
  if (group === "Aten") return "warn";
  if (group === "Atira") return "neutral";
  return "neutral";
}
