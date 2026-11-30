import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Columns3, RefreshCw, ShieldAlert } from "lucide-react";
import { useApp } from "../context/AppContext";
import { api } from "../lib/api";
import { fmt, pct, scoreColor, shortName, utcDate } from "../lib/format";
import { ContributionBars } from "../components/charts";
import { Badge, ErrorBox, KeyValue, Note, Panel, PanelHeader, PageHeader, Spinner, Stat } from "../components/ui";

export default function AsteroidDetail() {
  const { id } = useParams();
  const asteroidId = Number(id);
  const { config, compareIds, toggleCompare, notify } = useApp();
  const queryClient = useQueryClient();
  const [rawOpen, setRawOpen] = useState(false);

  const query = useQuery({
    queryKey: ["asteroid", asteroidId, config.normalization],
    queryFn: () => api.asteroid(asteroidId, false, config.normalization),
    enabled: Number.isFinite(asteroidId),
  });

  const refresh = useMutation({
    mutationFn: () => api.asteroid(asteroidId, true, config.normalization),
    onSuccess: (data) => {
      queryClient.setQueryData(["asteroid", asteroidId, config.normalization], data);
      notify("Requested fresh JPL detail records");
    },
    onError: (error: Error) => notify(error.message),
  });

  if (query.isLoading) return <Spinner label="Loading candidate profile…" />;
  if (query.isError) return <ErrorBox error={query.error} />;
  const data = query.data!;
  const candidate = data.candidate;
  const context = data.analysis_context;
  const opportunities = data.opportunities;
  const physical = data.physical_parameters;

  return (
    <>
      <Link to="/asteroids" className="btn btn-ghost mb-4 !px-2 !text-xs">
        <ArrowLeft size={14} /> Back to explorer
      </Link>

      <PageHeader
        eyebrow={`Candidate profile · ${candidate.des}`}
        title={shortName(candidate)}
        description={
          <>
            {candidate.fullname} · SPK-ID <span className="metric">{candidate.spkid || "unmatched"}</span> · orbit class{" "}
            {candidate.orbit_class || "unknown"} · match to SBDB {candidate.matched_sbdb ? "verified" : "not found"}
          </>
        }
        actions={
          <>
            <button className="btn" onClick={() => { toggleCompare(candidate.id); notify(compareIds.includes(candidate.id) ? "Removed from comparison" : "Added to comparison"); }}>
              <Columns3 size={15} /> {compareIds.includes(candidate.id) ? "In comparison" : "Add to compare"}
            </button>
            <button className="btn" onClick={() => refresh.mutate()} disabled={refresh.isPending}>
              <RefreshCw size={15} className={refresh.isPending ? "animate-spin" : ""} /> Refresh JPL detail
            </button>
            <Link className="btn btn-primary" to="/mission-lab">Adjust weights</Link>
          </>
        }
      />

      <div className="mb-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-6">
        <Stat label="Composite rank" value={context.rank ?? "—"} note={`of ${context.ranked_population ?? 0} ranked`} accent="var(--accent)" />
        <Stat label="Score" value={fmt(context.score, 4)} note={config.presetName} accent={scoreColor(context.score)} />
        <Stat label="Delta-v" value={fmt(candidate.min_dv_km_s, 3)} note="km/s · min-Δv opportunity" accent="var(--accent)" />
        <Stat label="Duration" value={fmt(candidate.min_dv_duration_days, 0)} note="days · same opportunity" accent="var(--accent-2)" />
        <Stat label="Diameter" value={fmt(candidate.diameter_km, 4)} note={`km · ${candidate.diameter_source || "unavailable"}`} accent="var(--warning)" />
        <Stat label="Orbit condition" value={candidate.occ ?? "—"} note="code 0–9 (lower is better)" accent="var(--accent-3)" />
      </div>

      {context.excluded_reason && (
        <div className="mb-4">
          <Note tone="warn">
            This candidate is not ranked under the active profile: {context.excluded_reason}. Its values are
            shown for inspection but it is excluded from the scoring population rather than imputed.
          </Note>
        </div>
      )}

      <div className="grid gap-4 xl:grid-cols-[1.2fr_1fr]">
        <Panel>
          <PanelHeader
            title="Why this score?"
            subtitle="Every normalised value and weighted contribution is produced by the backend for the active profile."
            icon={<ShieldAlert size={15} />}
            actions={<Badge tone={context.pareto ? "good" : "neutral"}>{context.pareto ? "Pareto-efficient" : "dominated"}</Badge>}
          />
          <div className="p-5">
            {context.breakdown?.length ? (
              <ContributionBars breakdown={context.breakdown} score={context.score} />
            ) : (
              <Note tone="warn">No calculation breakdown is available because the candidate lacks active criteria.</Note>
            )}
            {context.breakdown?.length > 0 && (
              <div className="mt-4 grid gap-2 border-t pt-3 text-[11px] sm:grid-cols-2" style={{ borderColor: "var(--border)", color: "var(--muted)" }}>
                <div>Dominated by <strong className="metric">{context.dominated_by_count}</strong> candidates</div>
                <div>Dominates <strong className="metric">{context.dominates_count}</strong> candidates</div>
              </div>
            )}
          </div>
        </Panel>

        <Panel>
          <PanelHeader
            title="Mission opportunities (NHATS)"
            subtitle="Both documented opportunities are listed separately; their delta-v and duration are never combined."
            actions={opportunities.cached ? <Badge tone="neutral">cached</Badge> : opportunities.available ? <Badge tone="good">live</Badge> : null}
          />
          <div className="p-4">
            {opportunities.error && <Note tone="warn">NHATS detail unavailable: {opportunities.error}</Note>}
            {opportunities.available ? (
              <>
                <div className="overflow-x-auto scroll-thin">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Opportunity</th>
                        <th>Launch</th>
                        <th>Δv km/s</th>
                        <th>Duration d</th>
                        <th>Out / stay / ret</th>
                        <th>C3</th>
                      </tr>
                    </thead>
                    <tbody>
                      {opportunities.records.map((record: any) => (
                        <tr key={record.kind}>
                          <td className="text-[11px] font-medium">{record.kind === "minimum_delta_v" ? "Minimum Δv" : "Minimum duration"}</td>
                          <td className="metric">{record.launch_date || "—"}</td>
                          <td className="metric">{fmt(record.delta_v_km_s, 3)}</td>
                          <td className="metric">{fmt(record.duration_days, 0)}</td>
                          <td className="metric text-[10.5px]">
                            {fmt(record.duration_outbound_days, 0)} / {fmt(record.duration_at_asteroid_days, 0)} / {fmt(record.duration_return_days, 0)}
                          </td>
                          <td className="metric">{fmt(record.c3_km2_s2, 2)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <div className="mt-2 text-[10.5px]" style={{ color: "var(--faint)" }}>
                  Retrieved {utcDate(opportunities.retrieved_at)} · trajectory IDs{" "}
                  {opportunities.records.map((record: any) => record.trajectory_id).join(", ")} · query{" "}
                  <span className="metric">{JSON.stringify(opportunities.query)}</span>
                </div>
              </>
            ) : (
              !opportunities.error && <Spinner label="No opportunity records returned." />
            )}
            <p className="mt-3 text-[10.5px] leading-relaxed" style={{ color: "var(--muted)" }}>
              {opportunities.note}
            </p>
          </div>
        </Panel>
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-3">
        <Panel>
          <PanelHeader title="Physical parameters (SBDB)" subtitle="Published values with uncertainties and references" />
          <div className="p-4">
            {physical.available ? (
              <KeyValue
                rows={Object.entries(physical.records.parameters as Record<string, any>)
                  .filter(([key]) => ["H", "diameter", "albedo", "rot_per", "spec_B"].includes(key))
                  .map(([key, value]) => [
                    `${key}${value.units ? ` (${value.units})` : ""}`,
                    <span key={key} title={value.reference || ""}>
                      {value.value ?? "—"}
                      {value.sigma ? <span style={{ color: "var(--faint)" }}> ± {value.sigma}</span> : null}
                    </span>,
                  ])}
              />
            ) : (
              <Note tone="warn">{physical.error || "No SBDB physical-parameter record available."}</Note>
            )}
            <div className="mt-3 text-[10px]" style={{ color: "var(--faint)" }}>
              SBDB condition code: {physical.records?.condition_code ?? "—"} · data arc {physical.records?.data_arc ?? "—"} d ·
              RMS {physical.records?.rms ?? "—"} · retrieved {utcDate(physical.retrieved_at)}
            </div>
          </div>
        </Panel>

        <Panel>
          <PanelHeader title="Diameter provenance" subtitle="Measured, database-provided and derived values are distinguished" />
          <div className="space-y-3 p-4 text-[11px]">
            <div className="flex items-center justify-between">
              <span style={{ color: "var(--muted)" }}>Value used</span>
              <span className="metric font-semibold">{fmt(candidate.diameter_km, 5)} km</span>
            </div>
            <div className="flex items-center justify-between">
              <span style={{ color: "var(--muted)" }}>Source class</span>
              <Badge tone={candidate.diameter_source === "sbdb_published" ? "good" : "warn"}>
                {candidate.diameter_source || "unavailable"}
              </Badge>
            </div>
            <div className="flex items-center justify-between">
              <span style={{ color: "var(--muted)" }}>Uncertainty</span>
              <span className="metric">{candidate.diameter_sigma_km ? `± ${fmt(candidate.diameter_sigma_km, 5)} km` : "not propagated"}</span>
            </div>
            <div className="flex items-center justify-between">
              <span style={{ color: "var(--muted)" }}>NHATS size interval</span>
              <span className="metric">
                {candidate.diameter_min_km ? `${fmt(candidate.diameter_min_km, 4)}–${fmt(candidate.diameter_max_km, 4)} km` : "—"}
              </span>
            </div>
            <p className="leading-relaxed" style={{ color: "var(--muted)" }}>{candidate.diameter_method}</p>
            <div className="border-t pt-2" style={{ borderColor: "var(--border)" }}>
              <div className="label mb-1">Absolute magnitude</div>
              <div className="metric text-xs">{fmt(candidate.h_mag, 2)} mag · albedo {candidate.albedo ?? "missing"}</div>
            </div>
          </div>
        </Panel>

        <Panel>
          <PanelHeader title="Data quality & provenance" subtitle={`Completeness ${candidate.completeness.toFixed(2)} of audited fields`} />
          <div className="space-y-3 p-4">
            <div className="flex flex-wrap gap-1.5">
              {candidate.quality_flags.length ? candidate.quality_flags.map((flag: string) => (
                <Badge key={flag} tone={flag.startsWith("invalid") ? "bad" : flag.includes("derived") || flag.includes("wide") ? "warn" : "neutral"}>
                  {flag}
                </Badge>
              )) : <Badge tone="good">no flags</Badge>}
            </div>
            <div className="text-[11px]" style={{ color: "var(--muted)" }}>
              Missing audited fields: {candidate.missing_fields.length ? candidate.missing_fields.join(", ") : "none"}
            </div>
            <div className="text-[10px]" style={{ color: "var(--faint)" }}>
              Snapshot {data.dataset.snapshot_uid} · retrieved {utcDate(data.dataset.created_at)} · checksum{" "}
              {data.dataset.checksum?.slice(0, 16)}…
            </div>
            <button className="btn w-full !py-1.5 !text-[11px]" onClick={() => setRawOpen(!rawOpen)}>
              {rawOpen ? "Hide" : "Show"} raw source records
            </button>
            {rawOpen && (
              <pre className="max-h-52 overflow-auto scroll-thin rounded-lg p-2 text-[9px] leading-snug" style={{ background: "var(--surface-3)" }}>
                {JSON.stringify(data.raw, null, 2)}
              </pre>
            )}
          </div>
        </Panel>
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Panel>
          <PanelHeader title="Opportunity trade-off" subtitle="Minimum delta-v and minimum duration are distinct trajectories" />
          <div className="grid gap-3 p-4 sm:grid-cols-2">
            <div className="panel-flat p-3">
              <div className="label mb-1">Minimum Δv opportunity</div>
              <div className="metric text-lg">{fmt(candidate.min_dv_km_s, 3)} <span className="text-xs">km/s</span></div>
              <div className="mt-1 text-[11px]" style={{ color: "var(--muted)" }}>
                duration {fmt(candidate.min_dv_duration_days, 0)} d
              </div>
            </div>
            <div className="panel-flat p-3">
              <div className="label mb-1">Minimum duration opportunity</div>
              <div className="metric text-lg">{fmt(candidate.min_duration_days, 0)} <span className="text-xs">days</span></div>
              <div className="mt-1 text-[11px]" style={{ color: "var(--muted)" }}>
                delta-v {fmt(candidate.min_duration_dv_km_s, 3)} km/s
              </div>
            </div>
          </div>
        </Panel>

        <Panel>
          <PanelHeader title="Snapshot history" subtitle="Every recorded appearance of this designation" />
          <div className="overflow-x-auto scroll-thin">
            <table className="data-table">
              <thead><tr><th>Snapshot</th><th>Retrieved</th><th>Δv</th><th>Duration</th><th>Diameter</th></tr></thead>
              <tbody>
                {data.snapshot_history.map((row: any) => (
                  <tr key={`${row.snapshot_uid}-${row.retrieved_at}`}>
                    <td className="metric text-[10px]">{row.snapshot_uid?.slice(0, 8)}…</td>
                    <td className="text-[10px]">{utcDate(row.snapshot_created_at)}</td>
                    <td className="metric">{fmt(row.min_dv_km_s, 3)}</td>
                    <td className="metric">{fmt(row.min_dv_duration_days, 0)}</td>
                    <td className="metric">{fmt(row.diameter_km, 4)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      </div>
    </>
  );
}
