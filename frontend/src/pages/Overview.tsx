import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  CheckCircle2,
  Database,
  Gauge,
  Orbit,
  RadioTower,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { useAnalysisConfig, useApp } from "../context/AppContext";
import { api } from "../lib/api";
import { fmt, fmtCompact, pct, relativeTime, scoreColor, shortName, utcDate } from "../lib/format";
import { LandscapeScatter, ScoreHistogram } from "../components/charts";
import { Badge, EmptyState, ErrorBox, Note, Panel, PanelHeader, PageHeader, Spinner, Stat } from "../components/ui";
import { CRITERION_COLORS } from "../lib/format";

export default function Overview() {
  const { status, statusLoading, config, setPreset, notify } = useApp();
  const analysisConfig = useAnalysisConfig();

  const rankQuery = useQuery({
    queryKey: ["rank", analysisConfig, "overview"],
    queryFn: () => api.rank({ ...analysisConfig, limit: 600, include_baseline: true }),
    enabled: Boolean(status?.has_data),
  });
  const findingsQuery = useQuery({
    queryKey: ["findings", analysisConfig, "overview"],
    queryFn: () => api.findings({ ...analysisConfig, simulations: 1000, top_n: 5 }),
    enabled: Boolean(status?.has_data),
    staleTime: 10 * 60_000,
  });
  const runsQuery = useQuery({ queryKey: ["runs", "recent"], queryFn: () => api.runs(), enabled: Boolean(status?.has_data) });
  const mcRuns = (runsQuery.data?.runs || []).filter((run) => run.kind === "monte_carlo");
  const latestMc = mcRuns[0];

  if (statusLoading) return <Spinner label="Reading dataset status…" />;

  if (!status?.has_data) {
    return (
      <>
        <PageHeader
          eyebrow="Workspace 01 · Mission intelligence"
          title="No verified dataset yet"
          description="KHAGOLANVESH never manufactures asteroid data. The platform is ready, but a NASA/JPL data acquisition run must complete before analytical workspaces can populate."
        />
        <Panel>
          <EmptyState
            icon={<Database size={20} />}
            title="Acquire the official dataset"
            description="Connect to the NASA/JPL NHATS and SBDB APIs, store the raw responses verbatim, then match, validate and snapshot the population. This is a real network operation and produces a reproducible dataset identifier."
            action={
              <Link to="/pipeline" className="btn btn-primary">
                Open pipeline control <ArrowRight size={15} />
              </Link>
            }
          />
        </Panel>
      </>
    );
  }

  const rank = rankQuery.data;
  const top = rank?.candidates.slice(0, 10) || [];
  const snapshot = status.snapshot!;

  return (
    <>
      <PageHeader
        eyebrow="Workspace 01 · Mission intelligence"
        title="Mission intelligence overview"
        description={
          <>
            A reproducible multi-criteria reading of the current NASA/JPL NHATS population. The active
            profile is <strong>{config.presetName}</strong> with {analysisConfig.normalization === "minmax" ? "min–max" : "percentile"}{" "}
            normalisation. Every ranking below is recalculated by the backend from the recorded snapshot.
          </>
        }
        actions={
          <>
            <Link to="/mission-lab" className="btn">
              <Gauge size={15} /> Profile lab
            </Link>
            <Link to="/pipeline" className="btn btn-primary">
              <RadioTower size={15} /> Pipeline
            </Link>
          </>
        }
      />

      {rankQuery.isError && <div className="mb-4"><ErrorBox error={rankQuery.error} /></div>}

      <div className="mb-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
        <Stat label="NHATS candidates" value={fmtCompact(snapshot.nhats_count)} note={`Session query · ${Object.entries(snapshot.nhats_params).map(([k, v]) => `${k}=${v}`).join(" · ")}`} accent="var(--accent)" />
        <Stat label="Ranked population" value={fmtCompact(rank?.population.ranked ?? snapshot.eligible_count)} note={`${rank?.population.excluded_missing_active_criteria ?? 0} excluded for missing active criteria`} accent="var(--accent-2)" />
        <Stat label="SBDB matched" value={pct((snapshot.matched_count || 0) / Math.max(1, snapshot.nhats_count))} note={`${fmtCompact(snapshot.sbdb_count)} NEO records indexed`} accent="var(--success)" />
                    <Stat label="Pareto-efficient" value={rankQuery.isLoading ? "…" : fmtCompact(rank?.summary.pareto_count ?? 0)} note="Non-dominated on the active criteria" accent="var(--accent-3)" />
        <Stat
          label="Monte Carlo runs"
          value={fmtCompact(mcRuns.length)}
          note={latestMc ? `${fmtCompact(Number(latestMc.summary.simulations || 0))} simulations · ${relativeTime(latestMc.created_at)}` : "No robustness run recorded yet"}
          accent="var(--warning)"
        />
      </div>

      <Panel className="mb-4 overflow-hidden">
        <PanelHeader
          title="Short findings"
          subtitle={
            findingsQuery.data
              ? `Top ${findingsQuery.data.findings.length} under ${config.presetName}. Top-1 probability is the observed winner share across ${fmt(findingsQuery.data.simulation.simulations, 0)} seeded weight draws.`
              : `Top candidates under ${config.presetName}, with seeded Monte Carlo evidence.`
          }
          icon={<Sparkles size={16} />}
          actions={
            <Link to="/robustness" className="btn !py-1.5 !text-[11px]">
              Full robustness lab <ArrowRight size={13} />
            </Link>
          }
        />
        {findingsQuery.isLoading && <Spinner label="Running the scoring engine and seeded Monte Carlo…" />}
        {findingsQuery.isError && <div className="p-4"><ErrorBox error={findingsQuery.error} /></div>}
        {findingsQuery.data && (
          <>
            <div className="divide-y" style={{ borderColor: "var(--border)" }}>
              {findingsQuery.data.findings.map((finding) => (
                <div key={finding.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3">
                  <span className="metric w-6 text-center text-xs" style={{ color: "var(--faint)" }}>{finding.rank}</span>
                  <div className="min-w-[150px] flex-1">
                    <Link to={`/asteroids/${finding.id}`} className="text-[12.5px] font-medium hover:underline">
                      {shortName(finding)}
                    </Link>
                    <div className="metric text-[10px]" style={{ color: "var(--faint)" }}>
                      score {fmt(finding.score, 4)}{shortName(finding) !== finding.des ? ` · ${finding.des}` : ""}
                    </div>
                  </div>
                  <div className="w-[150px]">
                    <div className="flex items-center justify-between text-[10px]" style={{ color: "var(--muted)" }}>
                      <span>Top-1 probability</span>
                      <span className="metric font-semibold" style={{ color: "var(--accent)" }}>
                        {pct(finding.top1_freq, 1)}
                      </span>
                    </div>
                    <div className="mt-1 h-1.5 overflow-hidden rounded-full" style={{ background: "var(--surface-3)" }}>
                      <div
                        className="h-full rounded-full"
                        style={{ width: `${Math.max(0, Math.min(1, finding.top1_freq ?? 0)) * 100}%`, background: "var(--accent)" }}
                      />
                    </div>
                  </div>
                  <Badge tone={finding.pareto ? "good" : "neutral"}>
                    {finding.pareto ? "Pareto-efficient" : "Dominated"}
                  </Badge>
                </div>
              ))}
            </div>
            <div className="border-t px-4 py-2 text-[10px] leading-snug" style={{ borderColor: "var(--border)", color: "var(--faint)" }}>
              {fmt(findingsQuery.data.simulation.simulations, 0)} draws · seed {findingsQuery.data.simulation.seed} ·
              Pareto status from the same ranking engine. A 0.0% value means the candidate never finished first in
              these draws; it can still lead the active profile. Probability describes preference sensitivity, not
              mission success. Open the <Link to="/robustness" className="underline">robustness lab</Link> for the full distribution.
            </div>
          </>
        )}
      </Panel>

      <div className="grid gap-4 xl:grid-cols-[1.55fr_1fr]">
        <Panel className="overflow-hidden">
          <PanelHeader
            title="Candidate landscape"
            subtitle="Mission delta-v against duration for the 600 highest-ranked candidates (of all ranked). Bubble area encodes diameter; turquoise markers are Pareto-efficient among those shown."
            icon={<Orbit size={16} />}
            actions={
              <Link to="/trade-offs" className="btn !py-1.5 !text-[11px]">
                Full trade-off lab <ArrowRight size={13} />
              </Link>
            }
          />
          {rankQuery.isLoading ? (
            <Spinner />
          ) : rank && rank.candidates.length ? (
            <LandscapeScatter candidates={rank.candidates} yKey="min_dv_duration_days" height={392} />
          ) : (
            <EmptyState title="No candidates satisfy the active criteria" />
          )}
        </Panel>

        <Panel>
          <PanelHeader
            title="Decision profile"
            subtitle="Presets are weight configurations applied to the verified population. Selecting one recalculates every score server-side."
            icon={<Sparkles size={16} />}
          />
          <div className="space-y-2 p-4">
            {status.presets.map((preset) => {
              const active = config.presetKey === preset.key;
              return (
                <button
                  key={preset.key}
                  onClick={() => {
                    setPreset(preset);
                    notify(`Applied ${preset.name}`);
                  }}
                  className="w-full rounded-xl border px-3 py-2.5 text-left transition"
                  style={{
                    borderColor: active ? "var(--border-strong)" : "var(--border)",
                    background: active ? "var(--surface-3)" : "transparent",
                  }}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold">{preset.name}</span>
                    {active && <Badge tone="info">active</Badge>}
                  </div>
                  <div className="mt-0.5 text-[10.5px] leading-snug" style={{ color: "var(--muted)" }}>
                    {preset.description}
                  </div>
                  <div className="mt-1.5 flex gap-2">
                    {preset.criteria.map((criterion) => (
                      <span key={criterion} className="metric text-[9.5px]" style={{ color: CRITERION_COLORS[criterion] || "var(--faint)" }}>
                        {criterion} {pct(preset.weights[criterion], 0)}
                      </span>
                    ))}
                  </div>
                </button>
              );
            })}
            <div className="border-t pt-3" style={{ borderColor: "var(--border)" }}>
              <div className="flex items-center justify-between text-[11px]" style={{ color: "var(--muted)" }}>
                <span>Active weights</span>
                <span className="metric">
                  {Object.entries(rank?.weights || config.weights).map(([key, value]) => `${key.slice(0, 3)} ${pct(value, 0)}`).join(" · ")}
                </span>
              </div>
            </div>
          </div>
        </Panel>
      </div>

      <div className="mt-4 grid gap-4 xl:grid-cols-[1.55fr_1fr]">
        <Panel className="overflow-hidden">
          <PanelHeader
            title="Current leaderboard"
            subtitle={`Top 10 of ${fmt(rank?.population.ranked, 0)} ranked candidates · ${config.presetName}`}
            actions={
              <Link to="/asteroids" className="btn !py-1.5 !text-[11px]">
                Explorer <ArrowRight size={13} />
              </Link>
            }
          />
          <div className="overflow-x-auto scroll-thin">
            <table className="data-table">
              <thead>
                <tr>
                  <th>#</th>
                  <th>Candidate</th>
                  <th>Score</th>
                  <th>Δv</th>
                  <th>Duration</th>
                  <th>Diameter</th>
                  <th>Pareto</th>
                </tr>
              </thead>
              <tbody>
                {top.map((candidate) => (
                  <tr key={candidate.id} className="cursor-pointer" onClick={() => window.location.assign(`/asteroids/${candidate.id}`)}>
                    <td className="metric">{candidate.rank}</td>
                    <td>
                      <Link to={`/asteroids/${candidate.id}`} className="block">
                        <span className="text-[12.5px] font-medium">{shortName(candidate)}</span>
                        {shortName(candidate) !== candidate.des && (
                          <span className="metric block text-[10px]" style={{ color: "var(--faint)" }}>{candidate.des}</span>
                        )}
                      </Link>
                    </td>
                    <td>
                      <span className="metric font-semibold" style={{ color: scoreColor(candidate.score) }}>
                        {fmt(candidate.score, 4)}
                      </span>
                    </td>
                    <td className="metric">{fmt(candidate.min_dv_km_s, 3)}</td>
                    <td className="metric">{fmt(candidate.min_dv_duration_days, 0)}</td>
                    <td className="metric">{fmt(candidate.diameter_km, 4)}</td>
                    <td>{candidate.pareto ? <Badge tone="good">frontier</Badge> : <span style={{ color: "var(--faint)" }}>—</span>}</td>
                  </tr>
                ))}
                {!top.length && (
                  <tr><td colSpan={7} className="py-8 text-center text-xs" style={{ color: "var(--muted)" }}>No data</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </Panel>

        <div className="space-y-4">
          <Panel>
            <PanelHeader title="Data integrity" subtitle="Provenance recorded with this snapshot" icon={<ShieldCheck size={16} />} />
            <div className="space-y-2.5 p-4 text-[11px]">
              <Row label="Snapshot" value={<span className="metric">{snapshot.snapshot_uid.slice(0, 8)}…</span>} />
              <Row label="Retrieved" value={<span className="metric">{utcDate(snapshot.created_at)}</span>} />
              <Row label="NHATS API" value={`v${snapshot.nhats_version}`} />
              <Row label="SBDB API" value={`v${snapshot.sbdb_version}`} />
              <Row label="Checksum" value={<span className="metric">{snapshot.checksum?.slice(0, 12)}…</span>} />
              <Row label="Excluded records" value={`${snapshot.excluded_count}`} />
              <Row
                label="Source status"
                value={
                  <Badge tone={status.stale ? "warn" : "good"}>
                    {status.stale ? "cached / stale" : "verified"}
                  </Badge>
                }
              />
              <div className="pt-1">
                <Link to="/data-audit" className="btn w-full !py-1.5 !text-[11px]">
                  Full audit trail <ArrowRight size={13} />
                </Link>
              </div>
            </div>
          </Panel>

          <Panel>
            <PanelHeader title="Score distribution" subtitle="All ranked candidates under the active profile" />
            <div style={{ height: 190 }}>
              {rank && <ScoreHistogram edges={rank.summary.histogram.bin_edges} counts={rank.summary.histogram.counts} />}
            </div>
            <div className="grid grid-cols-3 gap-2 border-t px-4 py-3 text-center" style={{ borderColor: "var(--border)" }}>
              <div><div className="label">median</div><div className="metric mt-1 text-sm">{fmt(rank?.summary.score_median, 3)}</div></div>
              <div><div className="label">mean</div><div className="metric mt-1 text-sm">{fmt(rank?.summary.score_mean, 3)}</div></div>
              <div><div className="label">σ</div><div className="metric mt-1 text-sm">{fmt(rank?.summary.score_std, 3)}</div></div>
            </div>
          </Panel>
        </div>
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Panel>
          <PanelHeader title="Criterion definitions in force" subtitle="Directions are applied by the backend normalisation, never by the interface" />
          <div className="grid gap-2 p-4 sm:grid-cols-2">
            {(rank?.criteria || status.criteria).filter((criterion) => criterion.active !== false).map((criterion) => (
              <div key={criterion.key} className="rounded-xl border p-3" style={{ borderColor: "var(--border)" }}>
                <div className="flex items-center justify-between">
                  <span className="flex items-center gap-1.5 text-xs font-semibold">
                    <span className="inline-block h-2 w-2 rounded-full" style={{ background: criterion.color }} />
                    {criterion.short_label}
                  </span>
                  <Badge tone={criterion.direction === "cost" ? "warn" : "good"}>{criterion.direction}</Badge>
                </div>
                <div className="metric mt-1 text-[10px]" style={{ color: "var(--faint)" }}>
                  weight {pct(rank?.weights[criterion.key] ?? config.weights[criterion.key] ?? 0, 1)} · {criterion.unit}
                </div>
                <p className="mt-1.5 text-[10.5px] leading-snug" style={{ color: "var(--muted)" }}>
                  {criterion.definition}
                </p>
              </div>
            ))}
          </div>
        </Panel>

        <Panel>
          <PanelHeader title="Recent analysis runs" subtitle="Every persisted run stores its snapshot, weights, normalisation and seed" actions={<Link to="/research" className="btn !py-1.5 !text-[11px]">Export</Link>} />
          <div className="p-4">
            {runsQuery.isLoading && <Spinner label="Loading runs…" />}
            {!runsQuery.isLoading && !(runsQuery.data?.runs || []).length && (
              <Note tone="info">No analysis runs have been persisted yet. Run an analysis to build the audit trail.</Note>
            )}
            <div className="space-y-2">
              {(runsQuery.data?.runs || []).slice(0, 6).map((run) => (
                <div key={run.uid} className="flex items-center justify-between rounded-xl border px-3 py-2" style={{ borderColor: "var(--border)" }}>
                  <div>
                    <div className="flex items-center gap-2">
                      <Badge tone={run.kind === "monte_carlo" ? "violet" : run.kind === "pareto" ? "good" : "info"}>{run.kind.replace("_", " ")}</Badge>
                      <span className="metric text-[10px]" style={{ color: "var(--faint)" }}>{run.uid.slice(0, 8)}</span>
                    </div>
                    <div className="mt-1 text-[10px]" style={{ color: "var(--muted)" }}>
                      {relativeTime(run.created_at)} · {run.duration_ms} ms
                      {run.seed !== null && ` · seed ${run.seed}`}
                    </div>
                  </div>
                  <CheckCircle2 size={14} style={{ color: "var(--accent)" }} />
                </div>
              ))}
            </div>
          </div>
        </Panel>
      </div>
    </>
  );
}

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-3 border-b pb-1.5" style={{ borderColor: "var(--border)" }}>
      <span style={{ color: "var(--muted)" }}>{label}</span>
      <span className="text-right">{value}</span>
    </div>
  );
}
