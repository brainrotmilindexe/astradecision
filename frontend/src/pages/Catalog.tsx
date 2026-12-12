import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, Check, Download, Orbit, RefreshCw, Search, SlidersHorizontal, X } from "lucide-react";
import { catalogApi, CatalogFilters, NeoRow, groupTone, Histogram } from "../lib/catalog";
import { Badge, EmptyState, ErrorBox, Field, Modal, Note, Panel, PanelHeader, PageHeader, Spinner, Stat } from "../components/ui";

const GROUP_ORDER = ["Apollo", "Amor", "Aten", "Atira"];
const PAGE_SIZES = [25, 50, 100, 200];

function fmt(value: number | null | undefined, digits = 3): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return value.toFixed(digits);
}

function HistogramChart({ title, unit, histogram, color }: { title: string; unit: string; histogram: Histogram; color: string }) {
  const max = Math.max(1, ...histogram.counts);
  const width = 300;
  const height = 96;
  const barWidth = width / histogram.counts.length;
  return (
    <div>
      <div className="label mb-1">{title}</div>
      <svg viewBox={`0 0 ${width} ${height}`} style={{ width: "100%", height: 96 }} role="img"
           aria-label={`${title} distribution, ${histogram.counts.reduce((a, b) => a + b, 0)} objects`}>
        {histogram.counts.map((count, index) => {
          const barHeight = (count / max) * (height - 20);
          return (
            <rect key={index} x={index * barWidth + 1} y={height - 16 - barHeight}
                  width={Math.max(1, barWidth - 2)} height={barHeight} fill={color} opacity={0.72}>
              <title>{`${histogram.edges[index]}–${histogram.edges[index + 1]} ${unit}: ${count.toLocaleString()}`}</title>
            </rect>
          );
        })}
        {histogram.edges.map((edge, index) => (
          index % Math.ceil(histogram.edges.length / 4) === 0 ? (
            <text key={edge} x={index * barWidth} y={height - 3} fontSize="8" fill="var(--muted)">{edge}</text>
          ) : null
        ))}
      </svg>
      <div className="text-[9px]" style={{ color: "var(--faint)" }}>
        {unit}
        {histogram.overflow ? ` · ${histogram.overflow} beyond ${histogram.edges[histogram.edges.length - 1]}` : ""}
      </div>
    </div>
  );
}

export default function Catalog() {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const [searchInput, setSearchInput] = useState(searchParams.get("search") || "");
  const [search, setSearch] = useState(searchParams.get("search") || "");
  const [group, setGroup] = useState(searchParams.get("group") || "all");
  const [sort, setSort] = useState("a_au");
  const [order, setOrder] = useState<"asc" | "desc">("asc");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(50);
  const [phaOnly, setPhaOnly] = useState(false);
  const [mismatchOnly, setMismatchOnly] = useState(searchParams.get("mismatch") === "1");
  const [hasDiameter, setHasDiameter] = useState<boolean | undefined>(undefined);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [ranges, setRanges] = useState({
    minDiameter: "", maxDiameter: "", minH: "", maxH: "",
    minInclination: "", maxInclination: "", minEccentricity: "", maxEccentricity: "",
    minA: "", maxA: "",
  });
  const [refreshMessage, setRefreshMessage] = useState<string | null>(null);
  const [selected, setSelected] = useState<NeoRow[]>([]);

  const isSelected = (spkid: string) => selected.some((row) => row.spkid === spkid);
  const toggleSelected = (row: NeoRow) => {
    setSelected((current) => {
      if (current.some((item) => item.spkid === row.spkid)) {
        return current.filter((item) => item.spkid !== row.spkid);
      }
      if (current.length >= 6) return current;
      return [...current, row];
    });
  };
  const compareHref = `/orbits?objects=${selected.map((row) => row.spkid).join(",")}`;

  const toNumber = (value: string) => (value.trim() === "" ? undefined : Number(value));

  useEffect(() => {
    const timer = window.setTimeout(() => setSearch(searchInput.trim()), 300);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  useEffect(() => {
    const params = new URLSearchParams();
    if (search) params.set("search", search);
    if (group !== "all") params.set("group", group);
    if (mismatchOnly) params.set("mismatch", "1");
    setSearchParams(params, { replace: true });
    setPage(1);
  }, [search, group, mismatchOnly, setSearchParams]);

  const filters: CatalogFilters = useMemo(() => ({
    search: search || undefined,
    group,
    sort,
    order,
    page,
    page_size: pageSize,
    pha_only: phaOnly || undefined,
    has_diameter: hasDiameter,
    class_mismatch: mismatchOnly || undefined,
    min_diameter: toNumber(ranges.minDiameter),
    max_diameter: toNumber(ranges.maxDiameter),
    min_h: toNumber(ranges.minH),
    max_h: toNumber(ranges.maxH),
    min_inclination: toNumber(ranges.minInclination),
    max_inclination: toNumber(ranges.maxInclination),
    min_eccentricity: toNumber(ranges.minEccentricity),
    max_eccentricity: toNumber(ranges.maxEccentricity),
    min_a: toNumber(ranges.minA),
    max_a: toNumber(ranges.maxA),
  }), [search, group, sort, order, page, pageSize, phaOnly, hasDiameter, mismatchOnly, ranges]);

  const statusQuery = useQuery({ queryKey: ["catalog-status"], queryFn: catalogApi.status });
  const listQuery = useQuery({
    queryKey: ["catalog-list", filters],
    queryFn: () => catalogApi.list(filters),
    enabled: Boolean(statusQuery.data?.has_catalog),
    placeholderData: (previous) => previous,
  });

  const stats = statusQuery.data?.statistics;
  const rows: NeoRow[] = listQuery.data?.objects || [];
  const total = listQuery.data?.total ?? 0;
  const pages = listQuery.data?.pages ?? 1;

  const refresh = async () => {
    setRefreshMessage("Starting a catalogue refresh from JPL…");
    try {
      const result = await catalogApi.refresh();
      setRefreshMessage(
        result.status === "already_running"
          ? "A refresh is already running. Reload this page in a minute."
          : "Refresh started in the background. Reload this page in a minute to see the new snapshot.",
      );
    } catch (error) {
      setRefreshMessage(error instanceof Error ? error.message : "Refresh failed.");
    }
  };

  const activeFilters = Object.entries(filters).filter(([key, value]) =>
    !["sort", "order", "page", "page_size", "group"].includes(key) && value !== undefined && value !== "",
  ).length + (group !== "all" ? 1 : 0);

  if (statusQuery.isError) return <ErrorBox error={statusQuery.error} />;
  if (statusQuery.isLoading) return <Spinner label="Loading catalogue…" />;

  if (!statusQuery.data?.has_catalog) {
    return (
      <>
        <PageHeader
          eyebrow="Workspace 01 · Near-Earth object catalogue"
          title="Asteroid catalogue"
          description="The broad SBDB near-Earth object catalogue is a separate dataset from the NHATS mission-target population."
        />
        <Panel>
          <EmptyState
            title="No catalogue ingested"
            description={statusQuery.data?.message || "No catalogue snapshot exists yet."}
            action={<button className="btn btn-primary" onClick={refresh}><RefreshCw size={15} /> Ingest from JPL</button>}
          />
        </Panel>
      </>
    );
  }

  const catalog = statusQuery.data.catalog!;

  return (
    <>
      <PageHeader
        eyebrow="Workspace 01 · Near-Earth object catalogue"
        title="Asteroid catalogue"
        description={
          <>
            Live NASA/JPL SBDB near-Earth object population. Orbital groups are derived from the
            elements and checked against the published class. This catalogue contains no mission
            accessibility values and is never mixed with the NHATS research population.
          </>
        }
        actions={
          <>
            <a className="btn" href={catalogApi.exportUrl(filters)}><Download size={15} /> Export CSV</a>
            <button className="btn btn-primary" onClick={refresh}><RefreshCw size={15} /> Refresh from JPL</button>
          </>
        }
      />

      {refreshMessage && <div className="mb-4"><Note tone="info">{refreshMessage}</Note></div>}

      <div className="mb-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-6">
        <Stat label="Objects" value={(stats?.object_count ?? catalog.object_count).toLocaleString()} note={`SBDB ${catalog.source_version}`} accent="var(--accent)" />
        <Stat label="Apollo" value={(stats?.by_group.Apollo ?? 0).toLocaleString()} note="a ≥ 1 AU, q ≤ 1.017" accent="var(--accent)" />
        <Stat label="Amor" value={(stats?.by_group.Amor ?? 0).toLocaleString()} note="1.017 < q < 1.3 AU" accent="var(--success)" />
        <Stat label="Aten" value={(stats?.by_group.Aten ?? 0).toLocaleString()} note="a < 1 AU, Q > 0.983" accent="var(--warning)" />
        <Stat label="Atira" value={(stats?.by_group.Atira ?? 0).toLocaleString()} note="Q < 0.983 AU" accent="var(--accent-3)" />
        <Stat label="PHA" value={(stats?.pha_count ?? 0).toLocaleString()} note="JPL flag, not an impact risk" accent="var(--error)" />
      </div>

      <div className="mb-4 grid gap-4 lg:grid-cols-[1.4fr_1fr]">
        <Panel>
          <PanelHeader title="Dataset provenance" subtitle="Every value on this page comes from the snapshot described here." />
          <div className="grid gap-3 p-4 text-[11px] sm:grid-cols-2">
            <div><div className="label">Source</div>{catalog.source} {catalog.source_version}</div>
            <div><div className="label">Endpoint</div><span className="metric break-all text-[10px]">{catalog.endpoint}</span></div>
            <div><div className="label">Retrieved</div>{catalog.created_at ? new Date(catalog.created_at).toLocaleString() : "—"}</div>
            <div><div className="label">Reported / stored</div><span className="metric">{catalog.reported_count?.toLocaleString() ?? "—"} / {catalog.object_count.toLocaleString()}</span></div>
            <div><div className="label">Rejected rows</div><span className="metric">{catalog.rejected_count}</span></div>
            <div><div className="label">Checksum</div><span className="metric text-[10px]">{catalog.checksum?.slice(0, 20)}…</span></div>
          </div>
          <div className="border-t p-4" style={{ borderColor: "var(--border)" }}>
            <div className="mb-2 flex flex-wrap gap-2 text-[10px]" style={{ color: "var(--muted)" }}>
              <Badge tone="info">snapshot {catalog.uid.slice(0, 8)}</Badge>
              <Badge tone="neutral">{catalog.query_params["sb-group"]} query</Badge>
              {stats && (
                <Link to="/catalog/mismatches" title="See the objects and why each one differs">
                  <Badge tone={stats.class_mismatches === 0 ? "good" : "warn"}>
                    {stats.class_mismatches} class/element mismatches
                  </Badge>
                </Link>
              )}
              {stats && <Badge tone="warn">diameter known for {(stats.diameter_coverage * 100).toFixed(1)}%</Badge>}
              {stats && stats.extreme_semimajor_axis > 0 && (
                <Badge tone="warn">{stats.extreme_semimajor_axis} objects with a &gt; 10 AU</Badge>
              )}
            </div>
            <p className="text-[10.5px] leading-relaxed" style={{ color: "var(--muted)" }}>
              Diameter is missing for most objects. A missing value is shown as “—”, never as zero.
              PHA is a JPL classification of size and orbit; it is not an impact prediction.
            </p>
          </div>
        </Panel>

        <Panel>
          <PanelHeader title="Population shape" subtitle="Histograms computed from the stored snapshot." />
          <div className="grid gap-3 p-4 sm:grid-cols-3">
            {stats && <HistogramChart title="Semi-major axis" unit="AU" histogram={stats.histograms.a_au} color="var(--accent)" />}
            {stats && <HistogramChart title="Eccentricity" unit="e" histogram={stats.histograms.e} color="var(--accent-2)" />}
            {stats && <HistogramChart title="Inclination" unit="degrees" histogram={stats.histograms.i_deg} color="var(--accent-3)" />}
          </div>
          {stats && (
            <div className="border-t px-4 py-3 text-[10.5px]" style={{ borderColor: "var(--border)", color: "var(--muted)" }}>
              Median a {fmt(stats.a_au.median, 3)} AU · median e {fmt(stats.e.median, 3)} · median i {fmt(stats.i_deg.median, 2)}° ·
              q {fmt(stats.q_au.min, 3)}–{fmt(stats.q_au.max, 3)} AU
            </div>
          )}
        </Panel>
      </div>

      <Panel className="mb-4">
        <div className="flex flex-wrap items-end gap-3 p-4">
          <div className="min-w-[240px] flex-1">
            <label className="label mb-1.5 block" htmlFor="catalog-search">Search designation, name or SPK-ID</label>
            <div className="relative">
              <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2" style={{ color: "var(--faint)" }} />
              <input
                id="catalog-search"
                className="input !pl-9"
                value={searchInput}
                onChange={(event) => setSearchInput(event.target.value)}
                placeholder="e.g. 99942, Eros, 2000 SG344"
              />
            </div>
          </div>
          <div>
            <label className="label mb-1.5 block" htmlFor="catalog-group">Orbital group</label>
            <select id="catalog-group" className="input !w-auto" value={group} onChange={(event) => setGroup(event.target.value)}>
              <option value="all">All groups</option>
              {GROUP_ORDER.map((name) => <option key={name} value={name}>{name}</option>)}
            </select>
          </div>
          <div>
            <label className="label mb-1.5 block" htmlFor="catalog-sort">Sort</label>
            <select id="catalog-sort" className="input !w-auto" value={sort} onChange={(event) => setSort(event.target.value)}>
              <option value="a_au">Semi-major axis</option>
              <option value="e">Eccentricity</option>
              <option value="i_deg">Inclination</option>
              <option value="q_au">Perihelion distance</option>
              <option value="period_years">Orbital period</option>
              <option value="diameter_km">Diameter</option>
              <option value="h_mag">Absolute magnitude H</option>
              <option value="pdes">Designation</option>
            </select>
          </div>
          <button className="btn" onClick={() => setOrder(order === "asc" ? "desc" : "asc")}>
            {order === "asc" ? "Ascending ↑" : "Descending ↓"}
          </button>
          <button className="btn" onClick={() => setFiltersOpen(true)}>
            <SlidersHorizontal size={15} /> Filters{activeFilters ? ` (${activeFilters})` : ""}
          </button>
          <button
            className={`btn ${mismatchOnly ? "btn-primary" : ""}`}
            aria-pressed={mismatchOnly}
            title="Show only objects whose published JPL class and element-derived group disagree"
            onClick={() => setMismatchOnly((value) => !value)}
          >
            <AlertTriangle size={15} /> Class mismatch only
          </button>
        </div>
        <div className="flex flex-wrap items-center gap-2 border-t px-4 py-2 text-[11px]" style={{ borderColor: "var(--border)", color: "var(--muted)" }}>
          <Orbit size={13} />
          <span><strong className="metric">{total.toLocaleString()}</strong> objects match</span>
          {group !== "all" && <Badge tone={groupTone(group)}>{group}</Badge>}
          {phaOnly && <Badge tone="bad">PHA only</Badge>}
          {mismatchOnly && <Badge tone="warn">class mismatch only</Badge>}
          {search && <Badge tone="info">search: {search}</Badge>}
        </div>
      </Panel>

      {listQuery.isError && <div className="mb-4"><ErrorBox error={listQuery.error} /></div>}

      <Panel className="overflow-hidden">
        {listQuery.isLoading ? (
          <Spinner label="Querying catalogue…" />
        ) : rows.length === 0 ? (
          <EmptyState title="No object matches" description="Relax a filter or clear the search term." />
        ) : (
          <>
            <div className="hidden overflow-x-auto scroll-thin md:block">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Object</th><th>Group</th><th>a (AU)</th><th>e</th><th>i (°)</th>
                    <th>q (AU)</th><th>Q (AU)</th><th>Period (yr)</th><th>H</th><th>Diameter (km)</th><th>PHA</th><th>Orbits</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((row) => (
                    <tr key={row.spkid} className="cursor-pointer" onClick={() => navigate(`/catalog/${row.spkid}`)}>
                      <td>
                        <div className="text-[12.5px] font-medium">{row.full_name}</div>
                        <div className="metric text-[10px]" style={{ color: "var(--faint)" }}>SPK-ID {row.spkid}</div>
                      </td>
                      <td><Badge tone={groupTone(row.orbit_group)}>{row.orbit_group}</Badge></td>
                      <td className="metric">{fmt(row.a_au)}</td>
                      <td className="metric">{fmt(row.e, 4)}</td>
                      <td className="metric">{fmt(row.i_deg, 2)}</td>
                      <td className="metric">{fmt(row.q_au)}</td>
                      <td className="metric">{fmt(row.ad_au)}</td>
                      <td className="metric">{fmt(row.period_years, 2)}</td>
                      <td className="metric">{fmt(row.h_mag, 2)}</td>
                      <td className="metric">
                        {row.diameter_km === null ? "—" : <>{fmt(row.diameter_km, 3)}<span className="ml-1 text-[9px]" style={{ color: "var(--faint)" }}>pub.</span></>}
                      </td>
                      <td>{row.pha ? <Badge tone="bad">PHA</Badge> : <span style={{ color: "var(--faint)" }}>—</span>}</td>
                      <td>
                        <button
                          className={`btn !px-2 !py-1 !text-[10px] ${isSelected(row.spkid) ? "btn-primary" : ""}`}
                          aria-pressed={isSelected(row.spkid)}
                          title={isSelected(row.spkid) ? "Remove from orbit comparison" : "Add to orbit comparison"}
                          onClick={(event) => { event.stopPropagation(); toggleSelected(row); }}
                          disabled={!isSelected(row.spkid) && selected.length >= 6}
                        >
                          {isSelected(row.spkid) ? <><Check size={12} /> Selected</> : <><Orbit size={12} /> Add</>}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="divide-y md:hidden" style={{ borderColor: "var(--border)" }}>
              {rows.map((row) => (
                <div key={row.spkid} className="p-4">
                  <Link to={`/catalog/${row.spkid}`} className="block">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <div className="text-sm font-medium">{row.full_name}</div>
                        <div className="metric text-[10px]" style={{ color: "var(--faint)" }}>SPK-ID {row.spkid}</div>
                      </div>
                      <Badge tone={groupTone(row.orbit_group)}>{row.orbit_group}</Badge>
                    </div>
                    <div className="mt-2 grid grid-cols-3 gap-2 text-[10px]">
                      <div><span className="label block">a</span><span className="metric">{fmt(row.a_au)} AU</span></div>
                      <div><span className="label block">e</span><span className="metric">{fmt(row.e, 3)}</span></div>
                      <div><span className="label block">i</span><span className="metric">{fmt(row.i_deg, 1)}°</span></div>
                    </div>
                  </Link>
                  <button
                    className={`btn mt-3 w-full !py-1.5 !text-[11px] ${isSelected(row.spkid) ? "btn-primary" : ""}`}
                    aria-pressed={isSelected(row.spkid)}
                    onClick={() => toggleSelected(row)}
                    disabled={!isSelected(row.spkid) && selected.length >= 6}
                  >
                    {isSelected(row.spkid) ? <><Check size={13} /> Selected for orbit view</> : <><Orbit size={13} /> Add to orbit view</>}
                  </button>
                </div>
              ))}
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 border-t px-4 py-3" style={{ borderColor: "var(--border)" }}>
              <div className="text-[11px]" style={{ color: "var(--muted)" }}>
                Page {listQuery.data?.page} of {pages} · {total.toLocaleString()} objects
              </div>
              <div className="flex items-center gap-2">
                <select className="input !w-auto !py-1 !text-xs" value={pageSize}
                        onChange={(event) => { setPageSize(Number(event.target.value)); setPage(1); }}>
                  {PAGE_SIZES.map((size) => <option key={size} value={size}>{size} / page</option>)}
                </select>
                <button className="btn !py-1 !text-xs" onClick={() => setPage(Math.max(1, page - 1))} disabled={page <= 1}>Previous</button>
                <button className="btn !py-1 !text-xs" onClick={() => setPage(Math.min(pages, page + 1))} disabled={page >= pages}>Next</button>
              </div>
            </div>
          </>
        )}
      </Panel>

      {selected.length > 0 && (
        <div className="fixed bottom-4 left-1/2 z-40 w-[calc(100%-2rem)] max-w-2xl -translate-x-1/2">
          <div className="panel p-3 shadow-2xl">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="min-w-0 flex-1">
                <div className="label">Orbit comparison · {selected.length} of 6</div>
                <div className="truncate text-[11px]">{selected.map((row) => row.full_name).join(" · ")}</div>
                <div className="text-[9.5px]" style={{ color: "var(--muted)" }}>
                  The orbit view is a static drawing, not a simulation.
                </div>
              </div>
              <div className="flex items-center gap-2">
                <button className="btn !px-2 !py-1 !text-[11px]" onClick={() => setSelected([])} title="Clear orbit selection">
                  <X size={13} /> Clear
                </button>
                {selected.length >= 2 ? (
                  <Link className="btn btn-primary !py-1.5 !text-[11px]" to={compareHref}>
                    <Orbit size={14} /> Compare orbits
                  </Link>
                ) : (
                  <button className="btn !py-1.5 !text-[11px]" disabled>Pick one more</button>
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      <Modal open={filtersOpen} onClose={() => setFiltersOpen(false)} title="Catalogue filters">
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Minimum diameter (km)"><input className="input" type="number" min={0} step={0.01} value={ranges.minDiameter} onChange={(e) => setRanges({ ...ranges, minDiameter: e.target.value })} /></Field>
          <Field label="Maximum diameter (km)"><input className="input" type="number" min={0} step={0.01} value={ranges.maxDiameter} onChange={(e) => setRanges({ ...ranges, maxDiameter: e.target.value })} /></Field>
          <Field label="Minimum absolute magnitude H"><input className="input" type="number" step={0.5} value={ranges.minH} onChange={(e) => setRanges({ ...ranges, minH: e.target.value })} /></Field>
          <Field label="Maximum absolute magnitude H"><input className="input" type="number" step={0.5} value={ranges.maxH} onChange={(e) => setRanges({ ...ranges, maxH: e.target.value })} /></Field>
          <Field label="Minimum inclination (°)"><input className="input" type="number" min={0} max={180} step={1} value={ranges.minInclination} onChange={(e) => setRanges({ ...ranges, minInclination: e.target.value })} /></Field>
          <Field label="Maximum inclination (°)"><input className="input" type="number" min={0} max={180} step={1} value={ranges.maxInclination} onChange={(e) => setRanges({ ...ranges, maxInclination: e.target.value })} /></Field>
          <Field label="Minimum eccentricity"><input className="input" type="number" min={0} max={1} step={0.05} value={ranges.minEccentricity} onChange={(e) => setRanges({ ...ranges, minEccentricity: e.target.value })} /></Field>
          <Field label="Maximum eccentricity"><input className="input" type="number" min={0} max={1} step={0.05} value={ranges.maxEccentricity} onChange={(e) => setRanges({ ...ranges, maxEccentricity: e.target.value })} /></Field>
          <Field label="Minimum semi-major axis (AU)"><input className="input" type="number" min={0} step={0.1} value={ranges.minA} onChange={(e) => setRanges({ ...ranges, minA: e.target.value })} /></Field>
          <Field label="Maximum semi-major axis (AU)"><input className="input" type="number" min={0} step={0.1} value={ranges.maxA} onChange={(e) => setRanges({ ...ranges, maxA: e.target.value })} /></Field>
          <Field label="Potentially hazardous">
            <label className="input flex items-center gap-2">
              <input type="checkbox" checked={phaOnly} onChange={(e) => { setPhaOnly(e.target.checked); setPage(1); }} />
              PHA objects only
            </label>
          </Field>
          <Field label="Class check">
            <label className="input flex items-center gap-2">
              <input type="checkbox" checked={mismatchOnly} onChange={(e) => { setMismatchOnly(e.target.checked); setPage(1); }} />
              Class mismatch only
            </label>
          </Field>
          <Field label="Diameter availability">
            <select className="input" value={hasDiameter === undefined ? "any" : String(hasDiameter)}
                    onChange={(e) => { setHasDiameter(e.target.value === "any" ? undefined : e.target.value === "true"); setPage(1); }}>
              <option value="any">Any</option>
              <option value="true">Has published diameter</option>
              <option value="false">No published diameter</option>
            </select>
          </Field>
        </div>
        <div className="mt-4"><Note tone="info">Filters run on the server over all {catalog.object_count.toLocaleString()} objects, so results and counts are exact, not sampled.</Note></div>
        <div className="mt-4 flex justify-between">
          <button className="btn" onClick={() => { setRanges({ minDiameter: "", maxDiameter: "", minH: "", maxH: "", minInclination: "", maxInclination: "", minEccentricity: "", maxEccentricity: "", minA: "", maxA: "" }); setPhaOnly(false); setMismatchOnly(false); setHasDiameter(undefined); setPage(1); }}>Clear</button>
          <button className="btn btn-primary" onClick={() => setFiltersOpen(false)}>Apply</button>
        </div>
      </Modal>
    </>
  );
}
