import { Link } from "react-router-dom";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { BookOpen, Download, FileText, Package } from "lucide-react";
import { useAnalysisConfig, useApp } from "../context/AppContext";
import { api } from "../lib/api";
import { fmt, pct, relativeTime, utcDate } from "../lib/format";
import { Badge, EmptyState, ErrorBox, Note, Panel, PanelHeader, PageHeader, Spinner, Stat } from "../components/ui";

const REFERENCES = [
  {
    title: "NHATS API v1.3 documentation",
    detail: "NASA/JPL Center for NEO Studies. Summary and object-detail schema, query parameters and constraints.",
    url: "https://ssd-api.jpl.nasa.gov/doc/nhats.html",
  },
  {
    title: "JPL Small-Body Database (SBDB) API",
    detail: "NASA/JPL. Physical parameters, orbit condition code and orbital elements used for enrichment.",
    url: "https://ssd-api.jpl.nasa.gov/doc/sbdb.html",
  },
  {
    title: "Accessible NEAs (NHATS)",
    detail: "NASA/JPL CNEOS. Definition of the human-accessible NEA mission opportunities underlying the dataset.",
    url: "https://cneos.jpl.nasa.gov/nhats/",
  },
  {
    title: "Dirichlet distribution",
    detail: "Standard construction via independent Gamma variates; used for preference-vector sampling.",
    url: "https://en.wikipedia.org/wiki/Dirichlet_distribution",
  },
];

export default function Research() {
  const { status, config, notify } = useApp();
  const analysisConfig = useAnalysisConfig();

  const rankQuery = useQuery({
    queryKey: ["rank", analysisConfig, "research"],
    queryFn: () => api.rank({ ...analysisConfig, limit: 100, include_baseline: true, persist: false }),
    enabled: Boolean(status?.has_data),
  });
  const statisticsQuery = useQuery({
    queryKey: ["statistics", analysisConfig, "research"],
    queryFn: () => api.statistics(analysisConfig),
    enabled: Boolean(status?.has_data),
  });
  const runsQuery = useQuery({ queryKey: ["runs", "research"], queryFn: () => api.runs(), enabled: Boolean(status?.has_data) });
  const exportsQuery = useQuery({ queryKey: ["exports"], queryFn: api.exports, enabled: Boolean(status?.has_data) });
  const experimentsQuery = useQuery({ queryKey: ["experiments"], queryFn: api.experiments });

  const mcRun = (runsQuery.data?.runs || []).find((run) => run.kind === "monte_carlo");
  const paretoRun = (runsQuery.data?.runs || []).find((run) => run.kind === "pareto");
  const mcQuery = useQuery({ queryKey: ["run", mcRun?.uid, "research"], queryFn: () => api.run(mcRun!.uid), enabled: Boolean(mcRun?.uid) });

  const exportMutation = useMutation({
    mutationFn: (body: Record<string, unknown>) => api.createExport(body),
    onSuccess: (artifact) => {
      window.location.assign(artifact.download_url);
      exportsQuery.refetch();
      notify(`Generated ${artifact.filename}`);
    },
    onError: (error: Error) => notify(error.message),
  });

  if (!status?.has_data) {
    return <Panel><EmptyState title="No dataset" description="Acquire data before generating research outputs." action={<Link className="btn btn-primary" to="/pipeline">Pipeline</Link>} /></Panel>;
  }

  const rank = rankQuery.data;
  const stats = statisticsQuery.data?.result;
  const mc = mcQuery.data?.result;
  const experiment = experimentsQuery.data?.experiments?.[0];

  const exportButtons: { label: string; body: Record<string, unknown>; icon?: React.ReactNode }[] = [
    { label: "Rankings CSV", body: { kind: "rankings", format: "csv", ...analysisConfig } },
    { label: "Rankings JSON", body: { kind: "rankings", format: "json", ...analysisConfig } },
    { label: "Dataset CSV", body: { kind: "dataset", format: "csv" } },
    { label: "Dataset JSON", body: { kind: "dataset", format: "json" } },
    { label: "Audit report", body: { kind: "audit", format: "json" } },
    { label: "Research report (Markdown)", body: { kind: "research", format: "md" } },
    { label: "Reproducibility bundle", body: { kind: "reproducibility", format: "zip" } },
  ];

  return (
    <>
      <PageHeader
        eyebrow="Workspace 09 · Research paper & export studio"
        title="Research outputs, generated from the snapshot"
        description="Draft report sections below are populated from persisted analyses and the live ranking. Sections requiring an analysis that has not been run are explicitly marked pending — no conclusions are invented."
        actions={
          <button className="btn btn-primary" onClick={() => exportMutation.mutate({ kind: "research", format: "md" })} disabled={exportMutation.isPending}>
            <FileText size={15} /> Generate report
          </button>
        }
      />

      <div className="mb-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Stat label="Snapshot" value={rank?.dataset.snapshot_uid.slice(0, 8)} note={utcDate(rank?.dataset.created_at)} accent="var(--accent)" />
        <Stat label="Ranked candidates" value={fmt(rank?.population.ranked, 0)} note={`${rank?.population.excluded_missing_active_criteria ?? 0} excluded`} accent="var(--accent-2)" />
        <Stat label="Analyses persisted" value={runsQuery.data?.runs.length ?? "—"} note="ranking, Pareto, Monte Carlo, sensitivity" accent="var(--warning)" />
        <Stat label="Exports generated" value={exportsQuery.data?.exports.length ?? 0} note="CSV · JSON · Markdown · ZIP" accent="var(--success)" />
      </div>

      {rankQuery.isError && <div className="mb-4"><ErrorBox error={rankQuery.error} /></div>}

      <div className="grid min-w-0 gap-4 xl:grid-cols-[1.5fr_1fr]">
        <div className="min-w-0 space-y-4">
          <Panel>
            <PanelHeader title="Draft report sections" subtitle="Written from the verified analysis state; pending sections are not simulated" icon={<BookOpen size={15} />} />
            <div className="space-y-4 p-5 text-[12px] leading-relaxed" style={{ color: "var(--muted)" }}>
              <section>
                <h3 className="font-display text-sm font-semibold" style={{ color: "var(--text)" }}>1. Dataset description</h3>
                <p className="mt-1">
                  A reproducible snapshot was acquired on {utcDate(rank?.dataset.created_at)} under NHATS query{" "}
                  <span className="metric">{JSON.stringify(rank?.dataset.nhats_params)}</span>. The retrieval
                  returned <strong>{fmt(rank?.dataset.nhats_count, 0)}</strong> accessible-object records and{" "}
                  <strong>{fmt(rank?.dataset.sbdb_count, 0)}</strong> SBDB NEO records. Normalised designation
                  matching resolved <strong>{fmt(rank?.dataset.matched_count, 0)}</strong> candidates
                  ({pct((rank?.dataset.matched_count || 0) / Math.max(1, rank?.dataset.nhats_count || 1), 2)}), of
                  which <strong>{fmt(rank?.dataset.eligible_count, 0)}</strong> carry all three primary criteria.
                  Snapshot checksum <span className="metric">{rank?.dataset.checksum?.slice(0, 20)}…</span>.
                </p>
              </section>

              <section>
                <h3 className="font-display text-sm font-semibold" style={{ color: "var(--text)" }}>2. Descriptive statistics</h3>
                {stats ? (
                  <div className="mt-2 overflow-x-auto scroll-thin">
                    <table className="data-table">
                      <thead><tr><th>Criterion</th><th>n</th><th>Min</th><th>Median</th><th>Mean</th><th>Max</th><th>σ</th></tr></thead>
                      <tbody>
                        {stats.descriptive.map((row: any) => (
                          <tr key={row.criterion}>
                            <td className="text-[11px]">{row.label} <span style={{ color: "var(--faint)" }}>({row.unit})</span></td>
                            <td className="metric">{row.n}</td>
                            <td className="metric">{fmt(row.min, 4)}</td>
                            <td className="metric">{fmt(row.median, 4)}</td>
                            <td className="metric">{fmt(row.mean, 4)}</td>
                            <td className="metric">{fmt(row.max, 4)}</td>
                            <td className="metric">{fmt(row.std, 4)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : <p className="mt-1 italic">Pending — statistics have not been computed.</p>}
              </section>

              <section>
                <h3 className="font-display text-sm font-semibold" style={{ color: "var(--text)" }}>3. Baseline ranking</h3>
                <p className="mt-1">
                  Under the active profile <strong>{config.presetName}</strong> with weights{" "}
                  <span className="metric">{Object.entries(config.weights).map(([k, v]) => `${k}=${pct(v, 1)}`).join(", ")}</span> and{" "}
                  {config.normalization} normalisation, the leading candidates are:
                </p>
                <ol className="mt-2 space-y-1">
                  {(rank?.candidates || []).slice(0, 5).map((candidate) => (
                    <li key={candidate.id} className="flex items-center justify-between rounded-lg px-2 py-1" style={{ background: "var(--surface-2)" }}>
                      <span><span className="metric mr-2">{candidate.rank}.</span>{candidate.fullname || candidate.des}</span>
                      <span className="metric">{fmt(candidate.score, 4)}</span>
                    </li>
                  ))}
                </ol>
                <p className="mt-2">
                  {rank?.summary.pareto_count} of {rank?.population.ranked} candidates are Pareto-efficient on the
                  active criteria. This is a trade-off statement, not a recommendation.
                </p>
              </section>

              <section>
                <h3 className="font-display text-sm font-semibold" style={{ color: "var(--text)" }}>4. Monte Carlo robustness</h3>
                {mc ? (
                  <>
                    <p className="mt-1">
                      {fmt(mc.simulations, 0)} simulations with seed <span className="metric">{mc.seed}</span>, α{" "}
                      <span className="metric">{JSON.stringify(mc.alpha)}</span>. Observed leader share{" "}
                      <strong>{pct(mc.stability.leader_top1_freq, 2)}</strong>; {mc.stability.distinct_winners} distinct
                      Top-1 winners; mean rank σ {fmt(mc.stability.mean_rank_std, 2)}.
                    </p>
                    <div className="mt-2 overflow-x-auto scroll-thin">
                      <table className="data-table">
                        <thead><tr><th>Candidate</th><th>Top-1</th><th>Top-3</th><th>Mean rank</th><th>Median</th><th>σ</th></tr></thead>
                        <tbody>
                          {[...mc.candidates].sort((a: any, b: any) => b.top1_freq - a.top1_freq).slice(0, 8).map((candidate: any) => (
                            <tr key={candidate.id}>
                              <td className="text-[11px]">{candidate.des}</td>
                              <td className="metric">{pct(candidate.top1_freq, 2)}</td>
                              <td className="metric">{pct(candidate.top3_freq, 2)}</td>
                              <td className="metric">{fmt(candidate.mean_rank, 2)}</td>
                              <td className="metric">{fmt(candidate.median_rank, 0)}</td>
                              <td className="metric">{fmt(candidate.rank_std, 2)}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                    <p className="mt-1 text-[11px]" style={{ color: "var(--faint)" }}>
                      Conditional on the sampled Dirichlet distribution and normalisation; not a mission-success probability.
                    </p>
                  </>
                ) : (
                  <p className="mt-1 italic">
                    Pending — no Monte Carlo run is stored for this snapshot.{" "}
                    <Link className="underline" to="/robustness">Run the robustness lab</Link>.
                  </p>
                )}
              </section>

              <section>
                <h3 className="font-display text-sm font-semibold" style={{ color: "var(--text)" }}>5. Pareto analysis</h3>
                {paretoRun ? (
                  <p className="mt-1">
                    A Pareto analysis was recorded {relativeTime(paretoRun.created_at)} (run{" "}
                    <span className="metric">{paretoRun.uid.slice(0, 8)}…</span>) with{" "}
                    <span className="metric">{String((paretoRun.summary as any)?.pareto_count ?? "—")}</span>{" "}
                    non-dominated candidates. See the trade-off workspace for the current interactive frontier.
                  </p>
                ) : (
                  <p className="mt-1 italic">Pending — run the trade-off lab to persist a Pareto analysis.</p>
                )}
              </section>

              <section>
                <h3 className="font-display text-sm font-semibold" style={{ color: "var(--text)" }}>6. Normalisation sensitivity</h3>
                {stats ? (
                  <p className="mt-1">
                    Min–max and percentile rankings have Spearman ρ ={" "}
                    <strong>{fmt(stats.normalization_comparison.spearman, 4)}</strong> (Kendall τ ={" "}
                    {fmt(stats.normalization_comparison.kendall, 4)}), with a maximum rank shift of{" "}
                    {stats.normalization_comparison.max_rank_shift} positions and top-10 overlap{" "}
                    {pct(stats.normalization_comparison.top_k_overlap, 0)}.
                  </p>
                ) : <p className="mt-1 italic">Pending — statistics have not been computed.</p>}
              </section>

              <section>
                <h3 className="font-display text-sm font-semibold" style={{ color: "var(--text)" }}>7. Limitations</h3>
                <ul className="mt-1 list-disc space-y-1 pl-5">
                  <li>Accessibility is conditioned on the recorded NHATS query, not a global trajectory optimum.</li>
                  <li>Delta-v and duration are paired from one opportunity; opportunities are never mixed.</li>
                  <li>Diameter is a proxy for scientific potential; many small objects lack published diameters.</li>
                  <li>OCC describes orbit-fit quality, not navigation risk, and is exploratory only.</li>
                  <li>Weighted-sum scoring assumes additive preference independence.</li>
                  <li>Monte Carlo frequencies describe preference sensitivity, not physical probability.</li>
                </ul>
              </section>

              <section>
                <h3 className="font-display text-sm font-semibold" style={{ color: "var(--text)" }}>8. Reproducibility metadata</h3>
                <div className="mt-1 space-y-1 text-[11px]">
                  <div>Snapshot <span className="metric">{rank?.dataset.snapshot_uid}</span></div>
                  <div>Retrieved <span className="metric">{utcDate(rank?.dataset.created_at)}</span></div>
                  <div>Software <span className="metric">{status.software_version}</span> · model <span className="metric">{status.model_version}</span></div>
                  <div>Normalisation <span className="metric">{config.normalization}</span> · weights <span className="metric">{JSON.stringify(rank?.weights)}</span></div>
                  <div>Input digest <span className="metric">{String(rank?.model.input_digest || "").slice(0, 32)}…</span></div>
                </div>
              </section>

              <section>
                <h3 className="font-display text-sm font-semibold" style={{ color: "var(--text)" }}>9. Accessibility constraints experiment (Experiment 1)</h3>
                {experiment ? (
                  <>
                    <p className="mt-1">
                      A recorded two-acquisition experiment, independent of the active snapshot: the same
                      NASA/JPL pipeline and the same decision model run under a focused envelope
                      (Δv ≤ {experiment.focused_params?.dv} km/s, ≤ {experiment.focused_params?.dur} d) and a
                      broader one (Δv ≤ {experiment.broader_params?.dv} km/s, ≤ {experiment.broader_params?.dur} d).
                      Recorded {utcDate(experiment.recorded_at)}.
                    </p>
                    <div className="mt-2 overflow-x-auto scroll-thin">
                      <table className="data-table">
                        <thead><tr><th>Measure</th><th>Focused</th><th>Broader</th></tr></thead>
                        <tbody>
                          <tr><td>Ranked population</td><td className="metric">{fmt(experiment.focused_ranked, 0)}</td><td className="metric">{fmt(experiment.broader_ranked, 0)}</td></tr>
                          <tr><td>Pareto-efficient</td><td className="metric">{experiment.focused_pareto}</td><td className="metric">{experiment.broader_pareto}</td></tr>
                          <tr><td>Median minimum Δv (km/s)</td><td className="metric">{fmt(experiment.focused_median_dv, 2)}</td><td className="metric">{fmt(experiment.broader_median_dv, 2)}</td></tr>
                          <tr><td>Median opportunity duration (d)</td><td className="metric">{fmt(experiment.focused_median_duration, 0)}</td><td className="metric">{fmt(experiment.broader_median_duration, 0)}</td></tr>
                        </tbody>
                      </table>
                    </div>
                    <p className="mt-2">
                      Frontier overlap: <strong>{experiment.pareto_shared}</strong> shared,{" "}
                      {experiment.pareto_focused_only} focused-only, {experiment.pareto_broader_only} broader-only.
                      Top-10 overlap {experiment.top10_overlap}/10 (top-5 {experiment.top5_overlap}/5), rank correlation ρ ={" "}
                      {fmt(experiment.rank_correlation, 2)} across the shared population.
                    </p>
                    <ul className="mt-2 list-disc space-y-1 pl-5">
                      {(experiment.observations || []).map((observation: string) => (
                        <li key={observation}>{observation}</li>
                      ))}
                    </ul>
                    <div className="mt-3 grid gap-4 sm:grid-cols-2">
                      <figure className="min-w-0">
                        <figcaption className="mb-1 text-[11px] font-medium" style={{ color: "var(--text)" }}>Mission Δv distribution (% of ranked population)</figcaption>
                        <ResponsiveContainer width="100%" height={220}>
                          <BarChart data={experiment.charts?.dv || []} margin={{ top: 4, right: 8, left: -18, bottom: 0 }}>
                            <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} />
                            <XAxis dataKey="bin" tick={{ fontSize: 9 }} interval={3} />
                            <YAxis tick={{ fontSize: 9 }} />
                            <Tooltip contentStyle={{ background: "var(--surface-2)", border: "1px solid var(--border)", fontSize: 11 }} />
                            <Legend wrapperStyle={{ fontSize: 10 }} />
                            <Bar dataKey="focused" name="Focused" fill="var(--accent)" />
                            <Bar dataKey="broader" name="Broader" fill="var(--accent-2)" />
                          </BarChart>
                        </ResponsiveContainer>
                      </figure>
                      <figure className="min-w-0">
                        <figcaption className="mb-1 text-[11px] font-medium" style={{ color: "var(--text)" }}>Opportunity duration distribution (% of ranked population)</figcaption>
                        <ResponsiveContainer width="100%" height={220}>
                          <BarChart data={experiment.charts?.duration || []} margin={{ top: 4, right: 8, left: -18, bottom: 0 }}>
                            <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} />
                            <XAxis dataKey="bin" tick={{ fontSize: 9 }} interval={3} />
                            <YAxis tick={{ fontSize: 9 }} />
                            <Tooltip contentStyle={{ background: "var(--surface-2)", border: "1px solid var(--border)", fontSize: 11 }} />
                            <Legend wrapperStyle={{ fontSize: 10 }} />
                            <Bar dataKey="focused" name="Focused" fill="var(--accent)" />
                            <Bar dataKey="broader" name="Broader" fill="var(--accent-2)" />
                          </BarChart>
                        </ResponsiveContainer>
                      </figure>
                      <figure className="min-w-0">
                        <figcaption className="mb-1 text-[11px] font-medium" style={{ color: "var(--text)" }}>Pareto-frontier membership</figcaption>
                        <ResponsiveContainer width="100%" height={220}>
                          <BarChart data={experiment.charts?.pareto || []} margin={{ top: 4, right: 8, left: -18, bottom: 0 }}>
                            <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} />
                            <XAxis dataKey="name" tick={{ fontSize: 9 }} />
                            <YAxis tick={{ fontSize: 9 }} />
                            <Tooltip contentStyle={{ background: "var(--surface-2)", border: "1px solid var(--border)", fontSize: 11 }} />
                            <Bar dataKey="count" name="Candidates" fill="var(--accent-3)" />
                          </BarChart>
                        </ResponsiveContainer>
                      </figure>
                    </div>
                    <p className="mt-2 text-[11px]" style={{ color: "var(--faint)" }}>
                      Full percentile tables, named frontier entrants/leavers and reproducibility IDs are
                      included in the generated Markdown report.
                    </p>
                  </>
                ) : (
                  <p className="mt-1 italic">Pending — no recorded experiment results are available.</p>
                )}
              </section>
            </div>
          </Panel>

          <Panel>
            <PanelHeader title="Generated exports" subtitle="Actual files on the server, downloadable" icon={<Package size={15} />} />
            <div className="max-h-[320px] overflow-auto scroll-thin">
              <table className="data-table">
                <thead><tr><th>File</th><th>Kind</th><th>Size</th><th>Created</th><th></th></tr></thead>
                <tbody>
                  {(exportsQuery.data?.exports || []).map((artifact) => (
                    <tr key={artifact.uid}>
                      <td className="metric text-[10.5px]">{artifact.filename}</td>
                      <td><Badge tone="info">{artifact.kind}</Badge></td>
                      <td className="metric">{(artifact.size_bytes / 1024).toFixed(1)} KB</td>
                      <td className="text-[10px]">{relativeTime(artifact.created_at)}</td>
                      <td><a className="btn !px-2 !py-1 !text-[10px]" href={artifact.download_url}><Download size={12} /> download</a></td>
                    </tr>
                  ))}
                  {!(exportsQuery.data?.exports || []).length && (
                    <tr><td colSpan={5} className="py-8 text-center text-[11px]" style={{ color: "var(--muted)" }}>No exports generated yet.</td></tr>
                  )}
                </tbody>
              </table>
            </div>
          </Panel>
        </div>

        <div className="min-w-0 space-y-4">
          <Panel>
            <PanelHeader title="Export studio" subtitle="Every export is generated from the snapshot and current configuration" />
            <div className="grid gap-2 p-4">
              {exportButtons.map((button) => (
                <button
                  key={button.label}
                  className="btn justify-between !py-2 !text-[11.5px]"
                  onClick={() => exportMutation.mutate(button.body)}
                  disabled={exportMutation.isPending}
                >
                  <span>{button.label}</span>
                  <Download size={13} />
                </button>
              ))}
              {mc && (
                <button
                  className="btn justify-between !py-2 !text-[11.5px]"
                  onClick={() => exportMutation.mutate({ kind: "monte_carlo", format: "csv", analysis_uid: mcRun?.uid })}
                  disabled={exportMutation.isPending}
                >
                  <span>Monte Carlo results CSV</span>
                  <Download size={13} />
                </button>
              )}
              <Note tone="info">
                PDF rendering is not enabled in this deployment; Markdown and CSV/JSON outputs are generated
                natively. Chart exports (SVG) are available in the trade-off workspace.
              </Note>
            </div>
          </Panel>

          <Panel>
            <PanelHeader title="Bibliography" subtitle="Primary documentation and methods referenced" />
            <div className="space-y-3 p-4">
              {REFERENCES.map((reference) => (
                <a key={reference.url} href={reference.url} target="_blank" rel="noreferrer" className="block border-b pb-2 last:border-0" style={{ borderColor: "var(--border)" }}>
                  <div className="text-[11.5px] font-medium hover:underline">{reference.title}</div>
                  <div className="mt-0.5 text-[10.5px] leading-relaxed" style={{ color: "var(--muted)" }}>{reference.detail}</div>
                </a>
              ))}
            </div>
          </Panel>

          <Panel>
            <PanelHeader title="Analysis runs" subtitle="Persisted configurations available for citation" />
            <div className="max-h-[280px] overflow-auto scroll-thin p-4 pt-2">
              {(runsQuery.data?.runs || []).map((run) => (
                <div key={run.uid} className="mb-2 flex items-start justify-between gap-2 border-b pb-2 last:border-0" style={{ borderColor: "var(--border)" }}>
                  <div>
                    <Badge tone={run.kind === "monte_carlo" ? "violet" : "info"}>{run.kind}</Badge>
                    <div className="metric mt-1 text-[9.5px]" style={{ color: "var(--faint)" }}>
                      {run.uid.slice(0, 8)}… · {relativeTime(run.created_at)} · seed {run.seed ?? "—"}
                    </div>
                  </div>
                  <button
                    className="btn !px-2 !py-1 !text-[10px]"
                    onClick={() => exportMutation.mutate({ kind: "reproducibility", format: "zip", analysis_uid: run.uid })}
                  >
                    bundle
                  </button>
                </div>
              ))}
              {runsQuery.isLoading && <Spinner label="Loading runs…" />}
            </div>
          </Panel>
        </div>
      </div>
    </>
  );
}
