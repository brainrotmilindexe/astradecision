const BASE = "/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!response.ok) {
    let detail = `${response.status} ${response.statusText}`;
    try {
      const body = await response.json();
      if (typeof body.detail === "string") detail = body.detail;
      else if (body.detail) detail = JSON.stringify(body.detail);
    } catch {
      /* keep status text */
    }
    throw new Error(detail);
  }
  return (await response.json()) as T;
}

export interface CalculationSpec {
  id: string;
  name: string;
  category: string;
  equation: string;
  variables: string[];
  unit: string;
  assumptions: string[];
  implementation: string;
  validation: string;
  version: string;
}

export interface RegistryResponse {
  calculation_version: string;
  constants: Record<string, string | number>;
  statuses: string[];
  calculations: CalculationSpec[];
}

export interface CalculationItem {
  calculation_id: string;
  name?: string;
  version?: string;
  equation?: string;
  unit: string;
  status: string;
  value: string | number | boolean | null;
  inputs?: Record<string, unknown>;
  source?: string;
  reason?: string | null;
  notes?: string[];
  assumptions?: string[];
  measured?: boolean;
  input_digest?: string;
}

export interface ProfileSection {
  key: string;
  title: string;
  status: string;
  note?: string | null;
  items: CalculationItem[];
}

export interface AsteroidProfile {
  identity: {
    designation: string;
    full_name: string;
    stable_id: string | null;
    domains: string[];
    classification: string | null;
    group: string | null;
    pha: boolean | null;
    calculation_version: string;
    computed_at: string;
  };
  sections: ProfileSection[];
  reliability: {
    missing_inputs: string[];
    source_conflicts: string[];
    validation_warnings: string[];
    calculations_without_inputs: string[];
  };
  status_summary: Record<string, string>;
  assumed_albedo: number | null;
  input_digest: string;
  dataset_uid?: string | null;
  stored?: { created: number; reused: number; superseded: number };
}

export interface BatchRow {
  designation: string;
  full_name: string;
  stable_id: string | null;
  classification: string | null;
  semi_major_axis_au: number | null;
  eccentricity: number | null;
  inclination_deg: number | null;
  perihelion_au: number | null;
  aphelion_au: number | null;
  period_days: number | null;
  mean_motion_deg_day: number | null;
  specific_energy_au2_day2: number | null;
  derived_group: string | null;
  diameter_km: number | null;
  diameter_status: string;
  calculated_status: Record<string, string>;
}

export interface ResearchSnapshot {
  uid: string;
  name: string;
  description: string;
  dataset_kind: string;
  dataset_uid: string;
  dataset_version: string;
  calculation_version: string;
  config: Record<string, unknown>;
  seed: number | null;
  checksum: string;
  frozen: boolean;
  software_version: string;
  duration_ms: number;
  created_at: string | null;
  summary?: Record<string, number | null>;
  outputs?: {
    population: Record<string, number | null>;
    ranking: { top: { rank: number; des: string; fullname: string; score: number; pareto: boolean }[] };
    pareto: { count: number; share: number | null };
    monte_carlo?: { stability: Record<string, number>; winners: { des: string; frequency: number }[] };
    config: Record<string, unknown>;
  };
  verify?: { stored_checksum: string; recomputed_checksum: string };
}

export interface Claim {
  id: string;
  section: string;
  label: string;
  path: string;
  value: unknown;
  unit: string;
  formatted: string;
  calculation_id: string;
  status: string;
  snapshot_uid: string;
}

export interface Paper {
  uid: string;
  snapshot_uid: string;
  snapshot_checksum: string;
  version: number;
  title: string;
  checksum: string;
  claims: number;
  claims_detail?: Claim[];
  approved: boolean;
  stale: boolean;
  created_at: string | null;
  markdown?: string;
  blocks?: Record<string, unknown>[];
  downloads: Record<string, string>;
  verification?: { verified: boolean; claims: number; mismatches: unknown[] };
}

export interface Overview {
  calculation_version: string;
  datasets: {
    catalogue: { uid: string | null; object_count: number };
    nhats: { uid: string | null; eligible_count: number };
  };
  snapshots: ResearchSnapshot[];
  papers: Paper[];
  experiments: { key: string; title: string; status: string; note?: string }[];
}

export const researchApi = {
  registry: () => request<RegistryResponse>("/compute/registry"),
  overview: () => request<Overview>("/research/overview"),
  compute: (identifier: string, assumedAlbedo?: number) =>
    request<AsteroidProfile>(
      `/compute/asteroid/${encodeURIComponent(identifier)}?include_analysis=true${
        assumedAlbedo ? `&assumed_albedo=${assumedAlbedo}` : ""
      }`,
    ),
  history: (identifier: string) =>
    request<{ records: Record<string, unknown>[] }>(`/compute/history/${encodeURIComponent(identifier)}`),
  batch: (identifiers: string[]) =>
    request<{ count: number; columns: string[]; rows: BatchRow[]; errors: { identifier: string; error: string }[] }>(
      "/compute/batch",
      { method: "POST", body: JSON.stringify({ identifiers }) },
    ),
  createSnapshot: (body: Record<string, unknown>) =>
    request<ResearchSnapshot>("/research/snapshots", { method: "POST", body: JSON.stringify(body) }),
  snapshots: () => request<{ count: number; snapshots: ResearchSnapshot[] }>("/research/snapshots"),
  snapshot: (uid: string) => request<ResearchSnapshot>(`/research/snapshots/${uid}`),
  reproduce: (uid: string) =>
    request<{ identical: boolean; stored_checksum: string; recomputed_checksum: string; duration_ms: number }>(
      `/research/snapshots/${uid}/reproduce`,
      { method: "POST" },
    ),
  generatePaper: (uid: string) =>
    request<Paper>(`/research/snapshots/${uid}/paper`, { method: "POST" }),
  papers: () => request<{ count: number; papers: Paper[] }>("/research/papers"),
  paper: (uid: string) => request<Paper>(`/research/papers/${uid}`),
  claims: (uid: string) =>
    request<{ claims: Claim[]; verification: { verified: boolean; mismatches: unknown[] } }>(
      `/research/papers/${uid}/claims`,
    ),
  approve: (uid: string) =>
    request<{ approved: boolean; verification: { verified: boolean } }>(
      `/research/papers/${uid}/approve`,
      { method: "POST" },
    ),
  consistency: (uid: string) =>
    request<Record<string, unknown>>(`/research/consistency/${uid}`),
  impact: (datasetUid: string) =>
    request<Record<string, unknown>>(`/research/impact?dataset_uid=${encodeURIComponent(datasetUid)}`),
  experiments: () => request<{ experiments: Overview["experiments"] }>("/research/experiments"),
  runExperiment: (key: string, snapshotUid?: string) =>
    request<Record<string, unknown>>(`/research/experiments/${key}/run`, {
      method: "POST",
      body: JSON.stringify({ snapshot_uid: snapshotUid || null, simulations: 500 }),
    }),
  fileUrl: (uid: string, fmt: string) => `${BASE}/research/papers/${uid}/file/${fmt}`,
  figureUrl: (uid: string, name: string) => `${BASE}/research/snapshots/${uid}/figures/${name}.svg`,
  batchCsvUrl: () => `${BASE}/compute/batch?format=csv`,
};
