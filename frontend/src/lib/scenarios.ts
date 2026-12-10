/** Client for saved analytical scenarios and report generation. */

export interface ScenarioFilters {
  search?: string | null;
  min_dv?: number | null;
  max_dv?: number | null;
  min_duration?: number | null;
  max_duration?: number | null;
  min_diameter?: number | null;
  max_diameter?: number | null;
  occ_max?: number | null;
  orbit_class?: string | null;
  matched_only?: boolean;
  data_quality?: "any" | "complete" | "partial";
}

export interface Scenario {
  uid: string;
  name: string;
  description: string;
  snapshot_uid: string | null;
  criteria: string[];
  weights: Record<string, number>;
  normalization: "minmax" | "percentile";
  filters: ScenarioFilters;
  last_run_uid: string | null;
  last_run_at: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface ScenarioRunResponse {
  scenario: Scenario;
  analysis: Record<string, any>;
  report: { markdown: string; json: string };
}

export interface ReportEntry {
  analysis_uid: string;
  kind: string;
  created_at: string | null;
  model_version: string;
  seed: number | null;
  markdown: string;
  json: string;
}

async function send<T>(path: string, method: string, body?: unknown): Promise<T> {
  const response = await fetch(`/api${path}`, {
    method,
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) {
    let detail = `${response.status} ${response.statusText}`;
    try {
      const payload = await response.json();
      if (typeof payload.detail === "string") detail = payload.detail;
      else if (Array.isArray(payload.detail)) {
        detail = payload.detail
          .map((item: { loc?: (string | number)[]; msg?: string }) =>
            `${(item.loc || []).filter((x) => x !== "body").join(".")}: ${item.msg}`)
          .join("; ");
      }
    } catch {
      /* keep the status text */
    }
    throw new Error(detail);
  }
  return (await response.json()) as T;
}

export const scenariosApi = {
  list: () => send<{ scenarios: Scenario[]; count: number }>("/scenarios", "GET"),
  create: (body: {
    name: string;
    description?: string;
    criteria: string[];
    weights: Record<string, number>;
    normalization: string;
    filters?: ScenarioFilters;
    snapshot_uid?: string | null;
  }) => send<Scenario>("/scenarios", "POST", body),
  remove: (uid: string) => send<{ deleted: string }>(`/scenarios/${uid}`, "DELETE"),
  run: (uid: string) => send<ScenarioRunResponse>(`/scenarios/${uid}/run`, "POST"),
  reports: (kind?: string) =>
    send<{ reports: ReportEntry[]; formats: Record<string, string> }>(
      `/reports${kind ? `?kind=${kind}` : ""}`,
      "GET",
    ),
};
