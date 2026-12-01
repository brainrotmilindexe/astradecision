import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, Cell, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Columns3, Search, Trash2 } from "lucide-react";
import { useAnalysisConfig, useApp } from "../context/AppContext";
import { api, type Candidate } from "../lib/api";
import { fmt, pct, scoreColor, shortName } from "../lib/format";
import { CandidateRadar, ContributionBars } from "../components/charts";
import { Badge, EmptyState, ErrorBox, Note, Panel, PanelHeader, PageHeader, Spinner } from "../components/ui";

// Warm and cool tones alternate so adjacent candidates never share a hue.
const PALETTE = ["var(--accent)", "var(--info)", "var(--success)", "var(--accent-3)", "var(--error)", "var(--accent-2)"];

export default function Compare() {
  const { status, config, setPreset, compareIds, toggleCompare, clearCompare } = useApp();
  const analysisConfig = useAnalysisConfig();
  const [search, setSearch] = useState("");

  const rankQuery = useQuery({
    queryKey: ["rank", analysisConfig, "compare-picker"],
    queryFn: () => api.rank({ ...analysisConfig, limit: 10000, include_baseline: true }),
    enabled: Boolean(status?.has_data),
  });

  const compareQuery = useQuery({
    queryKey: ["compare", analysisConfig, compareIds],
    queryFn: () => api.compare({ ...analysisConfig, candidate_ids: compareIds }),
    enabled: Boolean(status?.has_data) && compareIds.length >= 2,
  });

  const picker = useMemo(() => {
    const rows = rankQuery.data?.candidates || [];
    const term = search.trim().toLowerCase();
    return rows
      .filter((candidate) => !term || `${candidate.des} ${candidate.fullname}`.toLowerCase().includes(term))
      .slice(0, 40);
  }, [rankQuery.data, search]);

  const candidates: Candidate[] = (compareQuery.data?.candidates as Candidate[]) || [];
  const robustness = (compareQuery.data?.robustness || {}) as Record<string, any>;

  const contributionData = useMemo(() => {
    const criteria = compareQuery.data?.active_criteria || [];
    return criteria.map((criterion: string) => {
      const row: Record<string, string | number> = { criterion };
      candidates.forEach((candidate) => {
        const entry = candidate.breakdown?.find((b) => b.criterion === criterion);
        row[candidate.des] = entry?.contribution ?? 0;
      });
      return row;
    });
  }, [compareQuery.data, candidates]);

  if (!status?.has_data) {
    return <Panel><EmptyState title="No dataset" description="Acquire data first." action={<Link className="btn btn-primary" to="/pipeline">Pipeline</Link>} /></Panel>;
  }

  return (
    <>
      <PageHeader
        eyebrow="Workspace 08 · Candidate comparison"
        title="Side-by-side decision comparison"
        description="Select two to six candidates. The backend ranks the entire population first, then returns the selected candidates so their scores remain comparable with the full leaderboard. Changing the profile updates the comparison without losing the selection."
        actions={
          <>
            <button className="btn" onClick={clearCompare} disabled={!compareIds.length}>Clear selection</button>
            <Link to="/mission-lab" className="btn btn-primary">Change profile</Link>
          </>
        }
      />

      <Panel className="mb-4">
        <div className="flex flex-wrap items-center gap-2 p-3">
          {status.presets.map((preset) => (
            <button
              key={preset.key}
              onClick={() => setPreset(preset)}
              className="chip cursor-pointer"
              style={{
                borderColor: config.presetKey === preset.key ? "var(--border-strong)" : "var(--border)",
                color: config.presetKey === preset.key ? "var(--text)" : "var(--muted)",
              }}
            >
              {preset.name}
            </button>
          ))}
          <span className="ml-auto text-[11px]" style={{ color: "var(--muted)" }}>
            Active weights: {Object.entries(config.weights).map(([k, v]) => `${k} ${pct(v, 0)}`).join(" · ")}
          </span>
        </div>
      </Panel>

      <div className="grid gap-4 xl:grid-cols-[300px_1fr] [&>*]:min-w-0">
        <Panel className="overflow-hidden">
          <PanelHeader title="Candidate picker" subtitle={`${compareIds.length} of 6 selected`} icon={<Columns3 size={15} />} />
          <div className="p-3">
            <div className="relative mb-2">
              <Search size={14} className="absolute left-2.5 top-1/2 -translate-y-1/2" style={{ color: "var(--faint)" }} />
              <input className="input !py-1.5 !pl-8 !text-xs" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Filter ranked candidates" />
            </div>
            <div className="max-h-[520px] space-y-1 overflow-auto scroll-thin">
              {picker.map((candidate) => {
                const active = compareIds.includes(candidate.id);
                return (
                  <button
                    key={candidate.id}
                    onClick={() => toggleCompare(candidate.id)}
                    className="flex w-full items-center justify-between gap-2 rounded-lg px-2.5 py-1.5 text-left text-[11px] transition"
                    style={{ background: active ? "var(--surface-3)" : "transparent" }}
                  >
                    <span className="min-w-0">
                      <span className="block truncate font-medium">{shortName(candidate)}</span>
                      <span className="metric block text-[9px]" style={{ color: "var(--faint)" }}>
                        {shortName(candidate) !== candidate.des ? `${candidate.des} · ` : ""}rank {candidate.rank}
                      </span>
                    </span>
                    <span className="metric text-[10px]" style={{ color: active ? "var(--accent)" : "var(--faint)" }}>
                      {active ? "selected" : fmt(candidate.score, 3)}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>
        </Panel>

        <div className="space-y-4">
          {compareQuery.isError && <ErrorBox error={compareQuery.error} />}
          {compareIds.length < 2 && (
            <Panel className="overflow-hidden">
              <PanelHeader
                title="Comparison"
                subtitle="Rank, score, physical parameters and Monte Carlo robustness for two to six candidates"
              />
              <EmptyState
                icon={<Columns3 size={20} />}
                title="Select at least two candidates"
                description="Use the picker on the left, or add candidates from the asteroid explorer."
                action={<Link to="/asteroids" className="btn btn-primary">Open explorer</Link>}
              />
            </Panel>
          )}
          {compareIds.length >= 2 && compareQuery.isLoading && <Panel><Spinner label="Comparing candidates…" /></Panel>}

          {compareQuery.data && candidates.length >= 2 && (
            <>
              <div className="grid gap-4 lg:grid-cols-[1fr_1fr] [&>*]:min-w-0">
                <Panel>
                  <PanelHeader title="Normalised profile" subtitle="Radar shows direction-corrected values; area is illustrative, not a physical geometry" />
                  <div style={{ height: 300 }}>
                    <CandidateRadar
                      candidates={candidates}
                      criteria={compareQuery.data.active_criteria}
                      colors={{}}
                    />
                  </div>
                  <div className="px-4 pb-3 text-[10px]" style={{ color: "var(--faint)" }}>
                    Radar charts exaggerate differences and depend on criterion ordering; compare exact values in the table below.
                  </div>
                </Panel>

                <Panel>
                  <PanelHeader title="Weighted contributions" subtitle="Per-criterion contribution to the composite score" />
                  <div style={{ height: 300 }} className="px-2 py-2">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={contributionData} margin={{ top: 8, right: 18, bottom: 4, left: 0 }}>
                        <CartesianGrid stroke="var(--grid)" strokeDasharray="3 3" vertical={false} />
                        <XAxis dataKey="criterion" tick={{ fill: "var(--faint)", fontSize: 10 }} stroke="var(--grid)" tickMargin={8} height={30} />
                        <YAxis tick={{ fill: "var(--faint)", fontSize: 9 }} stroke="var(--grid)" tickFormatter={(value) => Number(value).toFixed(2)} />
                        <Tooltip contentStyle={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: 12, fontSize: 11 }} formatter={(value: any) => fmt(Number(value), 4)} />
                        <Legend wrapperStyle={{ fontSize: 10 }} />
                        {candidates.map((candidate, index) => (
                          <Bar key={candidate.id} dataKey={candidate.des} fill={PALETTE[index % PALETTE.length]} radius={[3, 3, 0, 0]}>
                            {contributionData.map((_row: Record<string, string | number>, rowIndex: number) => <Cell key={rowIndex} fill={PALETTE[index % PALETTE.length]} />)}
                          </Bar>
                        ))}
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </Panel>
              </div>

              <Panel className="overflow-hidden">
                <PanelHeader
                  title="Comparison matrix"
                  subtitle={`${compareQuery.data.population.ranked} candidates ranked in the parent population · ${config.presetName}`}
                />
                <div className="overflow-x-auto scroll-thin">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Metric</th>
                        {candidates.map((candidate, index) => (
                          <th key={candidate.id}>
                            <span className="flex items-center gap-1" style={{ color: PALETTE[index % PALETTE.length] }}>
                              {shortName(candidate)}
                            </span>
                            <button className="btn btn-ghost !mt-1 !px-1 !py-0.5 !text-[9px]" onClick={() => toggleCompare(candidate.id)}>
                              <Trash2 size={10} /> remove
                            </button>
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      <Row label="Rank" values={candidates.map((c) => <span className="metric font-semibold">{c.rank}</span>)} />
                      <Row label="Composite score" values={candidates.map((c) => <span className="metric font-semibold" style={{ color: scoreColor(c.score) }}>{fmt(c.score, 4)}</span>)} />
                      <Row label="Baseline rank (equal weights)" values={candidates.map((c) => <span className="metric">{c.baseline_rank ?? "—"}</span>)} />
                      <Row label="Delta-v (km/s)" values={candidates.map((c) => <span className="metric">{fmt(c.min_dv_km_s, 3)}</span>)} />
                      <Row label="Duration of min-Δv opportunity (d)" values={candidates.map((c) => <span className="metric">{fmt(c.min_dv_duration_days, 0)}</span>)} />
                      <Row label="Diameter (km)" values={candidates.map((c) => <span className="metric">{fmt(c.diameter_km, 4)}</span>)} />
                      <Row label="Diameter source" values={candidates.map((c) => <Badge tone={c.diameter_source === "sbdb_published" ? "good" : "warn"}>{c.diameter_source || "n/a"}</Badge>)} />
                      <Row label="Orbit condition code" values={candidates.map((c) => <span className="metric">{c.occ ?? "—"}</span>)} />
                      <Row label="Absolute magnitude H" values={candidates.map((c) => <span className="metric">{fmt(c.h_mag, 2)}</span>)} />
                      <Row label="Albedo" values={candidates.map((c) => <span className="metric">{c.albedo ?? "missing"}</span>)} />
                      <Row label="Pareto" values={candidates.map((c) => c.pareto ? <Badge tone="good">frontier</Badge> : <Badge tone="neutral">dominated</Badge>)} />
                      <Row label="Data completeness" values={candidates.map((c) => <span className="metric">{pct(c.completeness, 0)}</span>)} />
                      <Row
                        label="Monte Carlo robustness"
                        values={candidates.map((c) => {
                          const stats = robustness[c.id];
                          return stats ? (
                            <span className="metric text-[10.5px]">
                              Top-1 {pct(stats.top1_freq, 1)} · mean rank {fmt(stats.mean_rank, 1)}
                            </span>
                          ) : <span style={{ color: "var(--faint)" }}>no run</span>;
                        })}
                      />
                      <Row label="Quality flags" values={candidates.map((c) => (
                        <span className="flex max-w-[220px] flex-wrap gap-1">
                          {c.quality_flags.slice(0, 3).map((flag) => <Badge key={flag} tone="neutral">{flag}</Badge>)}
                          {c.quality_flags.length > 3 && <Badge tone="neutral">+{c.quality_flags.length - 3}</Badge>}
                        </span>
                      ))} />
                      <Row label="Profile" values={candidates.map((c) => <Link className="btn !px-2 !py-1 !text-[10px]" to={`/asteroids/${c.id}`}>open</Link>)} />
                    </tbody>
                  </table>
                </div>
              </Panel>

              <div className="grid gap-4 lg:grid-cols-2 [&>*]:min-w-0">
                {candidates.map((candidate, index) => (
                  <Panel key={candidate.id}>
                    <PanelHeader
                      title={shortName(candidate)}
                      subtitle={`${candidate.des} · rank ${candidate.rank} · ${fmt(candidate.score, 4)}`}
                      actions={<Badge tone="neutral" >#{PALETTE[index % PALETTE.length].slice(1, 4)}</Badge>}
                    />
                    <div className="p-4">
                      {candidate.breakdown?.length ? <ContributionBars breakdown={candidate.breakdown} score={candidate.score} /> : null}
                    </div>
                  </Panel>
                ))}
              </div>

              {compareQuery.data.robustness_run && (
                <Note tone="info">
                  Robustness statistics come from persisted run <span className="metric">{String(compareQuery.data.robustness_run).slice(0, 8)}…</span>{" "}
                  with seed <span className="metric">{robustness[candidates[0]?.id]?.seed}</span>. They are conditional on that run's weight distribution.
                </Note>
              )}
            </>
          )}
        </div>
      </div>
    </>
  );
}

function Row({ label, values }: { label: string; values: React.ReactNode[] }) {
  return (
    <tr>
      <td className="text-[11px]" style={{ color: "var(--muted)" }}>{label}</td>
      {values.map((value, index) => (
        <td key={index} className="text-[11.5px]">{value}</td>
      ))}
    </tr>
  );
}
