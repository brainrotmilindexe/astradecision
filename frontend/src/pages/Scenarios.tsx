import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, FlaskConical, Play, Save, Trash2 } from "lucide-react";
import { api, Candidate, Criterion } from "../lib/api";
import { Scenario, ScenarioRunResponse, scenariosApi } from "../lib/scenarios";
import { Badge, EmptyState, ErrorBox, Field, Note, Panel, PanelHeader, PageHeader, Spinner } from "../components/ui";

const CRITERION_ORDER = ["delta_v", "duration", "diameter", "occ"];

function normalise(raw: Record<string, number>, criteria: string[]): Record<string, number> {
  const total = criteria.reduce((sum, key) => sum + Math.max(0, raw[key] || 0), 0);
  if (total <= 0) {
    const equal = 1 / criteria.length;
    return Object.fromEntries(criteria.map((key) => [key, Number(equal.toFixed(6))]));
  }
  const out: Record<string, number> = {};
  criteria.forEach((key) => {
    out[key] = Number((Math.max(0, raw[key] || 0) / total).toFixed(6));
  });
  // Absorb rounding drift into the largest weight so the sum is exactly 1.
  const drift = 1 - Object.values(out).reduce((a, b) => a + b, 0);
  if (Math.abs(drift) > 0) {
    const largest = criteria.reduce((a, b) => (out[a] >= out[b] ? a : b));
    out[largest] = Number((out[largest] + drift).toFixed(6));
  }
  return out;
}

function fmt(value: number | null | undefined, digits = 3): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return value.toFixed(digits);
}

export default function Scenarios() {
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [criteria, setCriteria] = useState<string[]>(["delta_v", "duration", "diameter"]);
  const [rawWeights, setRawWeights] = useState<Record<string, number>>({
    delta_v: 40, duration: 30, diameter: 30, occ: 0,
  });
  const [normalization, setNormalization] = useState<"minmax" | "percentile">("minmax");
  const [filters, setFilters] = useState({ min_dv: "", max_dv: "", min_diameter: "", orbit_class: "" });
  const [message, setMessage] = useState<string | null>(null);
  const [runResult, setRunResult] = useState<ScenarioRunResponse | null>(null);
  const [explainId, setExplainId] = useState<number | null>(null);

  const statusQuery = useQuery({ queryKey: ["status"], queryFn: api.status });
  const listQuery = useQuery({ queryKey: ["scenarios"], queryFn: scenariosApi.list });

  const weights = useMemo(() => normalise(rawWeights, criteria), [rawWeights, criteria]);
  const criteriaMeta: Criterion[] = statusQuery.data?.criteria || [];

  const create = useMutation({
    mutationFn: () =>
      scenariosApi.create({
        name: name.trim(),
        description: description.trim(),
        criteria,
        weights,
        normalization,
        filters: {
          min_dv: filters.min_dv ? Number(filters.min_dv) : null,
          max_dv: filters.max_dv ? Number(filters.max_dv) : null,
          min_diameter: filters.min_diameter ? Number(filters.min_diameter) : null,
          orbit_class: filters.orbit_class || null,
        },
      }),
    onSuccess: (scenario) => {
      setMessage(`Saved “${scenario.name}”. Run it to produce a ranking.`);
      setName("");
      setDescription("");
      queryClient.invalidateQueries({ queryKey: ["scenarios"] });
    },
    onError: (error: Error) => setMessage(error.message),
  });

  const run = useMutation({
    mutationFn: (uid: string) => scenariosApi.run(uid),
    onSuccess: (result) => {
      setRunResult(result);
      setExplainId((result.analysis.candidates?.[0]?.id as number) ?? null);
      setMessage(`Scenario executed in ${result.analysis.duration_ms} ms.`);
      queryClient.invalidateQueries({ queryKey: ["scenarios"] });
    },
    onError: (error: Error) => setMessage(error.message),
  });

  const remove = useMutation({
    mutationFn: (uid: string) => scenariosApi.remove(uid),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["scenarios"] }),
    onError: (error: Error) => setMessage(error.message),
  });

  const toggleCriterion = (key: string) => {
    setCriteria((current) => {
      if (current.includes(key)) {
        if (current.length === 1) return current;
        return current.filter((item) => item !== key);
      }
      return [...current, key];
    });
  };

  const analysis = runResult?.analysis as
    | { candidates: Candidate[]; summary: { ranked: number; pareto_count: number; score_max: number }; population: Record<string, number> }
    | undefined;

  const explained = analysis && explainId !== null
    ? analysis.candidates.find((candidate) => candidate.id === explainId)
    : undefined;

  return (
    <>
      <PageHeader
        eyebrow="Workspace 04 · Decision scenarios"
        title="Scenario workspace"
        description={
          <>
            Build a named analytical scenario, save it, run it through the scoring engine and export a
            report of the exact result. A scenario records the dataset, the filters, the criteria, the
            weights and the normalisation, so it can be reproduced later.
          </>
        }
        actions={<span className="chip">Saved scenarios: {listQuery.data?.count ?? 0}</span>}
      />

      {message && <div className="mb-4"><Note tone="info">{message}</Note></div>}

      <div className="grid gap-4 xl:grid-cols-[1fr_1.25fr]">
        <Panel>
          <PanelHeader title="New scenario" subtitle="Weights are rescaled to sum to 1 when you save." icon={<FlaskConical size={15} />} />
          <div className="grid gap-3 p-4">
            <Field label="Name">
              <input className="input" value={name} maxLength={120}
                     onChange={(event) => setName(event.target.value)} placeholder="e.g. Low delta-v, large bodies" />
            </Field>
            <Field label="Purpose (optional)">
              <input className="input" value={description} maxLength={2000}
                     onChange={(event) => setDescription(event.target.value)} placeholder="Why this analysis is being made" />
            </Field>

            <div>
              <div className="label mb-1.5">Criteria</div>
              <div className="flex flex-wrap gap-2">
                {CRITERION_ORDER.map((key) => {
                  const meta = criteriaMeta.find((item) => item.key === key);
                  const active = criteria.includes(key);
                  return (
                    <button key={key} onClick={() => toggleCriterion(key)}
                            className="btn !py-1 !text-[11px]"
                            style={active ? { borderColor: "var(--accent)", color: "var(--accent)" } : undefined}
                            title={meta?.definition}>
                      {meta?.label || key}{meta?.exploratory ? " (exploratory)" : ""}
                    </button>
                  );
                })}
              </div>
            </div>

            <div>
              <div className="label mb-1.5">Relative weights</div>
              <div className="space-y-2">
                {criteria.map((key) => {
                  const meta = criteriaMeta.find((item) => item.key === key);
                  return (
                    <div key={key} className="flex items-center gap-3">
                      <span className="w-32 shrink-0 text-[11px]" style={{ color: "var(--muted)" }}>{meta?.short_label || key}</span>
                      <input type="range" min={0} max={100} step={1} value={rawWeights[key] ?? 0}
                             aria-label={`${meta?.label || key} weight`}
                             className="flex-1"
                             onChange={(event) => setRawWeights({ ...rawWeights, [key]: Number(event.target.value) })} />
                      <span className="metric w-14 text-right text-[11px]">{(weights[key] * 100).toFixed(0)}%</span>
                    </div>
                  );
                })}
              </div>
            </div>

            <Field label="Normalisation">
              <select className="input" value={normalization}
                      onChange={(event) => setNormalization(event.target.value as "minmax" | "percentile")}>
                <option value="minmax">Min–max (linear within the population)</option>
                <option value="percentile">Percentile (rank-based)</option>
              </select>
            </Field>

            <div className="grid gap-2 sm:grid-cols-2">
              <Field label="Minimum delta-v (km/s)">
                <input className="input" type="number" min={0} step={0.1} value={filters.min_dv}
                       onChange={(event) => setFilters({ ...filters, min_dv: event.target.value })} />
              </Field>
              <Field label="Maximum delta-v (km/s)">
                <input className="input" type="number" min={0} step={0.1} value={filters.max_dv}
                       onChange={(event) => setFilters({ ...filters, max_dv: event.target.value })} />
              </Field>
              <Field label="Minimum diameter (km)">
                <input className="input" type="number" min={0} step={0.1} value={filters.min_diameter}
                       onChange={(event) => setFilters({ ...filters, min_diameter: event.target.value })} />
              </Field>
              <Field label="Orbit class">
                <select className="input" value={filters.orbit_class}
                        onChange={(event) => setFilters({ ...filters, orbit_class: event.target.value })}>
                  <option value="">Any</option>
                  {["Apollo", "Amor", "Aten", "Atira"].map((name) => <option key={name} value={name}>{name}</option>)}
                </select>
              </Field>
            </div>

            <button className="btn btn-primary" disabled={!name.trim() || create.isPending}
                    onClick={() => create.mutate()}>
              <Save size={15} /> {create.isPending ? "Saving…" : "Save scenario"}
            </button>
            <p className="text-[10px] leading-relaxed" style={{ color: "var(--faint)" }}>
              A scenario is a screening configuration. It does not design a mission and does not
              establish that any candidate is mission-ready.
            </p>
          </div>
        </Panel>

        <Panel className="overflow-hidden">
          <PanelHeader title="Saved scenarios" subtitle="Run one to recalculate the ranking with the real engine." />
          {listQuery.isLoading ? (
            <Spinner label="Loading scenarios…" />
          ) : listQuery.isError ? (
            <div className="p-4"><ErrorBox error={listQuery.error} /></div>
          ) : (listQuery.data?.scenarios.length ?? 0) === 0 ? (
            <EmptyState title="No saved scenarios" description="Create one on the left to get started." compact />
          ) : (
            <ul className="divide-y" style={{ borderColor: "var(--border)" }}>
              {listQuery.data!.scenarios.map((scenario: Scenario) => (
                <li key={scenario.uid} className="px-4 py-3">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="text-[13px] font-medium">{scenario.name}</div>
                      {scenario.description && (
                        <div className="text-[10.5px]" style={{ color: "var(--muted)" }}>{scenario.description}</div>
                      )}
                      <div className="mt-1 flex flex-wrap gap-1.5">
                        {scenario.criteria.map((key) => (
                          <Badge key={key} tone="neutral">
                            {key} {Math.round((scenario.weights[key] || 0) * 100)}%
                          </Badge>
                        ))}
                        <Badge tone="info">{scenario.normalization}</Badge>
                        {scenario.last_run_at && <Badge tone="good">run saved</Badge>}
                      </div>
                    </div>
                    <div className="flex shrink-0 gap-1.5">
                      <button className="btn !py-1 !text-[11px]" disabled={run.isPending}
                              onClick={() => run.mutate(scenario.uid)}>
                        <Play size={13} /> {run.isPending ? "Running…" : "Run"}
                      </button>
                      <button className="btn !py-1 !text-[11px]" aria-label={`Delete ${scenario.name}`}
                              onClick={() => remove.mutate(scenario.uid)}>
                        <Trash2 size={13} />
                      </button>
                    </div>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Panel>
      </div>

      {run.isPending && (
        <Panel className="mt-4"><Spinner label="Ranking the population with this configuration…" /></Panel>
      )}

      {analysis && runResult && (
        <>
          <Panel className="mt-4 overflow-hidden">
            <PanelHeader
              title={`Result · ${runResult.scenario.name}`}
              subtitle={`${analysis.population.ranked.toLocaleString()} candidates ranked · ${analysis.summary.pareto_count} on the Pareto frontier · ${runResult.analysis.duration_ms} ms`}
              actions={
                <div className="flex gap-2">
                  <a className="btn !py-1 !text-[11px]" href={runResult.report.markdown}>
                    <Download size={13} /> Report (Markdown)
                  </a>
                  <a className="btn !py-1 !text-[11px]" href={runResult.report.json}>
                    <Download size={13} /> JSON
                  </a>
                </div>
              }
            />
            <div className="overflow-x-auto scroll-thin">
              <table className="data-table">
                <thead>
                  <tr><th>Rank</th><th>Object</th><th>Score</th><th>Δv (km/s)</th><th>Duration (d)</th><th>Diameter (km)</th><th>Pareto</th><th></th></tr>
                </thead>
                <tbody>
                  {analysis.candidates.slice(0, 15).map((candidate) => (
                    <tr key={candidate.id}>
                      <td className="metric">{candidate.rank}</td>
                      <td>
                        <div className="text-[12px]">{candidate.fullname || candidate.des}</div>
                        <div className="metric text-[9.5px]" style={{ color: "var(--faint)" }}>{candidate.des}</div>
                      </td>
                      <td className="metric">{fmt(candidate.score, 4)}</td>
                      <td className="metric">{fmt(candidate.min_dv_km_s, 3)}</td>
                      <td className="metric">{fmt(candidate.min_dv_duration_days, 0)}</td>
                      <td className="metric">{fmt(candidate.diameter_km, 3)}</td>
                      <td>{candidate.pareto ? <Badge tone="good">frontier</Badge> : "—"}</td>
                      <td>
                        <button className="btn !py-0.5 !text-[10px]"
                                onClick={() => setExplainId(candidate.id)}>
                          Explain
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>

          {explained && (
            <Panel className="mt-4">
              <PanelHeader
                title={`Why ${explained.fullname || explained.des} ranks ${explained.rank}`}
                subtitle="Raw value, normalised value, weight and weighted contribution for every active criterion."
              />
              <div className="overflow-x-auto scroll-thin">
                <table className="data-table">
                  <thead>
                    <tr><th>Criterion</th><th>Direction</th><th>Raw</th><th>Normalised</th><th>Weight</th><th>Contribution</th><th>Share of score</th></tr>
                  </thead>
                  <tbody>
                    {(explained.breakdown || []).map((entry) => {
                      const share = explained.score ? Math.abs(entry.contribution) / Math.abs(explained.score) : 0;
                      return (
                        <tr key={entry.criterion}>
                          <td>{entry.label}</td>
                          <td><Badge tone={entry.direction === "cost" ? "warn" : "good"}>{entry.direction}</Badge></td>
                          <td className="metric">{fmt(entry.raw, 4)} {entry.unit}</td>
                          <td className="metric">{fmt(entry.normalized, 4)}</td>
                          <td className="metric">{fmt(entry.weight, 4)}</td>
                          <td className="metric">{fmt(entry.contribution, 4)}</td>
                          <td>
                            <div className="flex items-center gap-2">
                              <div className="h-1.5 w-16 overflow-hidden rounded-full" style={{ background: "var(--surface-3)" }}>
                                <div className="h-full rounded-full" style={{ width: `${Math.min(100, share * 100)}%`, background: entry.color }} />
                              </div>
                              <span className="metric text-[10px]">{(share * 100).toFixed(1)}%</span>
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
              <div className="border-t px-4 py-3 text-[10.5px] leading-relaxed" style={{ borderColor: "var(--border)", color: "var(--muted)" }}>
                Score = Σ (normalised value × weight). For cost criteria a smaller raw value produces
                a larger normalised value. The contribution column is the exact term in that sum.
              </div>
            </Panel>
          )}
        </>
      )}
    </>
  );
}
