const BASE = "/api";

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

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
      else if (Array.isArray(body.detail)) {
        detail = body.detail
          .map((d: { loc?: (string | number)[]; msg?: string }) =>
            `${(d.loc || []).filter((x) => x !== "body").join(".")}: ${d.msg}`)
          .join("; ");
      } else if (body.detail) detail = JSON.stringify(body.detail);
    } catch {
      /* keep status text */
    }
    throw new ApiError(detail, response.status);
  }
  return (await response.json()) as T;
}

export interface Criterion {
  key: string;
  label: string;
  short_label: string;
  unit: string;
  direction: "cost" | "benefit";
  source: string;
  definition: string;
  color: string;
  exploratory: boolean;
  active?: boolean;
}

export interface BreakdownEntry {
  criterion: string;
  label: string;
  direction: string;
  unit: string;
  source: string;
  raw: number | null;
  normalized: number;
  weight: number;
  contribution: number;
  color: string;
  exploratory: boolean;
}

export interface Candidate {
  id: number;
  des: string;
  fullname: string;
  spkid: string | null;
  orbit_class: string | null;
  min_dv_km_s: number | null;
  min_dv_duration_days: number | null;
  min_duration_days: number | null;
  min_duration_dv_km_s: number | null;
  diameter_km: number | null;
  diameter_sigma_km: number | null;
  diameter_source: string | null;
  diameter_method: string | null;
  diameter_min_km: number | null;
  diameter_max_km: number | null;
  h_mag: number | null;
  albedo: number | null;
  occ: number | null;
  sbdb_condition_code: number | null;
  n_via_traj: number | null;
  obs_flag?: string | null;
  radar_snr_a?: number | null;
  matched_sbdb: boolean;
  completeness: number;
  missing_fields: string[];
  quality_flags: string[];
  exclusion_reason: string | null;
  rank?: number;
  score?: number;
  baseline_rank?: number | null;
  rank_delta?: number | null;
  pareto?: boolean;
  dominated_by_count?: number | null;
  dominates_count?: number | null;
  breakdown?: BreakdownEntry[];
  normalized?: Record<string, number>;
}

export interface DatasetMeta {
  snapshot_uid: string;
  status: string;
  created_at: string | null;
  completed_at: string | null;
  nhats_count: number;
  sbdb_count: number;
  matched_count: number;
  eligible_count: number;
  excluded_count: number;
  duplicate_count: number;
  checksum: string;
  nhats_version: string | null;
  sbdb_version: string | null;
  nhats_endpoint: string;
  nhats_params: Record<string, unknown>;
  sbdb_endpoint: string;
  sbdb_params: Record<string, unknown>;
  software_version: string;
  is_latest?: boolean;
  raw_nhats_path: string | null;
  raw_sbdb_path: string | null;
}

export interface Population {
  total_in_snapshot: number;
  after_filters?: number;
  ranked: number;
  excluded_missing_active_criteria: number;
  pareto_count?: number;
  returned?: number;
}

export interface RankResponse {
  kind: string;
  analysis_uid: string | null;
  created_at: string;
  duration_ms: number;
  dataset: DatasetMeta;
  criteria: Criterion[];
  active_criteria: string[];
  weights: Record<string, number>;
  normalization: string;
  filters: Record<string, unknown>;
  population: Population;
  exclusions: { id: number; des: string; reason: string }[];
  summary: {
    ranked: number;
    pareto_count: number;
    score_min: number;
    score_max: number;
    score_mean: number;
    score_median: number;
    score_std: number;
    histogram: { bin_edges: number[]; counts: number[] };
  };
  top: { id: number; des: string; fullname: string; score: number; rank: number; pareto: boolean }[];
  candidates: Candidate[];
  model: Record<string, unknown>;
}

export interface ParetoResponse {
  kind: string;
  analysis_uid: string;
  dataset: DatasetMeta;
  criteria: Criterion[];
  active_criteria: string[];
  weights: Record<string, number>;
  normalization: string;
  population: Population;
  summary: {
    criteria: string[];
    population: number;
    pareto_count: number;
    dominated_count: number;
    frontier_share: number;
    directions: Record<string, string>;
    interpretation: string;
  };
  frontier: Candidate[];
  candidates: Candidate[];
}

export interface MonteCarloCandidate extends Candidate {
  top1_count: number;
  top1_freq: number;
  top3_freq: number;
  top5_freq: number;
  top_k: number;
  mean_rank: number;
  median_rank: number | null;
  median_rank_exact?: boolean;
  rank_std: number;
  best_rank: number;
  worst_rank: number;
  mean_score: number;
  score_std: number;
  score_min: number;
  score_max: number;
}

export interface MonteCarloResponse {
  kind: string;
  analysis_uid: string;
  created_at: string;
  dataset: DatasetMeta;
  criteria: Criterion[];
  active_criteria: string[];
  config: Record<string, unknown>;
  population: Population;
  caveat: string;
  result: {
    simulations: number;
    seed: number;
    alpha: Record<string, number>;
    criteria: string[];
    candidate_count: number;
    weights_summary: Record<string, { mean: number; std: number; min: number; max: number; alpha: number }>;
    stability: {
      top1_entropy_nats: number;
      top1_entropy_normalised: number;
      distinct_winners: number;
      leader_top1_freq: number;
      mean_rank_std: number;
      max_rank_std: number;
      top_k: number;
    };
    candidates: MonteCarloCandidate[];
    rank_distribution: {
      id: number;
      des: string;
      des_full: string;
      counts_first_20: number[];
      count_beyond_20: number;
    }[];
    scenario_winners: { id: number; des: string; des_full: string; count: number; frequency: number }[];
    reproducibility: Record<string, unknown>;
    duration_ms: number;
  };
}

export interface FindingCandidate {
  id: number;
  des: string;
  fullname: string;
  rank: number;
  score: number;
  pareto: boolean;
  dominated_by_count: number | null;
  top1_freq: number | null;
  top3_freq: number | null;
  mean_rank: number | null;
  rank_std: number | null;
}

export interface FindingsResponse {
  kind: "findings";
  created_at: string;
  cached: boolean;
  cache_age_seconds?: number;
  duration_ms: number;
  dataset: DatasetMeta;
  criteria: Criterion[];
  active_criteria: string[];
  weights: Record<string, number>;
  normalization: string;
  filters: Record<string, unknown>;
  population: Population;
  simulation: {
    simulations: number;
    seed: number;
    alpha: Record<string, number>;
    sampler: string;
    caveat: string;
  };
  findings: FindingCandidate[];
}

export interface SensitivityResponse {
  kind: string;
  analysis_uid: string;
  dataset: DatasetMeta;
  active_criteria: string[];
  criteria: Criterion[];
  population: Population;
  result: {
    criteria: string[];
    weights: Record<string, number>;
    normalization: string;
    top_k: number;
    population: number;
    weight_sensitivity: {
      criteria: string[];
      base_weights: Record<string, number>;
      top_k: number;
      steps: number;
      sweeps: Record<
        string,
        {
          weight: number;
          spearman_vs_base: number | null;
          top_k_overlap: number;
          top_candidate_index: number;
          rank_shift_max: number;
        }[]
      >;
    };
    normalization_comparison: {
      spearman_between_methods: number;
      kendall_between_methods: number;
      max_rank_shift: number;
      mean_rank_shift: number;
      top_k_overlap: number;
      changed_candidates: number;
      methods: Record<string, { ranks: number[]; scores: number[]; top_candidate_index: number }>;
    };
    criterion_correlations: {
      criteria: string[];
      matrix: { criterion: string; values: (number | null)[] }[];
    };
    filter_sensitivity: {
      key: string;
      label: string;
      population: number;
      top_k_overlap_with_base: number;
      top_candidate: string;
      excluded: number;
    }[];
  };
}

export interface DataStatus {
  has_data: boolean;
  snapshot: DatasetMeta | null;
  counts: Record<string, number>;
  freshness_hours: number | null;
  stale: boolean | null;
  message?: string;
  source_health?: Record<string, unknown>;
  missing_by_criterion?: Record<string, number>;
  diameter_sources?: Record<string, number>;
  criteria: Criterion[];
  presets: {
    key: string;
    name: string;
    description: string;
    criteria: string[];
    weights: Record<string, number>;
  }[];
  software_version: string;
  model_version: string;
}

export interface PipelineJob {
  uid: string;
  kind: string;
  status: string;
  stage: string;
  progress: number;
  message: string;
  config: Record<string, unknown>;
  result: Record<string, unknown>;
  error: string | null;
  logs: { ts: string; stage: string; message: string; traceback?: string }[];
  created_at: string | null;
  started_at: string | null;
  finished_at: string | null;
}

export interface ExportArtifact {
  uid: string;
  kind: string;
  format: string;
  filename: string;
  size_bytes: number;
  run_uid: string | null;
  meta: Record<string, unknown>;
  created_at: string;
  download_url: string;
}

export interface NeoPosition {
  status: "resolved" | "pending" | "unavailable";
  lat_deg?: number;
  lon_deg?: number;
  lat_text?: string;
  lon_text?: string;
  ra_deg?: number;
  dec_deg?: number;
  gmst_deg?: number;
  epoch_utc?: string;
  method?: string;
  derived?: boolean;
  resolved_target?: string | null;
  retrieved_at?: string;
  source?: string;
  source_url?: string;
  accuracy_note?: string;
  reason?: string;
  cached?: boolean;
}

export interface NeoApproach {
  id: string;
  neo_id: string;
  neo_reference_id: string;
  name: string;
  des: string;
  is_pha: boolean;
  is_sentry: boolean;
  absolute_magnitude_h: number | null;
  diameter_min_km: number | null;
  diameter_max_km: number | null;
  diameter_mean_km: number | null;
  velocity_km_s: number;
  velocity_km_h: number | null;
  miss_distance_au: number;
  miss_distance_km: number | null;
  miss_distance_lunar: number | null;
  close_approach_date: string;
  close_approach_datetime: string | null;
  epoch_ms: number;
  orbiting_body: string;
  jpl_url: string | null;
  data_quality: Record<string, string>;
  missing_fields: string[];
  position?: NeoPosition;
}

export interface TrackerFeedResponse {
  kind: "neo_feed";
  generated_at: string;
  last_updated: string | null;
  cached: boolean;
  stale: boolean;
  source: {
    name: string;
    endpoint: string;
    documentation: string;
    provider: string;
    api_key_mode: string;
    request_note: string;
    position_source: {
      name: string;
      endpoint: string;
      documentation: string;
      center: string;
      method: string;
      accuracy_note: string;
    };
  };
  window: { start_date: string; end_date: string; days: number; api_windows: number };
  counts: {
    approaches: number;
    unique_objects: number;
    pha_approaches: number;
    pha_objects: number;
    within_one_lunar_distance: number;
    rejected_records: number;
  };
  extremes: {
    closest: NeoApproach | null;
    fastest: NeoApproach | null;
    largest: NeoApproach | null;
    min_miss_distance_au: number | null;
    max_miss_distance_au: number | null;
    max_velocity_km_s: number | null;
    max_diameter_km: number | null;
  };
  missing_fields: Record<string, number>;
  completeness: {
    raw_element_count: number;
    element_count_checked: number;
    element_count_mismatches: {
      start_date: string;
      end_date: string;
      reported: number;
      returned_unique_objects: number;
    }[];
    raw_approaches: number;
    raw_objects: number;
    normalised_approaches: number;
    normalised_objects: number;
    duplicates_removed: number;
    rejected_records: number;
    non_earth_approaches: number;
    objects_without_earth_approach: number;
    complete: boolean;
    method: string;
  };
  validation: { rejected_records: number; reasons: string[]; rules: string[] };
  requests: Record<string, unknown>[];
  warnings: string[];
  coverage: {
    requested_days: number;
    api_windows: number;
    fresh_windows: number;
    cached_windows: number;
    stale_windows: number;
    failed_windows: number;
    failed_ranges: { start_date: string; end_date: string; error: string | null }[];
    stale_ranges: { start_date: string; end_date: string; retrieved_at: string | null }[];
    complete: boolean;
    partial: boolean;
  };
  approaches: NeoApproach[];
  position_summary: {
    total: number;
    resolved: number;
    pending: number;
    unavailable: number;
    source: string;
  };
  disclaimer: string;
  position_note: string;
  software_version: string;
}

export interface TrackerObjectDetail {
  kind: "neo_detail";
  neo_id: string;
  retrieved_at: string | null;
  cached: boolean;
  stale: boolean;
  source: {
    name: string;
    endpoint: string;
    documentation: string;
    api_key_mode: string;
    position_source: {
      name: string;
      endpoint: string;
      documentation: string;
      center: string;
      method: string;
      accuracy_note: string;
    };
  };
  object: {
    id: string;
    name: string;
    des: string;
    is_pha: boolean;
    is_sentry: boolean;
    absolute_magnitude_h: number | null;
    diameter_min_km: number | null;
    diameter_max_km: number | null;
    diameter_mean_km: number | null;
    jpl_url: string | null;
    orbital_data_available: boolean;
  };
  orbital_data: {
    orbit_class_type: string | null;
    orbit_class_description: string | null;
    orbit_class_range: string | null;
    elements: Record<string, string | number | null>;
  };
  close_approaches: NeoApproach[];
  position_summary: {
    total: number;
    resolved: number;
    pending: number;
    unavailable: number;
    source: string;
  };
  links: Record<string, string>;
  data_notes: string[];
  disclaimer: string;
  software_version: string;
}

export interface SnapshotComparisonResponse {
  kind: "snapshot_comparison";
  created_at: string;
  duration_ms: number;
  summary: {
    base: ComparisonSnapshotSummary;
    target: ComparisonSnapshotSummary;
    common_population: {
      count: number;
      added_candidates: number;
      removed_candidates: number;
      added_examples: string[];
      removed_examples: string[];
    };
    rankings: {
      own_population: {
        top_k: number;
        top_before: string[];
        top_after: string[];
        top_k_overlap: number;
        entrants: string[];
        leavers: string[];
        note: string;
      };
      common_population: {
        top_k: number;
        spearman: number;
        kendall: number;
        own_population_spearman: number;
        top_k_overlap: number;
        max_rank_change: number;
        mean_abs_rank_change: number;
        moved_more_than_10: number;
        moved_more_than_100: number;
        value_stable: {
          count: number;
          spearman: number | null;
          top_k_overlap: number | null;
          note: string;
        };
        note: string;
      };
    };
    criterion_changes: {
      shared_candidates: number;
      value_stable_count: number;
      values_changed_count: number;
      changed_by_criterion: Record<string, number>;
      examples: { des: string; changed: string[]; before: Record<string, number>; after: Record<string, number> }[];
      explanation: string;
    };
    pareto: {
      own_population: {
        count_before: number;
        count_after: number;
        retained: number;
        new_entrants: number;
        lost: number;
        new_entrant_examples: string[];
        lost_examples: string[];
      };
      common_population: {
        count_before: number;
        count_after: number;
        retained: number;
        new_entrants: number;
        lost: number;
        jaccard: number;
        new_entrant_examples: string[];
        lost_examples: string[];
      };
    };
    movers: {
      des: string;
      fullname: string;
      rank_before: number;
      rank_after: number;
      rank_change: number;
      rank_before_own_population: number;
      rank_after_own_population: number;
      delta_v_before: number | null;
      delta_v_after: number | null;
      duration_before: number | null;
      duration_after: number | null;
      diameter_before: number | null;
      diameter_after: number | null;
      frontier_before: boolean;
      frontier_after: boolean;
    }[];
    methodology_note: string;
  };
  criteria: Criterion[];
  active_criteria: string[];
  weights: Record<string, number>;
  normalization: string;
  dataset: { base: DatasetMeta; target: DatasetMeta };
  model: Record<string, any>;
}

export interface ComparisonSnapshotSummary {
  uid: string;
  created_at: string | null;
  nhats_params: Record<string, unknown>;
  nhats_records: number;
  matched: number;
  ranked: number;
  excluded_missing_active: number;
  pareto_count: number;
  top: { des: string; score: number; rank: number; pareto: boolean }[];
}

export interface AnalysisRunSummary {
  uid: string;
  kind: string;
  created_at: string;
  config: Record<string, unknown>;
  seed: number | null;
  duration_ms: number;
  model_version: string;
  input_digest: string | null;
  summary: Record<string, unknown>;
}

export const api = {
  status: () => request<DataStatus>("/data/status"),
  datasets: () => request<{ datasets: DatasetMeta[] }>("/datasets"),
  experiments: () => request<{ experiments: Record<string, any>[] }>("/experiments"),
  experiment: (slug: string) => request<Record<string, any>>(`/experiments/${slug}`),
  audit: (snapshot?: string) =>
    request<Record<string, any>>(`/data/audit${snapshot ? `?snapshot_uid=${snapshot}` : ""}`),
  connectivity: () => request<Record<string, any>>("/data/connectivity"),
  rawUrl: (kind: "nhats" | "sbdb" | "requests", snapshot?: string) =>
    `${BASE}/data/raw/${kind}${snapshot ? `?snapshot_uid=${snapshot}` : ""}`,
  rank: (body: Record<string, unknown>) =>
    request<RankResponse>("/analysis/rank", { method: "POST", body: JSON.stringify(body) }),
  pareto: (body: Record<string, unknown>) =>
    request<ParetoResponse>("/analysis/pareto", { method: "POST", body: JSON.stringify(body) }),
  monteCarlo: (body: Record<string, unknown>) =>
    request<MonteCarloResponse>("/analysis/monte-carlo", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  findings: (body: Record<string, unknown>) =>
    request<FindingsResponse>("/analysis/findings", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  sensitivity: (body: Record<string, unknown>) =>
    request<SensitivityResponse>("/analysis/sensitivity", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  statistics: (body: Record<string, unknown>) =>
    request<Record<string, any>>("/analysis/statistics", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  compare: (body: Record<string, unknown>) =>
    request<Record<string, any>>("/analysis/compare", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  compareSnapshots: (body: Record<string, unknown>) =>
    request<SnapshotComparisonResponse>("/analysis/snapshot-comparison", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  trackerFeed: (params: { start_date: string; end_date: string; refresh?: boolean }) => {
    const query = new URLSearchParams({
      start_date: params.start_date,
      end_date: params.end_date,
      refresh: String(Boolean(params.refresh)),
    });
    return request<TrackerFeedResponse>(`/tracker/feed?${query.toString()}`);
  },
  trackerObject: (neoId: string, epochMs?: number) => {
    const query = epochMs ? `?epoch_ms=${encodeURIComponent(String(epochMs))}` : "";
    return request<TrackerObjectDetail>(`/tracker/neo/${encodeURIComponent(neoId)}${query}`);
  },
  runs: (kind?: string) =>
    request<{ runs: AnalysisRunSummary[] }>(`/analysis/runs${kind ? `?kind=${kind}` : ""}`),
  run: (uid: string) => request<Record<string, any>>(`/analysis/runs/${uid}`),
  asteroid: (id: number, refresh = false, normalization = "minmax") =>
    request<Record<string, any>>(
      `/asteroids/${id}?refresh=${refresh}&normalization=${normalization}`,
    ),
  asteroids: (params: string) => request<Record<string, any>>(`/asteroids?${params}`),
  methodology: (asteroidId?: number) =>
    request<Record<string, any>>(
      `/methodology${asteroidId ? `?asteroid_id=${asteroidId}` : ""}`,
    ),
  profiles: () =>
    request<{
      presets: DataStatus["presets"];
      custom: Record<string, any>[];
    }>("/profiles"),
  createProfile: (body: Record<string, unknown>) =>
    request<Record<string, any>>("/profiles", { method: "POST", body: JSON.stringify(body) }),
  updateProfile: (uid: string, body: Record<string, unknown>) =>
    request<Record<string, any>>(`/profiles/${uid}`, {
      method: "PUT",
      body: JSON.stringify(body),
    }),
  deleteProfile: (uid: string) =>
    request<Record<string, any>>(`/profiles/${uid}`, { method: "DELETE" }),
  jobs: () => request<{ jobs: PipelineJob[]; stage_totals: Record<string, string[]> }>("/pipeline/jobs"),
  job: (uid: string) => request<PipelineJob>(`/pipeline/jobs/${uid}`),
  startJob: (kind: string, config: Record<string, unknown>) =>
    request<{ uid: string; kind: string; status: string }>("/pipeline/jobs", {
      method: "POST",
      body: JSON.stringify({ kind, config }),
    }),
  retryJob: (uid: string) =>
    request<Record<string, any>>(`/pipeline/jobs/${uid}/retry`, { method: "POST" }),
  exports: () => request<{ exports: ExportArtifact[] }>("/exports"),
  createExport: (body: Record<string, unknown>) =>
    request<ExportArtifact>("/exports", { method: "POST", body: JSON.stringify(body) }),
};
