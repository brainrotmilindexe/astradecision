import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Activity, Download, Play, RotateCcw } from "lucide-react";
import { useAnalysisConfig, useApp } from "../context/AppContext";
import { api, type MonteCarloResponse } from "../lib/api";
import { fmt, fmtCompact, pct, relativeTime, shortName } from "../lib/format";
import { RankHeatmap, RobustnessBars, WeightSweepChart } from "../components/charts";
import { Badge, EmptyState, ErrorBox, Field, Note, Panel, PanelHeader, PageHeader, ProgressBar, Segmented, Spinner, Stat } from "../components/ui";

export default function Robustness() {
  const { status, config, notify } = useApp();
  const analysisConfig = useAnalysisConfig();
  const [simulations, setSimulations] = useState(10000);
  const [seed, setSeed] = useState(20261129);
  const [topK, setTopK] = useState(10);
  const [alpha, setAlpha] = useState<Record<string, number>>({});
  const [result, setResult] = useState<MonteCarloResponse | null>(null);
  const [frequency, setFrequency] = useState<"top1_freq" | "top3_freq" | "top5_freq">("top1_freq");

  const active = analysisConfig.criteria;
  const alphaValues = useMemo(
    () => Object.fromEntries(active.map((criterion) => [criterion, alpha[criterion] ?? 1])),
    [active, alpha],
  );

  const runsQuery = useQuery({ queryKey: ["runs", "mc"], queryFn: () => api.runs("monte_carlo"), enabled: Boolean(status?.has_data) });
  const latest = runsQuery.data?.runs?.[0];
  const latestQuery = useQuery({
    queryKey: ["run", latest?.uid, "mc-hydrate"],
    queryFn: () => api.run(latest!.uid),
    enabled: Boolean(latest?.uid) && !result,
  });

  useEffect(() => {
    if (!result && latestQuery.data) {
      const stored = latestQuery.data as Record<string, any>;
      setResult({
        kind: "monte_carlo",
        analysis_uid: stored.uid,
        created_at: stored.created_at,
        dataset: { snapshot_uid: String(stored.config?.snapshot_uid || "") } as any,
        criteria: [],
        active_criteria: stored.config?.criteria || [],
        config: stored.config || {},
        population: { total_in_snapshot: 0, ranked: stored.result?.candidate_count || 0, excluded_missing_active_criteria: 0 },
        caveat: "Loaded from the persisted run; conditional on its recorded configuration.",
        result: stored.result,
      });
    }
  }, [latestQuery.data, result]);

  const run = useMutation({
    mutationFn: () => api.monteCarlo({
      ...analysisConfig,
      simulations,
      seed,
      top_k: topK,
      alpha: alphaValues,
    }),
    onSuccess: (data) => {
      setResult(data);
      notify(`${data.result.simulations.toLocaleString()} simulations completed in ${data.result.duration_ms} ms`);
    },
    onError: (error: Error) => notify(error.message),
  });

  const sensitivityQuery = useQuery({
    queryKey: ["sensitivity", analysisConfig],
    queryFn: () => api.sensitivity({ ...analysisConfig, top_k: 10, steps: 9 }),
    enabled: Boolean(status?.has_data) && Boolean(result),
  });

  const exportCsv = useMutation({
    mutationFn: () => api.createExport({
      kind: "monte_carlo",
      format: "csv",
      analysis_uid: result?.analysis_uid,
      ...analysisConfig,
    }),
    onSuccess: (artifact) => {
      window.location.assign(artifact.download_url);
      notify("Monte Carlo results exported");
    },
    onError: (error: Error) => notify(error.message),
  });

  if (!status?.has_data) {
    return <Panel><EmptyState title="No dataset" description="Acquire data first." action={<Link className="btn btn-primary" to="/pipeline">Pipeline</Link>} /></Panel>;
  }

  const mc = result?.result;
  const stability = mc?.stability;
  const sorted = mc ? [...mc.candidates].sort((a, b) => b.top1_freq - a.top1_freq || a.mean_rank - b.mean_rank) : [];

  return (
    <>
      <PageHeader
        eyebrow="Workspace 05 · Robustness & Monte Carlo"
        title="Preference sensitivity laboratory"
        description="Weights are sampled from a Dirichlet distribution via normalised Gamma variates. Each sample is constrained to the simplex, then every candidate is re-scored and re-ranked. Frequencies are observed simulation outcomes — not physical mission probabilities."
        actions={
          <>
            <button className="btn" onClick={() => exportCsv.mutate()} disabled={!result?.analysis_uid || exportCsv.isPending}>
              <Download size={15} /> Export CSV
            </button>
            <button className="btn btn-primary" onClick={() => run.mutate()} disabled={run.isPending}>
              <Play size={15} /> {run.isPending ? "Simulating…" : "Run simulation"}
            </button>
          </>
        }
      />

      {run.isError && <div className="mb-4"><ErrorBox error={run.error} /></div>}

      <div className="grid gap-4 xl:grid-cols-[340px_1fr]">
        <div className="space-y-4">
          <Panel>
            <PanelHeader title="Simulation configuration" subtitle="Validated by the backend before execution" icon={<Activity size={15} />} />
            <div className="grid gap-3 p-4">
              <Field label="Simulations" hint="100 – 50,000 · default 10,000">
                <input className="input !text-xs" type="number" min={100} max={50000} step={100} value={simulations} onChange={(event) => setSimulations(Number(event.target.value))} />
              </Field>
              <Field label="Random seed" hint="Same seed + same dataset ⇒ identical statistics">
                <div className="flex gap-2">
                  <input className="input !text-xs" type="number" value={seed} onChange={(event) => setSeed(Number(event.target.value))} />
                  <button className="btn !px-2" title="Randomise seed" onClick={() => setSeed(Math.floor(Math.random() * 1_000_000_000))}>
                    <RotateCcw size={14} />
                  </button>
                </div>
              </Field>
              <Field label="Top-k threshold">
                <input className="input !text-xs" type="number" min={1} max={100} value={topK} onChange={(event) => setTopK(Number(event.target.value))} />
              </Field>
              <div>
                <div className="label mb-1.5">Dirichlet α parameters</div>
                <div className="space-y-2">
                  {active.map((criterion) => (
                    <div key={criterion} className="flex items-center gap-2">
                      <span className="w-24 text-[11px]" style={{ color: "var(--muted)" }}>{criterion}</span>
                      <input
                        className="input !py-1 !text-xs"
                        type="number"
                        min={0.05}
                        step={0.1}
                        value={alphaValues[criterion]}
                        onChange={(event) => setAlpha((current) => ({ ...current, [criterion]: Number(event.target.value) }))}
                      />
                    </div>
                  ))}
                </div>
                <div className="mt-1.5 text-[10px] leading-relaxed" style={{ color: "var(--faint)" }}>
                  α = 1 gives a uniform distribution over the weight simplex. Symmetric α &gt; 1 concentrates
                  samples near equal weights; α &lt; 1 pushes them toward corners.
                </div>
              </div>
              <div>
                <div className="label mb-1.5">Normalisation</div>
                <Badge tone="info">{analysisConfig.normalization}</Badge>
                <div className="mt-1 text-[10px]" style={{ color: "var(--faint)" }}>Change it in the mission profile lab.</div>
              </div>
              <button className="btn btn-primary w-full" onClick={() => run.mutate()} disabled={run.isPending}>
                {run.isPending ? "Running…" : "Run Monte Carlo"}
              </button>
            </div>
          </Panel>

          {mc && (
            <Panel>
              <PanelHeader title="Run provenance" subtitle="Everything needed to reproduce this run" />
              <div className="space-y-2 p-4 text-[11px]">
                <Line label="Analysis ID" value={<span className="metric">{result?.analysis_uid?.slice(0, 8)}…</span>} />
                <Line label="Simulations" value={<span className="metric">{mc.simulations.toLocaleString()}</span>} />
                <Line label="Seed" value={<span className="metric">{mc.seed}</span>} />
                <Line label="α vector" value={<span className="metric">{Object.entries(mc.alpha).map(([k, v]) => `${k}=${v}`).join(", ")}</span>} />
                <Line label="Normalisation" value={<span className="metric">{String(result?.config?.normalization || "—")}</span>} />
                <Line label="Duration" value={<span className="metric">{fmt(mc.duration_ms, 0)} ms</span>} />
                <Line label="Generated" value={<span className="metric">{relativeTime(result?.created_at)}</span>} />
                <div className="pt-1">
                  <div className="label mb-1">Sampled weight distribution</div>
                  <div className="space-y-1">
                    {Object.entries(mc.weights_summary).map(([criterion, summary]) => (
                      <div key={criterion} className="flex items-center justify-between text-[10.5px]">
                        <span style={{ color: "var(--muted)" }}>{criterion}</span>
                        <span className="metric">{fmt(summary.mean, 3)} ± {fmt(summary.std, 3)}</span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </Panel>
          )}
        </div>

        <div className="space-y-4">
          {!mc && (
            <Panel>
              <EmptyState
                icon={<Activity size={20} />}
                title="No simulation loaded"
                description="Run the Monte Carlo analysis to generate actual rank frequencies, rank distributions and stability statistics. Results are persisted with seed and parameters."
                action={<button className="btn btn-primary" onClick={() => run.mutate()} disabled={run.isPending}><Play size={15} /> Run 10,000 simulations</button>}
              />
            </Panel>
          )}

          {mc && stability && (
            <>
              <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                <Stat label="Top-1 leader share" value={pct(stability.leader_top1_freq, 1)} note="Highest observed win frequency" accent="var(--success)" />
                <Stat label="Distinct winners" value={stability.distinct_winners} note={`of ${mc.candidate_count} candidates`} accent="var(--accent-2)" />
                <Stat label="Mean rank σ" value={fmt(stability.mean_rank_std, 2)} note="Average rank dispersion" accent="var(--warning)" />
                <Stat
                  label="Top-1 entropy"
                  value={fmt(stability.top1_entropy_normalised, 3)}
                  note="Normalised 0–1; higher = less concentrated"
                  accent="var(--accent-3)"
                />
              </div>

              <div className="grid gap-4 lg:grid-cols-2">
                <Panel className="overflow-hidden">
                  <PanelHeader
                    title="Ranking frequency"
                    subtitle={`Observed across ${mc.simulations.toLocaleString()} actual simulations`}
                    actions={
                      <Segmented
                        size="sm"
                        value={frequency}
                        onChange={(value) => setFrequency(value as typeof frequency)}
                        options={[
                          { value: "top1_freq", label: "Top-1" },
                          { value: "top3_freq", label: "Top-3" },
                          { value: "top5_freq", label: "Top-5" },
                        ]}
                      />
                    }
                  />
                  <div style={{ height: 360 }}>
                    <RobustnessBars
                      data={sorted.map((candidate) => ({ ...candidate, name: shortName(candidate) }))}
                      valueKey={frequency}
                      color={frequency === "top1_freq" ? "var(--accent-2)" : "var(--accent)"}
                      limit={15}
                    />
                  </div>
                </Panel>

                <Panel className="overflow-hidden">
                  <PanelHeader title="Robustness leaderboard" subtitle="Rank moments are derived from full per-simulation rank histograms" />
                  <div className="max-h-[360px] overflow-auto scroll-thin">
                    <table className="data-table">
                      <thead className="sticky top-0" style={{ background: "var(--surface)" }}>
                        <tr><th>Candidate</th><th>Top-1</th><th>Top-3</th><th>Mean rank</th><th>Median</th><th>σ</th><th>Best–worst</th></tr>
                      </thead>
                      <tbody>
                        {sorted.slice(0, 25).map((candidate) => (
                          <tr key={candidate.id}>
                            <td>
                              <Link to={`/asteroids/${candidate.id}`} className="text-[11.5px] font-medium hover:underline">{shortName(candidate)}</Link>
                              {shortName(candidate) !== candidate.des && (
                                <div className="metric text-[9px]" style={{ color: "var(--faint)" }}>{candidate.des}</div>
                              )}
                            </td>
                            <td className="metric">{pct(candidate.top1_freq, 1)}</td>
                            <td className="metric">{pct(candidate.top3_freq, 1)}</td>
                            <td className="metric">{fmt(candidate.mean_rank, 2)}</td>
                            <td className="metric">{fmt(candidate.median_rank, 0)}</td>
                            <td className="metric">{fmt(candidate.rank_std, 2)}</td>
                            <td className="metric text-[10px]">{candidate.best_rank}–{candidate.worst_rank}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </Panel>
              </div>

              <Panel>
                <PanelHeader
                  title="Rank-distribution heatmap"
                  subtitle="Cell intensity = share of simulations in which the candidate occupied that rank (top 20 by mean rank)"
                />
                <div className="px-4 pb-4">
                  <RankHeatmap rows={mc.rank_distribution} simulations={mc.simulations} />
                  <div className="mt-2 flex items-center gap-2 text-[10px]" style={{ color: "var(--faint)" }}>
                    <span>0%</span>
                    <div className="h-2 flex-1 rounded" style={{ background: "linear-gradient(90deg, color-mix(in srgb, var(--accent) 12%, transparent), color-mix(in srgb, var(--accent) 97%, transparent))" }} />
                    <span>100%</span>
                  </div>
                </div>
              </Panel>

              <div className="grid gap-4 lg:grid-cols-2">
                <Panel>
                  <PanelHeader title="Scenario winners" subtitle="Which candidate led in the sampled scenarios" />
                  <div className="max-h-[240px] overflow-auto scroll-thin p-4 pt-2">
                    {mc.scenario_winners.map((winner) => (
                      <div key={winner.id} className="mb-2">
                        <div className="flex items-center justify-between text-[11px]">
                          <span>{winner.des_full || winner.des}</span>
                          <span className="metric">{pct(winner.frequency, 2)} · {fmtCompact(winner.count)}</span>
                        </div>
                        <ProgressBar value={winner.frequency * 100} tone="var(--accent-2)" />
                      </div>
                    ))}
                  </div>
                </Panel>

                <Panel>
                  <PanelHeader title="One-at-a-time weight sensitivity" subtitle="Spearman ρ against the configured weights as each criterion is swept" />
                  <div style={{ height: 250 }} className="px-2 py-2">
                    {sensitivityQuery.data ? (
                      <WeightSweepChart
                        sweeps={sensitivityQuery.data.result.weight_sensitivity.sweeps}
                        criteria={sensitivityQuery.data.result.weight_sensitivity.criteria}
                        colors={{ delta_v: "var(--accent)", duration: "var(--accent-2)", diameter: "var(--warning)", occ: "var(--accent-3)" }}
                      />
                    ) : (
                      <Spinner label="Computing sensitivity sweeps…" />
                    )}
                  </div>
                </Panel>
              </div>

              <Note tone="warn">{result?.caveat}</Note>
            </>
          )}
        </div>
      </div>
    </>
  );
}

function Line({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-3 border-b pb-1.5" style={{ borderColor: "var(--border)" }}>
      <span style={{ color: "var(--muted)" }}>{label}</span>
      <span className="text-right">{value}</span>
    </div>
  );
}
