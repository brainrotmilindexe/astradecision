import { useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Columns3, Download, Filter, Search, SlidersHorizontal, Table2 } from "lucide-react";
import { useAnalysisConfig, useApp } from "../context/AppContext";
import { api } from "../lib/api";
import { fmt, pct, scoreColor, shortName } from "../lib/format";
import { Badge, EmptyState, ErrorBox, Field, Modal, Note, Panel, PageHeader, Spinner } from "../components/ui";

type SortKey = "rank" | "min_dv_km_s" | "min_dv_duration_days" | "diameter_km" | "score" | "occ" | "top1";

const COLUMNS = [
  { key: "rank", label: "Rank" },
  { key: "score", label: "Score" },
  { key: "dv", label: "Δv (km/s)" },
  { key: "duration", label: "Duration (d)" },
  { key: "diameter", label: "Diameter (km)" },
  { key: "occ", label: "OCC" },
  { key: "robustness", label: "Top-1 freq." },
  { key: "pareto", label: "Pareto" },
  { key: "quality", label: "Data quality" },
] as const;

export default function Asteroids() {
  const { status, config, compareIds, toggleCompare, notify } = useApp();
  const analysisConfig = useAnalysisConfig();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const initialSearch = searchParams.get("search") || "";

  const [search, setSearch] = useState(initialSearch);
  const [minDv, setMinDv] = useState("");
  const [maxDv, setMaxDv] = useState("");
  const [minDiameter, setMinDiameter] = useState("");
  const [occMax, setOccMax] = useState("");
  const [matchedOnly, setMatchedOnly] = useState(false);
  const [paretoOnly, setParetoOnly] = useState(false);
  const [quality, setQuality] = useState("any");
  const [sort, setSort] = useState<SortKey>("rank");
  const [direction, setDirection] = useState<"asc" | "desc">("asc");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [columnsOpen, setColumnsOpen] = useState(false);
  const [visible, setVisible] = useState<string[]>(COLUMNS.map((c) => c.key));
  const [exporting, setExporting] = useState(false);

  const filters = useMemo(() => ({
    search: search || undefined,
    min_dv: minDv ? Number(minDv) : undefined,
    max_dv: maxDv ? Number(maxDv) : undefined,
    min_diameter: minDiameter ? Number(minDiameter) : undefined,
    occ_max: occMax ? Number(occMax) : undefined,
    matched_only: matchedOnly || undefined,
    data_quality: quality,
  }), [search, minDv, maxDv, minDiameter, occMax, matchedOnly, quality]);

  const rankQuery = useQuery({
    queryKey: ["rank", analysisConfig, filters, "explorer"],
    queryFn: () => api.rank({ ...analysisConfig, filters, limit: 10000, include_baseline: false }),
    enabled: Boolean(status?.has_data),
  });

  const mcRunQuery = useQuery({
    queryKey: ["runs", "monte_carlo", "latest"],
    queryFn: () => api.runs("monte_carlo"),
    enabled: Boolean(status?.has_data),
  });
  const latestMc = mcRunQuery.data?.runs?.[0];
  const mcQuery = useQuery({
    queryKey: ["run", latestMc?.uid],
    queryFn: () => api.run(latestMc!.uid),
    enabled: Boolean(latestMc?.uid),
  });
  const robustness = useMemo(() => {
    const map: Record<number, number> = {};
    const rows = (mcQuery.data?.result?.candidates || []) as { id: number; top1_freq: number }[];
    rows.forEach((row) => { map[row.id] = row.top1_freq; });
    return map;
  }, [mcQuery.data]);

  const candidates = useMemo(() => {
    const rows = (rankQuery.data?.candidates || []).filter((candidate) => !paretoOnly || candidate.pareto);
    const getValue = (candidate: any): number => {
      if (sort === "rank") return candidate.rank ?? 0;
      if (sort === "score") return candidate.score ?? 0;
      if (sort === "top1") return robustness[candidate.id] ?? 0;
      if (sort === "occ") return candidate.occ ?? 99;
      return candidate[sort] ?? Number.POSITIVE_INFINITY;
    };
    const sorted = [...rows].sort((a, b) => {
      const av = getValue(a);
      const bv = getValue(b);
      if (av === bv) return a.des.localeCompare(b.des);
      return direction === "asc" ? av - bv : bv - av;
    });
    return sorted;
  }, [rankQuery.data, sort, direction, paretoOnly, robustness]);

  const pages = Math.max(1, Math.ceil(candidates.length / pageSize));
  const current = Math.min(page, pages);
  const pageRows = candidates.slice((current - 1) * pageSize, current * pageSize);

  const exportCsv = async () => {
    setExporting(true);
    try {
      const artifact = await api.createExport({
        kind: "rankings", format: "csv", ...analysisConfig, filters,
      });
      window.location.assign(artifact.download_url);
      notify(`Export ready: ${artifact.filename}`);
    } catch (error) {
      notify(error instanceof Error ? error.message : "Export failed");
    } finally {
      setExporting(false);
    }
  };

  if (!status?.has_data) {
    return (
      <Panel>
        <EmptyState title="No dataset" description="Run the acquisition pipeline to populate the explorer." action={<Link className="btn btn-primary" to="/pipeline">Pipeline control</Link>} />
      </Panel>
    );
  }

  return (
    <>
      <PageHeader
        eyebrow="Workspace 02 · Candidate explorer"
        title="Asteroid explorer"
        description="Search, filter, sort and compare real NHATS candidates. Scores and normalised values are produced by the backend using the active decision profile."
        actions={
          <>
            <button className="btn" onClick={() => setColumnsOpen(true)}><Table2 size={15} /> Columns</button>
            <button className="btn" onClick={() => setFiltersOpen(true)}><Filter size={15} /> Filters</button>
            <button className="btn btn-primary" onClick={exportCsv} disabled={exporting}>
              <Download size={15} /> {exporting ? "Exporting…" : "Export CSV"}
            </button>
          </>
        }
      />

      <Panel className="mb-4">
        <div className="flex flex-wrap items-end gap-3 p-4">
          <div className="min-w-[220px] flex-1">
            <label className="label mb-1.5 block">Search designation, name or SPK-ID</label>
            <div className="relative">
              <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2" style={{ color: "var(--faint)" }} />
              <input
                className="input !pl-9"
                value={search}
                onChange={(event) => { setSearch(event.target.value); setPage(1); }}
                placeholder="e.g. 2000 SG344, 101955, Apophis"
              />
            </div>
          </div>
          <div className="flex flex-wrap items-end gap-2">
            <div>
              <label className="label mb-1.5 block">Sort</label>
              <select className="input !w-auto" value={sort} onChange={(event) => setSort(event.target.value as SortKey)}>
                <option value="rank">Composite rank</option>
                <option value="score">Composite score</option>
                <option value="min_dv_km_s">Delta-v</option>
                <option value="min_dv_duration_days">Duration</option>
                <option value="diameter_km">Diameter</option>
                <option value="occ">Orbit condition code</option>
                <option value="top1">Monte Carlo Top-1 freq.</option>
              </select>
            </div>
            <button className="btn" onClick={() => setDirection(direction === "asc" ? "desc" : "asc")}>
              {direction === "asc" ? "Ascending ↑" : "Descending ↓"}
            </button>
            <label className="btn cursor-pointer">
              <input type="checkbox" checked={paretoOnly} onChange={(event) => { setParetoOnly(event.target.checked); setPage(1); }} />
              Pareto only
            </label>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2 border-t px-4 py-2 text-[11px]" style={{ borderColor: "var(--border)", color: "var(--muted)" }}>
          <SlidersHorizontal size={13} />
          {candidates.length} candidates · {rankQuery.data?.population.excluded_missing_active_criteria ?? 0} excluded for missing active criteria · profile <strong>{config.presetName}</strong>
          {Object.entries(filters).filter(([, value]) => value !== undefined && value !== "any" && value !== "").map(([key, value]) => (
            <Badge key={key} tone="info">{key}={String(value)}</Badge>
          ))}
        </div>
      </Panel>

      {rankQuery.isError && <div className="mb-4"><ErrorBox error={rankQuery.error} /></div>}
      {rankQuery.isLoading && <Panel><Spinner label="Ranking candidates…" /></Panel>}

      {rankQuery.data && (
        <Panel className="overflow-hidden">
          <div className="hidden overflow-x-auto scroll-thin md:block">
            <table className="data-table">
              <thead>
                <tr>
                  <th className="w-8"></th>
                  {visible.includes("rank") && <th>#</th>}
                  <th>Designation</th>
                  {visible.includes("score") && <th>Score</th>}
                  {visible.includes("dv") && <th>Δv km/s</th>}
                  {visible.includes("duration") && <th>Duration d</th>}
                  {visible.includes("diameter") && <th>Diameter km</th>}
                  {visible.includes("occ") && <th>OCC</th>}
                  {visible.includes("robustness") && <th>Top-1</th>}
                  {visible.includes("pareto") && <th>Pareto</th>}
                  {visible.includes("quality") && <th>Quality</th>}
                </tr>
              </thead>
              <tbody>
                {pageRows.map((candidate) => (
                  <tr key={candidate.id} className="cursor-pointer" onClick={() => navigate(`/asteroids/${candidate.id}`)}>
                    <td onClick={(event) => event.stopPropagation()}>
                      <input
                        type="checkbox"
                        checked={compareIds.includes(candidate.id)}
                        onChange={() => toggleCompare(candidate.id)}
                        aria-label={`Add ${candidate.des} to comparison`}
                      />
                    </td>
                    {visible.includes("rank") && <td className="metric">{candidate.rank}</td>}
                    <td>
                      <div className="text-[12.5px] font-medium">{shortName(candidate)}</div>
                      {shortName(candidate) !== candidate.des && (
                        <div className="metric text-[10px]" style={{ color: "var(--faint)" }}>{candidate.des}</div>
                      )}
                    </td>
                    {visible.includes("score") && (
                      <td className="metric font-semibold" style={{ color: scoreColor(candidate.score) }}>{fmt(candidate.score, 4)}</td>
                    )}
                    {visible.includes("dv") && <td className="metric">{fmt(candidate.min_dv_km_s, 3)}</td>}
                    {visible.includes("duration") && <td className="metric">{fmt(candidate.min_dv_duration_days, 0)}</td>}
                    {visible.includes("diameter") && (
                      <td className="metric">
                        {fmt(candidate.diameter_km, 4)}
                        {candidate.diameter_source !== "sbdb_published" && (
                          <span className="ml-1 text-[9px] uppercase" style={{ color: "var(--warning)" }}>est</span>
                        )}
                      </td>
                    )}
                    {visible.includes("occ") && <td className="metric">{candidate.occ ?? "—"}</td>}
                    {visible.includes("robustness") && (
                      <td className="metric">{robustness[candidate.id] !== undefined ? pct(robustness[candidate.id], 1) : "—"}</td>
                    )}
                    {visible.includes("pareto") && (
                      <td>{candidate.pareto ? <Badge tone="good">yes</Badge> : <span style={{ color: "var(--faint)" }}>no</span>}</td>
                    )}
                    {visible.includes("quality") && (
                      <td>
                        {candidate.missing_fields.length === 0 ? (
                          <Badge tone="good">complete</Badge>
                        ) : (
                          <Badge tone="warn">{candidate.completeness.toFixed(2)}</Badge>
                        )}
                      </td>
                    )}
                  </tr>
                ))}
                {!pageRows.length && (
                  <tr><td colSpan={10} className="py-10 text-center text-xs" style={{ color: "var(--muted)" }}>No candidate matches these filters.</td></tr>
                )}
              </tbody>
            </table>
          </div>

          {/* Mobile cards */}
          <div className="divide-y md:hidden" style={{ borderColor: "var(--border)" }}>
            {pageRows.map((candidate) => (
              <div key={candidate.id} className="p-4" onClick={() => navigate(`/asteroids/${candidate.id}`)}>
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="text-sm font-medium">{shortName(candidate)}</div>
                    {shortName(candidate) !== candidate.des && (
                      <div className="metric text-[10px]" style={{ color: "var(--faint)" }}>{candidate.des}</div>
                    )}
                  </div>
                  <div className="text-right">
                    <div className="metric text-sm font-semibold" style={{ color: scoreColor(candidate.score) }}>{fmt(candidate.score, 4)}</div>
                    <div className="metric text-[10px]" style={{ color: "var(--faint)" }}>rank {candidate.rank}</div>
                  </div>
                </div>
                <div className="mt-2 grid grid-cols-3 gap-2 text-[10px]">
                  <div><span className="label block">Δv</span><span className="metric">{fmt(candidate.min_dv_km_s, 3)} km/s</span></div>
                  <div><span className="label block">Duration</span><span className="metric">{fmt(candidate.min_dv_duration_days, 0)} d</span></div>
                  <div><span className="label block">Diameter</span><span className="metric">{fmt(candidate.diameter_km, 4)} km</span></div>
                </div>
                <div className="mt-2 flex items-center gap-2">
                  {candidate.pareto && <Badge tone="good">Pareto</Badge>}
                  <Badge tone={candidate.missing_fields.length ? "warn" : "good"}>{candidate.missing_fields.length ? "partial data" : "complete"}</Badge>
                  <label className="ml-auto flex items-center gap-1 text-[10px]" style={{ color: "var(--muted)" }} onClick={(e) => e.stopPropagation()}>
                    <input type="checkbox" checked={compareIds.includes(candidate.id)} onChange={() => toggleCompare(candidate.id)} />
                    compare
                  </label>
                </div>
              </div>
            ))}
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 border-t px-4 py-3" style={{ borderColor: "var(--border)" }}>
            <div className="text-[11px]" style={{ color: "var(--muted)" }}>
              Page {current} of {pages} · {candidates.length} candidates
            </div>
            <div className="flex items-center gap-2">
              <select className="input !w-auto !py-1 !text-xs" value={pageSize} onChange={(event) => { setPageSize(Number(event.target.value)); setPage(1); }}>
                {[10, 25, 50, 100].map((size) => <option key={size} value={size}>{size} / page</option>)}
              </select>
              <button className="btn !py-1 !text-xs" onClick={() => setPage(Math.max(1, current - 1))} disabled={current <= 1}>Previous</button>
              <button className="btn !py-1 !text-xs" onClick={() => setPage(Math.min(pages, current + 1))} disabled={current >= pages}>Next</button>
            </div>
          </div>
        </Panel>
      )}

      <Modal open={filtersOpen} onClose={() => setFiltersOpen(false)} title="Filter the candidate population">
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Minimum delta-v (km/s)">
            <input className="input" type="number" min={0} step={0.1} value={minDv} onChange={(e) => { setMinDv(e.target.value); setPage(1); }} />
          </Field>
          <Field label="Maximum delta-v (km/s)">
            <input className="input" type="number" min={0} step={0.1} value={maxDv} onChange={(e) => { setMaxDv(e.target.value); setPage(1); }} />
          </Field>
          <Field label="Minimum diameter (km)">
            <input className="input" type="number" min={0} step={0.001} value={minDiameter} onChange={(e) => { setMinDiameter(e.target.value); setPage(1); }} />
          </Field>
          <Field label="Maximum orbit condition code">
            <input className="input" type="number" min={0} max={9} value={occMax} onChange={(e) => { setOccMax(e.target.value); setPage(1); }} />
          </Field>
          <Field label="Data completeness">
            <select className="input" value={quality} onChange={(e) => { setQuality(e.target.value); setPage(1); }}>
              <option value="any">Any completeness</option>
              <option value="complete">Complete only</option>
              <option value="partial">Partially complete only</option>
            </select>
          </Field>
          <Field label="SBDB matching">
            <label className="input flex items-center gap-2">
              <input type="checkbox" checked={matchedOnly} onChange={(e) => { setMatchedOnly(e.target.checked); setPage(1); }} />
              Matched to an SBDB record
            </label>
          </Field>
        </div>
        <div className="mt-4"><Note tone="info">Filters are applied by the backend before normalisation, so scores are recomputed within the filtered population.</Note></div>
        <div className="mt-4 flex justify-between">
          <button className="btn" onClick={() => { setMinDv(""); setMaxDv(""); setMinDiameter(""); setOccMax(""); setMatchedOnly(false); setQuality("any"); }}>Clear</button>
          <button className="btn btn-primary" onClick={() => setFiltersOpen(false)}>Apply</button>
        </div>
      </Modal>

      <Modal open={columnsOpen} onClose={() => setColumnsOpen(false)} title="Visible columns">
        <div className="space-y-2">
          {COLUMNS.map((column) => (
            <label key={column.key} className="flex items-center justify-between rounded-xl border px-3 py-2 text-sm" style={{ borderColor: "var(--border)" }}>
              {column.label}
              <input
                type="checkbox"
                checked={visible.includes(column.key)}
                onChange={() => setVisible((current) => current.includes(column.key) ? current.filter((c) => c !== column.key) : [...current, column.key])}
              />
            </label>
          ))}
        </div>
      </Modal>

      <div className="mt-4"><Note tone="info">Click any candidate to open its full profile. Selected candidates are kept for the comparison workspace (maximum six).</Note></div>
    </>
  );
}
