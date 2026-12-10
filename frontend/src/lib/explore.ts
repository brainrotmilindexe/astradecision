/** Client for catalogue analytics (/api/explore/*). */

export interface ExploreVariable {
  key: string;
  label: string;
  unit: string;
  kind: "published" | "derived";
  note: string;
}

export interface ScatterPoint {
  spkid: string;
  pdes: string;
  full_name: string;
  group: string;
  x: number;
  y: number;
}

export interface ScatterResponse {
  x: ExploreVariable;
  y: ExploreVariable;
  group: string;
  matched: number;
  plotted: number;
  sampling: string;
  points: ScatterPoint[];
  correlation: { pearson: number | null; spearman: number | null; n: number; note: string };
  fit: { slope: number; intercept: number; equation: string; note: string } | null;
  note: string;
}

export interface PopulationVariable {
  key: string;
  label: string;
  unit: string;
  kind: string;
  present: number;
  missing: number;
  coverage: number;
  n: number;
  min?: number;
  p25?: number;
  median?: number;
  p75?: number;
  max?: number;
  mean?: number;
  std?: number;
}

export interface PopulationResponse {
  object_count: number;
  by_group: Record<string, number>;
  variables: PopulationVariable[];
  outliers: {
    variable: string;
    label: string;
    unit: string;
    count: number;
    share: number;
    median: number;
    mad: number;
    threshold: string;
  }[];
  outlier_method: string;
  note: string;
}

export interface SimilarResponse {
  target: {
    spkid: string;
    pdes: string;
    full_name: string;
    orbit_group: string;
    a_au: number | null;
    e: number | null;
    i_deg: number | null;
    q_au: number | null;
  };
  metric: {
    features: string[];
    scaling: string;
    distance: string;
    population: number;
    scale: Record<string, number>;
  };
  neighbours: {
    spkid: string;
    pdes: string;
    full_name: string;
    orbit_group: string;
    distance: number;
    a_au: number | null;
    e: number | null;
    i_deg: number | null;
    q_au: number | null;
    delta_a_au: number | null;
    delta_e: number | null;
    delta_i_deg: number | null;
  }[];
  note: string;
}

async function get<T>(path: string): Promise<T> {
  const response = await fetch(`/api${path}`);
  if (!response.ok) {
    let detail = `${response.status} ${response.statusText}`;
    try {
      const body = await response.json();
      if (typeof body.detail === "string") detail = body.detail;
    } catch {
      /* keep the status text */
    }
    throw new Error(detail);
  }
  return (await response.json()) as T;
}

export const exploreApi = {
  variables: () => get<{ variables: ExploreVariable[]; note: string }>("/explore/variables"),
  scatter: (params: { x: string; y: string; group?: string; pha_only?: boolean; limit?: number }) => {
    const search = new URLSearchParams();
    search.set("x", params.x);
    search.set("y", params.y);
    if (params.group && params.group !== "all") search.set("group", params.group);
    if (params.pha_only) search.set("pha_only", "true");
    if (params.limit) search.set("limit", String(params.limit));
    return get<ScatterResponse>(`/explore/scatter?${search.toString()}`);
  },
  population: () => get<PopulationResponse>("/explore/population"),
  similar: (spkid: string, k = 8) =>
    get<SimilarResponse>(`/explore/similar/${encodeURIComponent(spkid)}?k=${k}`),
};
