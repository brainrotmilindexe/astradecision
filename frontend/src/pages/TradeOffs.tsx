import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Download, Info, Layers, ScatterChart as ScatterIcon } from "lucide-react";
import { useAnalysisConfig, useApp } from "../context/AppContext";
import { api } from "../lib/api";
import { downloadChartSvg, fmt, pct, scoreColor, shortName } from "../lib/format";
import { CorrelationMatrix, LandscapeScatter, ParallelCoordinates } from "../components/charts";
import { Badge, EmptyState, ErrorBox, Note, Panel, PanelHeader, PageHeader, Segmented, Spinner, Stat } from "../components/ui";

const CRITERION_COLORS: Record<string, string> = {
  delta_v: "var(--accent)",
  duration: "var(--accent-2)",
  diameter: "var(--warning)",
  occ: "var(--accent-3)",
};

export default function TradeOffs() {
  const { status, config, compareIds, toggleCompare, notify } = useApp();
  const analysisConfig = useAnalysisConfig();
  const [yKey, setYKey] = useState<"min_dv_duration_days" | "diameter_km" | "occ">("min_dv_duration_days");
  const [colorKey, setColorKey] = useState<"pareto" | "score" | "occ">("pareto");
  const [frontierOnly, setFrontierOnly] = useState(false);

  const paretoQuery = useQuery({
    queryKey: ["pareto", analysisConfig],
    queryFn: () => api.pareto(analysisConfig),
    enabled: Boolean(status?.has_data),
  });
  const statsQuery = useQuery({
    queryKey: ["statistics", analysisConfig],
    queryFn: () => api.statistics(analysisConfig),
    enabled: Boolean(status?.has_data),
  });

  const data = paretoQuery.data;
  const candidates = useMemo(
    () => (data?.candidates || []).filter((candidate) => !frontierOnly || candidate.pareto),
    [data, frontierOnly],
  );

  if (!status?.has_data) {
    return <Panel><EmptyState title="No dataset" description="Acquire data first." action={<Link className="btn btn-primary" to="/pipeline">Pipeline</Link>} /></Panel>;
  }

  return (
    <>
      <PageHeader
        eyebrow="Workspace 04 · Trade-off & Pareto analysis"
        title="Multi-objective trade-off laboratory"
        description="Pareto dominance is computed on the backend from the direction-corrected normalised matrix. A candidate is non-dominated only when no other candidate is at least as good on every active criterion and strictly better on one."
        actions={
          <button
            className="btn"
            onClick={() => {
              const ok = downloadChartSvg("tradeoff-chart", "astradecision_tradeoffs.svg");
              notify(ok ? "Chart exported as SVG" : "Chart not ready");
            }}
          >
            <Download size={15} /> Export chart
          </button>
        }
      />

      {paretoQuery.isError && <div className="mb-4"><ErrorBox error={paretoQuery.error} /></div>}

      <div className="mb-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Stat label="Population" value={data?.summary.population ?? "—"} note="complete on active criteria" accent="var(--accent)" />
        <Stat label="Pareto frontier" value={data?.summary.pareto_count ?? "—"} note={`${pct(data?.summary.frontier_share, 1)} of population`} accent="var(--success)" />
        <Stat label="Dominated" value={data?.summary.dominated_count ?? "—"} note="at least one better trade-off exists" accent="var(--accent-2)" />
        <Stat
          label="Criteria active"
          value={data?.active_criteria.length ?? "—"}
          note={`${config.presetName} · ${config.normalization === "minmax" ? "min–max" : "percentile"}`}
          accent="var(--warning)"
        />
      </div>

      <div className="grid gap-4 xl:grid-cols-[1.55fr_1fr]">
        <Panel className="overflow-hidden">
          <PanelHeader
            title="Mission accessibility plane"
            subtitle="Bubble area encodes diameter. Turquoise = Pareto-efficient; amber = selected for comparison."
            icon={<ScatterIcon size={15} />}
            actions={
              <div className="flex flex-wrap items-center gap-2">
                <select className="input !w-auto !py-1 !text-[11px]" value={yKey} onChange={(event) => setYKey(event.target.value as typeof yKey)}>
                  <option value="min_dv_duration_days">Y: duration (days)</option>
                  <option value="diameter_km">Y: diameter (km)</option>
                  <option value="occ">Y: orbit condition code</option>
                </select>
                <select className="input !w-auto !py-1 !text-[11px]" value={colorKey} onChange={(event) => setColorKey(event.target.value as typeof colorKey)}>
                  <option value="pareto">Colour: Pareto</option>
                  <option value="score">Colour: score</option>
                  <option value="occ">Colour: OCC</option>
                </select>
              </div>
            }
          />
          {paretoQuery.isLoading ? (
            <Spinner label="Computing Pareto frontier…" />
          ) : (
            <div id="tradeoff-chart">
              <LandscapeScatter
                candidates={candidates}
                yKey={yKey}
                colorKey={colorKey}
                height={430}
                selectedIds={compareIds}
                onSelect={(id) => {
                  toggleCompare(id);
                  notify(compareIds.includes(id) ? "Removed from comparison" : "Added to comparison");
                }}
              />
            </div>
          )}
          <div className="flex flex-wrap items-center justify-between gap-2 border-t px-4 py-2 text-[10.5px]" style={{ borderColor: "var(--border)", color: "var(--muted)" }}>
            <span>Click a point to add or remove it from the comparison set.</span>
            <label className="flex items-center gap-1.5">
              <input type="checkbox" checked={frontierOnly} onChange={(event) => setFrontierOnly(event.target.checked)} />
              Show frontier only
            </label>
          </div>
        </Panel>

        <div className="space-y-4">
          <Panel>
            <PanelHeader title="Criterion correlation" subtitle="Spearman ρ on raw criterion values (missing pairs excluded)" icon={<Layers size={15} />} />
            <div className="p-4">
              {statsQuery.isLoading && <Spinner label="Computing correlations…" />}
              {statsQuery.data && (
                <CorrelationMatrix
                  matrix={statsQuery.data.result.correlations.matrix}
                  criteria={statsQuery.data.result.correlations.criteria}
                />
              )}
              <div className="mt-3 text-[10px] leading-relaxed" style={{ color: "var(--faint)" }}>
                Correlation describes association in this population, not causation. Diagonal = 1.0 by definition.
              </div>
            </div>
          </Panel>

          <Panel>
            <PanelHeader title="What Pareto dominance means" icon={<Info size={15} />} />
            <div className="space-y-2 p-4 text-[11px] leading-relaxed" style={{ color: "var(--muted)" }}>
              <p>
                With cost criteria inverted, <span className="metric">a ≻ b</span> when a is at least as good as b
                on every active criterion and strictly better on at least one.
              </p>
              <p>
                Frontier membership is not a mission recommendation. It only states that no candidate in this
                dataset improves all criteria at once; choosing among frontier members requires an explicit
                preference vector.
              </p>
              <div className="flex flex-wrap gap-1.5 pt-1">
                {data?.active_criteria.map((criterion) => (
                  <Badge key={criterion} tone="neutral">{criterion}: {data.summary.directions[criterion]}</Badge>
                ))}
              </div>
            </div>
          </Panel>
        </div>
      </div>

      <div className="mt-4 grid gap-4 xl:grid-cols-[1.4fr_1fr]">
        <Panel className="overflow-hidden">
          <PanelHeader title="Pareto frontier" subtitle={`${data?.summary.pareto_count ?? 0} non-dominated candidates · ranked by current score`} />
          <div className="max-h-[430px] overflow-auto scroll-thin">
            <table className="data-table">
              <thead className="sticky top-0" style={{ background: "var(--surface)" }}>
                <tr><th>#</th><th>Candidate</th><th>Score</th><th>Δv</th><th>Duration</th><th>Diameter</th><th>Dominated by</th><th></th></tr>
              </thead>
              <tbody>
                {(data?.frontier || []).map((candidate) => (
                  <tr key={candidate.id}>
                    <td className="metric">{candidate.rank}</td>
                    <td>
                      <Link to={`/asteroids/${candidate.id}`} className="text-[12px] font-medium hover:underline">{shortName(candidate)}</Link>
                      {shortName(candidate) !== candidate.des && (
                        <div className="metric text-[9.5px]" style={{ color: "var(--faint)" }}>{candidate.des}</div>
                      )}
                    </td>
                    <td className="metric font-semibold" style={{ color: scoreColor(candidate.score) }}>{fmt(candidate.score, 4)}</td>
                    <td className="metric">{fmt(candidate.min_dv_km_s, 3)}</td>
                    <td className="metric">{fmt(candidate.min_dv_duration_days, 0)}</td>
                    <td className="metric">{fmt(candidate.diameter_km, 4)}</td>
                    <td className="metric">{candidate.dominated_by_count}</td>
                    <td>
                      <button className="btn !px-2 !py-0.5 !text-[10px]" onClick={() => toggleCompare(candidate.id)}>
                        {compareIds.includes(candidate.id) ? "remove" : "compare"}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>

        <Panel>
          <PanelHeader title="Parallel coordinates" subtitle="Normalised criterion values for the leading candidates (top 40 by rank)" />
          <div className="p-3">
            <ParallelCoordinates
              candidates={data?.candidates || []}
              criteria={data?.active_criteria || []}
              colors={CRITERION_COLORS}
            />
            <div className="px-2 pt-2 text-[10px]" style={{ color: "var(--faint)" }}>
              Each line is one candidate across the active normalised criteria. Turquoise lines are Pareto-efficient.
            </div>
          </div>
        </Panel>
      </div>

      <div className="mt-4">
        <Note tone="info">
          {data?.summary.interpretation} Switch axis or colour encodings above — the underlying values come from the
          same backend response; no visual re-scoring occurs in the browser.
        </Note>
      </div>
    </>
  );
}
