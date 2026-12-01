import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery } from "@tanstack/react-query";
import { ArrowRight, CheckCircle2, Database, Download, FileJson, GitCompareArrows, RefreshCw, ShieldCheck, XCircle } from "lucide-react";
import { useAnalysisConfig, useApp } from "../context/AppContext";
import { api } from "../lib/api";
import { fmt, pct, utcDate } from "../lib/format";
import { Badge, EmptyState, ErrorBox, Note, Panel, PanelHeader, PageHeader, Spinner, Stat } from "../components/ui";

export default function DataAudit() {
  const { status, notify } = useApp();
  const analysisConfig = useAnalysisConfig();
  const [checking, setChecking] = useState(false);
  const [connectivity, setConnectivity] = useState<Record<string, any> | null>(null);
  const [baseUid, setBaseUid] = useState("");
  const [targetUid, setTargetUid] = useState("");

  const auditQuery = useQuery({ queryKey: ["audit"], queryFn: () => api.audit(), enabled: Boolean(status?.has_data) });
  const datasetsQuery = useQuery({ queryKey: ["datasets"], queryFn: api.datasets, enabled: Boolean(status?.has_data) });

  const comparisons = datasetsQuery.data?.datasets || [];
  useEffect(() => {
    if (!baseUid && !targetUid && comparisons.length >= 2) {
      setTargetUid(comparisons[0].snapshot_uid);
      setBaseUid(comparisons[1].snapshot_uid);
    }
  }, [comparisons, baseUid, targetUid]);

  const compareSnapshots = useMutation({
    mutationFn: () =>
      api.compareSnapshots({
        base_snapshot_uid: baseUid,
        target_snapshot_uid: targetUid,
        criteria: analysisConfig.criteria,
        weights: analysisConfig.weights,
        normalization: analysisConfig.normalization,
        top_k: 10,
      }),
    onError: (error: Error) => notify(error.message),
  });
  const delta = compareSnapshots.data?.summary;
  const label = (uid: string) => {
    const dataset = comparisons.find((item) => item.snapshot_uid === uid);
    if (!dataset) return uid.slice(0, 8);
    const params = dataset.nhats_params as Record<string, unknown>;
    return `${dataset.nhats_count.toLocaleString()} objects · dv≤${params.dv} · dur≤${params.dur} · ${utcDate(dataset.created_at)}`;
  };

  const exportData = useMutation({
    mutationFn: (vars: { kind: string; format: string }) => api.createExport({ ...vars }),
    onSuccess: (artifact) => {
      window.location.assign(artifact.download_url);
      notify(`Downloading ${artifact.filename}`);
    },
    onError: (error: Error) => notify(error.message),
  });

  const runConnectivity = async () => {
    setChecking(true);
    try {
      setConnectivity(await api.connectivity());
    } catch (error) {
      notify(error instanceof Error ? error.message : "Connectivity check failed");
    } finally {
      setChecking(false);
    }
  };

  if (!status?.has_data) {
    return <Panel><EmptyState title="No dataset" description="Acquire data before auditing provenance." action={<Link className="btn btn-primary" to="/pipeline">Pipeline</Link>} /></Panel>;
  }

  const audit = auditQuery.data;
  const counts = audit?.counts;
  const report = audit?.validation_report || {};

  return (
    <>
      <PageHeader
        eyebrow="Workspace 06 · Data & research audit"
        title="Data provenance and scientific integrity"
        description="Raw API responses, retrieval timestamps, query parameters, matching results, exclusions, validation failures and transformation history for the active snapshot. Nothing on this page is recomputed client-side."
        actions={
          <>
            <button className="btn" onClick={runConnectivity} disabled={checking}>
              <RefreshCw size={15} className={checking ? "animate-spin" : ""} /> Check API connectivity
            </button>
            <button className="btn btn-primary" onClick={() => exportData.mutate({ kind: "audit", format: "json" })}>
              <Download size={15} /> Audit JSON
            </button>
          </>
        }
      />

      {auditQuery.isError && <div className="mb-4"><ErrorBox error={auditQuery.error} /></div>}
      {auditQuery.isLoading && <Panel><Spinner label="Reading audit trail…" /></Panel>}

      {connectivity && (
        <div className="mb-4 grid gap-3 sm:grid-cols-2">
          {Object.entries(connectivity.sources || {}).map(([source, info]: [string, any]) => (
            <div key={source} className="panel-flat flex items-center gap-3 px-4 py-3">
              {info.ok ? <CheckCircle2 size={18} style={{ color: "var(--success)" }} /> : <XCircle size={18} style={{ color: "var(--error)" }} />}
              <div className="min-w-0">
                <div className="text-xs font-semibold uppercase tracking-wide">{source} API</div>
                <div className="metric truncate text-[10px]" style={{ color: "var(--muted)" }}>
                  {info.ok ? `v${info.version} · ${info.latency_ms} ms · ${info.records ?? "?"} records` : info.error}
                </div>
                <div className="metric truncate text-[9px]" style={{ color: "var(--faint)" }}>{info.endpoint}</div>
              </div>
            </div>
          ))}
        </div>
      )}

      {audit && (
        <>
          <div className="mb-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-6 [&>*]:min-w-0">
            <Stat label="NHATS records" value={fmt(counts.nhats_records, 0)} accent="var(--accent)" />
            <Stat label="SBDB records" value={fmt(counts.sbdb_records, 0)} accent="var(--accent-2)" />
            <Stat label="Matched" value={pct(counts.match_rate, 2)} note={`${counts.matched} records`} accent="var(--success)" />
            <Stat label="Eligible" value={fmt(counts.eligible, 0)} note="all core criteria present" accent="var(--accent-3)" />
            <Stat label="Excluded" value={fmt(counts.excluded, 0)} note="missing core criterion" accent="var(--warning)" />
            <Stat label="Duplicates" value={fmt(counts.duplicates, 0)} note="removed before analysis" accent="var(--error)" />
          </div>

          <Panel className="mb-4">
            <PanelHeader
              title="Snapshot delta — rankings & Pareto frontier"
              subtitle="Compare two acquisitions under the current criteria, weights and normalisation. The comparison is computed and persisted server-side."
              icon={<GitCompareArrows size={15} />}
              actions={
                <button
                  className="btn btn-primary !py-1.5 !text-[11px]"
                  onClick={() => compareSnapshots.mutate()}
                  disabled={compareSnapshots.isPending || !baseUid || !targetUid || baseUid === targetUid}
                >
                  {compareSnapshots.isPending ? <RefreshCw size={14} className="animate-spin" /> : <GitCompareArrows size={14} />} {compareSnapshots.isPending ? "Comparing…" : "Compare snapshots"}
                </button>
              }
            />
            <div className="grid gap-3 border-b p-4 md:grid-cols-2" style={{ borderColor: "var(--border)" }}>
              <div>
                <label className="label mb-1 block">Baseline snapshot</label>
                <select className="input" value={baseUid} onChange={(event) => setBaseUid(event.target.value)}>
                  {comparisons.map((dataset) => (
                    <option key={dataset.snapshot_uid} value={dataset.snapshot_uid}>{label(dataset.snapshot_uid)}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="label mb-1 block">Broader snapshot</label>
                <select className="input" value={targetUid} onChange={(event) => setTargetUid(event.target.value)}>
                  {comparisons.map((dataset) => (
                    <option key={dataset.snapshot_uid} value={dataset.snapshot_uid}>{label(dataset.snapshot_uid)}</option>
                  ))}
                </select>
              </div>
            </div>

            {compareSnapshots.isError && <div className="p-4"><ErrorBox error={compareSnapshots.error as Error} /></div>}
            {!delta && !compareSnapshots.isPending && (
              <EmptyState
                icon={<GitCompareArrows size={20} />}
                title="No comparison yet"
                description="Choose a baseline and a broader snapshot, then run the comparison. Rank correlations are reported on the shared population, and again on shared objects whose criterion values did not change."
              />
            )}

            {delta && (
              <div className="space-y-4 p-4">
                <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                  <Stat label="Population" value={`${fmt(delta.base.ranked, 0)} → ${fmt(delta.target.ranked, 0)}`} note={`${fmt(delta.common_population.added_candidates, 0)} added · ${delta.common_population.removed_candidates} removed`} accent="var(--accent)" />
                  <Stat label="Pareto frontier" value={`${delta.pareto.own_population.count_before} → ${delta.pareto.own_population.count_after}`} note={`${delta.pareto.own_population.new_entrants} new · ${delta.pareto.own_population.lost} lost · ${delta.pareto.own_population.retained} retained`} accent="var(--accent-3)" />
                  <Stat label="Rank correlation ρ" value={delta.rankings.common_population.spearman.toFixed(3)} note={`Kendall τ-b ${delta.rankings.common_population.kendall.toFixed(3)} on ${fmt(delta.common_population.count, 0)} shared`} accent="var(--accent-2)" />
                  <Stat label={`Top-${delta.rankings.own_population.top_k} overlap`} value={pct(delta.rankings.own_population.top_k_overlap, 0)} note={`${delta.rankings.own_population.entrants.length} entrants · ${delta.rankings.own_population.leavers.length} leavers`} accent="var(--warning)" />
                </div>

                <Note tone="warn">
                  <strong>{fmt(delta.criterion_changes.values_changed_count, 0)} of {fmt(delta.criterion_changes.shared_candidates, 0)} shared objects</strong> carry different criterion values in the broader snapshot. {delta.criterion_changes.explanation}
                  {' '}On the {fmt(delta.criterion_changes.value_stable_count, 0)} value-stable objects the rank correlation is {delta.rankings.common_population.value_stable.spearman === null ? "n/a" : delta.rankings.common_population.value_stable.spearman.toFixed(3)}.
                </Note>

                <div className="grid gap-4 xl:grid-cols-[1.1fr_1fr] [&>*]:min-w-0">
                  <div>
                    <div className="label mb-2">Largest rank moves on the shared population</div>
                    <div className="max-h-[300px] overflow-auto scroll-thin">
                      <table className="data-table">
                        <thead><tr><th>Object</th><th>Rank</th><th>Δ</th><th>Δv km/s</th><th>Duration d</th><th>Pareto</th></tr></thead>
                        <tbody>
                          {delta.movers.slice(0, 10).map((mover) => (
                            <tr key={mover.des}>
                              <td className="metric text-[11px]">{mover.des}</td>
                              <td className="metric whitespace-nowrap text-[10px]">{mover.rank_before} <ArrowRight size={10} className="inline" /> {mover.rank_after}</td>
                              <td className="metric" style={{ color: mover.rank_change > 0 ? "var(--success)" : "var(--error)" }}>{mover.rank_change > 0 ? "+" : ""}{mover.rank_change}</td>
                              <td className="metric text-[10px]">{fmt(mover.delta_v_before, 2)} → {fmt(mover.delta_v_after, 2)}</td>
                              <td className="metric text-[10px]">{fmt(mover.duration_before, 0)} → {fmt(mover.duration_after, 0)}</td>
                              <td className="text-[10px]" style={{ color: "var(--muted)" }}>{mover.frontier_before ? "yes" : "—"} → {mover.frontier_after ? "yes" : "—"}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                  <div className="space-y-3 text-[11px]">
                    <div>
                      <div className="label mb-1">Frontier membership change</div>
                      <div className="flex flex-wrap gap-1.5">
                        {(delta.pareto.own_population.new_entrant_examples || []).slice(0, 12).map((des) => <Badge key={`in-${des}`} tone="good">+ {des}</Badge>)}
                        {(delta.pareto.own_population.lost_examples || []).slice(0, 12).map((des) => <Badge key={`out-${des}`} tone="bad">− {des}</Badge>)}
                      </div>
                    </div>
                    <div className="leading-relaxed" style={{ color: "var(--muted)" }}>
                      Shared-population frontier: {delta.pareto.common_population.count_before} → {delta.pareto.common_population.count_after}, Jaccard {delta.pareto.common_population.jaccard.toFixed(3)}.
                      {' '}{delta.rankings.common_population.moved_more_than_10} shared objects moved more than 10 places; {delta.rankings.common_population.moved_more_than_100} moved more than 100.
                    </div>
                    <div className="leading-relaxed" style={{ color: "var(--faint)" }}>{delta.methodology_note}</div>
                  </div>
                </div>
              </div>
            )}
          </Panel>

          <div className="grid gap-4 xl:grid-cols-[1.15fr_1fr] [&>*]:min-w-0">
            <Panel>
              <PanelHeader title="Source records & raw payloads" icon={<Database size={15} />} subtitle="Original bytes are preserved verbatim with request metadata" />
              <div className="space-y-3 p-4 text-[11px]">
                <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1 border-b pb-2" style={{ borderColor: "var(--border)" }}>
                  <span style={{ color: "var(--muted)" }}>NHATS endpoint</span>
                  <span className="metric break-all text-right text-[10px]">{audit.dataset.nhats_endpoint}</span>
                </div>
                <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1 border-b pb-2" style={{ borderColor: "var(--border)" }}>
                  <span style={{ color: "var(--muted)" }}>Query parameters</span>
                  <span className="metric break-all text-right text-[10px]">{JSON.stringify(audit.dataset.nhats_params)}</span>
                </div>
                <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1 border-b pb-2" style={{ borderColor: "var(--border)" }}>
                  <span style={{ color: "var(--muted)" }}>NHATS version</span>
                  <span className="metric">{audit.dataset.nhats_version}</span>
                </div>
                <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1 border-b pb-2" style={{ borderColor: "var(--border)" }}>
                  <span style={{ color: "var(--muted)" }}>SBDB endpoint / version</span>
                  <span className="metric break-all text-right text-[10px]">{audit.dataset.sbdb_endpoint} · v{audit.dataset.sbdb_version}</span>
                </div>
                <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1 border-b pb-2" style={{ borderColor: "var(--border)" }}>
                  <span style={{ color: "var(--muted)" }}>Retrieved</span>
                  <span className="metric">{utcDate(audit.dataset.created_at)}</span>
                </div>
                <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1 border-b pb-2" style={{ borderColor: "var(--border)" }}>
                  <span style={{ color: "var(--muted)" }}>Snapshot checksum</span>
                  <span className="metric break-all text-right text-[10px]">{audit.dataset.checksum}</span>
                </div>
                <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1 border-b pb-2" style={{ borderColor: "var(--border)" }}>
                  <span style={{ color: "var(--muted)" }}>Analysis input digest</span>
                  <span className="metric break-all text-right text-[10px]">{audit.input_digest}</span>
                </div>
                <div className="flex flex-wrap gap-2 pt-1">
                  <a className="btn !py-1.5 !text-[11px]" href={api.rawUrl("nhats")}><FileJson size={13} /> Raw NHATS JSON</a>
                  <a className="btn !py-1.5 !text-[11px]" href={api.rawUrl("sbdb")}><FileJson size={13} /> Raw SBDB JSON</a>
                  <a className="btn !py-1.5 !text-[11px]" href={api.rawUrl("requests")}><FileJson size={13} /> Request manifest</a>
                </div>
              </div>
            </Panel>

            <Panel>
              <PanelHeader title="Missing data by audited field" subtitle="Counts over the full matched population; missing is never coerced to zero" />
              <div className="space-y-3 p-4">
                {Object.entries(audit.missing_by_criterion as Record<string, number>).map(([field, missing]) => {
                  const total = counts.nhats_records || 1;
                  const share = missing / total;
                  return (
                    <div key={field}>
                      <div className="mb-1 flex items-center justify-between text-[11px]">
                        <span style={{ color: "var(--muted)" }}>{field}</span>
                        <span className="metric">{missing} ({pct(share, 1)})</span>
                      </div>
                      <div className="h-2 overflow-hidden rounded-full" style={{ background: "var(--surface-3)" }}>
                        <div className="h-full rounded-full" style={{ width: `${share * 100}%`, background: "var(--warning)" }} />
                      </div>
                    </div>
                  );
                })}
                <div className="border-t pt-2 text-[10.5px] leading-relaxed" style={{ borderColor: "var(--border)", color: "var(--muted)" }}>
                  Albedo is missing for most small NHATS objects; diameter therefore falls back to a flagged
                  derived estimate rather than an assumed albedo.
                </div>
              </div>
            </Panel>
          </div>

          <div className="mt-4 grid gap-4 xl:grid-cols-2 [&>*]:min-w-0">
            <Panel>
              <PanelHeader title="Diameter provenance" subtitle="Published values are always preferred over derived estimates" />
              <div className="p-4">
                <table className="data-table">
                  <thead><tr><th>Source class</th><th>Count</th><th>Share</th></tr></thead>
                  <tbody>
                    {Object.entries(audit.diameter_sources as Record<string, number>).map(([source, count]) => (
                      <tr key={source}>
                        <td className="text-[11px]">{source}</td>
                        <td className="metric">{count}</td>
                        <td className="metric">{pct(count / Math.max(1, counts.nhats_records), 1)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                <div className="mt-3">
                  <Note tone="warn">{audit.derived_diameters.note}</Note>
                </div>
              </div>
            </Panel>

            <Panel>
              <PanelHeader title="Quality flags" subtitle="Every flag is attached to individual candidate records" />
              <div className="flex max-h-[300px] flex-wrap gap-1.5 overflow-auto scroll-thin p-4">
                {Object.entries(audit.quality_flags as Record<string, number>).map(([flag, count]) => (
                  <Badge key={flag} tone={flag.startsWith("invalid") ? "bad" : flag.includes("derived") || flag.includes("wide") ? "warn" : "neutral"}>
                    {flag} · {count}
                  </Badge>
                ))}
              </div>
            </Panel>
          </div>

          <div className="mt-4 grid gap-4 xl:grid-cols-[1fr_1fr] [&>*]:min-w-0">
            <Panel>
              <PanelHeader title="Transformation history" subtitle="Recorded pipeline stages for this snapshot" icon={<ShieldCheck size={15} />} />
              <div className="max-h-[420px] overflow-auto scroll-thin p-4">
                <ol className="relative border-l pl-4" style={{ borderColor: "var(--border)" }}>
                  {(audit.transformation_log || []).map((entry: any, index: number) => (
                    <li key={index} className="mb-3 last:mb-0">
                      <span className="absolute -left-[5px] mt-1 h-2 w-2 rounded-full" style={{ background: entry.stage === "failed" ? "var(--error)" : "var(--accent)" }} />
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="metric text-[10px]" style={{ color: "var(--faint)" }}>{utcDate(entry.ts)}</span>
                        <Badge tone={entry.stage === "failed" ? "bad" : "info"}>{entry.stage}</Badge>
                      </div>
                      <div className="mt-0.5 text-[11px]" style={{ color: "var(--muted)" }}>{entry.message}</div>
                    </li>
                  ))}
                </ol>
              </div>
            </Panel>

            <Panel>
              <PanelHeader title="Orbit-quality cross-check" subtitle="NHATS OCC vs SBDB condition code" />
              <div className="p-4 text-[11px]">
                <div className="mb-3 flex gap-3">
                  <Stat label="Compared" value={audit.occ_cross_check.compared} />
                  <Stat label="Disagreements" value={audit.occ_cross_check.disagreements} accent={audit.occ_cross_check.disagreements ? "var(--warning)" : "var(--success)"} />
                </div>
                <div className="max-h-[160px] overflow-auto scroll-thin">
                  <table className="data-table">
                    <thead><tr><th>Designation</th><th>NHATS OCC</th><th>SBDB code</th></tr></thead>
                    <tbody>
                      {audit.occ_cross_check.examples.map((row: any) => (
                        <tr key={row.des}><td>{row.des}</td><td className="metric">{row.nhats_occ}</td><td className="metric">{row.sbdb_condition_code}</td></tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <p className="mt-2 leading-relaxed" style={{ color: "var(--muted)" }}>{audit.occ_cross_check.note}</p>
              </div>
            </Panel>
          </div>

          <div className="mt-4 grid gap-4 xl:grid-cols-[1fr_1fr] [&>*]:min-w-0">
            <Panel className="overflow-hidden">
              <PanelHeader title="Excluded records" subtitle="Retained in the audit trail, excluded from ranking" />
              <div className="max-h-[320px] overflow-auto scroll-thin">
                <table className="data-table min-w-[520px]">
                  <thead className="sticky top-0" style={{ background: "var(--surface)" }}>
                    <tr><th>Designation</th><th>Reason</th><th>Missing fields</th></tr>
                  </thead>
                  <tbody>
                    {(audit.exclusion_log || []).map((row: any) => (
                      <tr key={row.des}>
                        <td className="metric text-[11px]">{row.des}</td>
                        <td className="text-[11px]">{row.reason}</td>
                        <td className="text-[10px]" style={{ color: "var(--faint)" }}>{(row.missing_fields || []).join(", ")}</td>
                      </tr>
                    ))}
                    {!(audit.exclusion_log || []).length && (
                      <tr><td colSpan={3} className="py-6 text-center text-[11px]" style={{ color: "var(--muted)" }}>No exclusions</td></tr>
                    )}
                  </tbody>
                </table>
              </div>
            </Panel>

            <Panel>
              <PanelHeader title="Dataset versions" subtitle="Every acquisition is immutable and listed here" />
              <div className="max-h-[320px] overflow-auto scroll-thin">
                <table className="data-table min-w-[440px]">
                  <thead><tr><th>Snapshot</th><th>Retrieved</th><th>Records</th><th>Status</th></tr></thead>
                  <tbody>
                    {(datasetsQuery.data?.datasets || []).map((dataset) => (
                      <tr key={dataset.snapshot_uid}>
                        <td className="metric text-[10px]">{dataset.snapshot_uid.slice(0, 8)}…{dataset.is_latest ? " (latest)" : ""}</td>
                        <td className="text-[10px]">{utcDate(dataset.created_at)}</td>
                        <td className="metric">{dataset.nhats_count}</td>
                        <td><Badge tone={dataset.status === "complete" ? "good" : "warn"}>{dataset.status}</Badge></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="flex flex-wrap gap-2 border-t p-3" style={{ borderColor: "var(--border)" }}>
                <button className="btn !py-1.5 !text-[11px]" onClick={() => exportData.mutate({ kind: "dataset", format: "csv" })}>Dataset CSV</button>
                <button className="btn !py-1.5 !text-[11px]" onClick={() => exportData.mutate({ kind: "dataset", format: "json" })}>Dataset JSON</button>
                <button className="btn !py-1.5 !text-[11px]" onClick={() => exportData.mutate({ kind: "reproducibility", format: "zip" })}>Reproducibility ZIP</button>
              </div>
            </Panel>
          </div>

          <div className="mt-4">
            <Note tone="info">
              Validation report generated {utcDate(report.generated_at)}. Matching uses normalised designations
              (numbered objects compared by integer value, provisional designations by exact string) with a
              conservative duplicate rule.
            </Note>
          </div>
        </>
      )}
    </>
  );
}
