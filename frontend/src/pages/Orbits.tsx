import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Orbit, Plus, RotateCcw, Search, X } from "lucide-react";
import { catalogApi, NeoRow, groupTone } from "../lib/catalog";
import { Badge, EmptyState, ErrorBox, Note, Panel, PanelHeader, PageHeader, Spinner } from "../components/ui";

const COLORS = ["#22D3EE", "#B46CFF", "#FFBE55", "#B9F34A", "#FF7A93", "#63B3ED"];
const MAX_ORBITS = 6;

function fmt(value: number | null | undefined, digits = 3): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return value.toFixed(digits);
}

const DEG = Math.PI / 180;

/**
 * Position in the ecliptic plane for true anomaly nu.
 *
 * The ellipse is built in its own orbital plane, turned by the argument of
 * perihelion ω, tilted by the inclination i about the node line, then turned by
 * the longitude of the ascending node Ω. The result is a top-down view of the
 * ecliptic plane, so the node and perihelion directions are real.
 */
function eclipticPoint(
  a: number, e: number, iDeg: number, omDeg: number, wDeg: number, nu: number,
): { x: number; y: number } {
  const r = (a * (1 - e * e)) / (1 + e * Math.cos(nu));
  const px = r * Math.cos(nu);
  const py = r * Math.sin(nu);
  const w = wDeg * DEG;
  const om = omDeg * DEG;
  const i = iDeg * DEG;
  // Turn inside the orbital plane so perihelion points along ω from the node.
  const x1 = px * Math.cos(w) - py * Math.sin(w);
  const y1 = px * Math.sin(w) + py * Math.cos(w);
  // Tilt about the node line, then turn the node to Ω. Drop z: top-down view.
  const y2 = y1 * Math.cos(i);
  return {
    x: x1 * Math.cos(om) - y2 * Math.sin(om),
    y: x1 * Math.sin(om) + y2 * Math.cos(om),
  };
}

function orbitPath(
  a: number, e: number, iDeg: number, omDeg: number, wDeg: number, scale: number, center: number,
): string {
  const segments = 320;
  const parts: string[] = [];
  for (let step = 0; step <= segments; step += 1) {
    const nu = (step / segments) * 2 * Math.PI;
    const point = eclipticPoint(a, e, iDeg, omDeg, wDeg, nu);
    const cx = center + point.x * scale;
    const cy = center - point.y * scale;
    parts.push(`${step === 0 ? "M" : "L"}${cx.toFixed(2)},${cy.toFixed(2)}`);
  }
  return parts.join(" ");
}

export default function Orbits() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [term, setTerm] = useState("");
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState<NeoRow[]>([]);
  const [showEarth, setShowEarth] = useState(true);
  const [showApsides, setShowApsides] = useState(false);
  const [showLabels, setShowLabels] = useState(true);

  const preloadIds = useMemo(() => {
    const ids = (searchParams.get("objects") || "")
      .split(",")
      .map((id) => id.trim())
      .filter(Boolean);
    return [...new Set(ids)].slice(0, MAX_ORBITS);
  }, [searchParams]);

  const preloadQuery = useQuery({
    queryKey: ["orbit-preload", preloadIds.join(",")],
    queryFn: async () => {
      const details = await Promise.all(preloadIds.map((id) => catalogApi.object(id)));
      return details.map((detail) => detail.object);
    },
    enabled: preloadIds.length > 0,
    retry: false,
  });

  useEffect(() => {
    if (preloadQuery.data) setSelected(preloadQuery.data);
  }, [preloadQuery.data]);

  const searchQuery = useQuery({
    queryKey: ["orbit-search", search],
    queryFn: () => catalogApi.list({ search, page_size: 12, sort: "a_au", order: "asc" }),
    enabled: search.trim().length >= 2,
  });

  const add = (row: NeoRow) => {
    setSelected((current) => {
      if (current.some((item) => item.spkid === row.spkid)) return current;
      if (current.length >= MAX_ORBITS) return current;
      return [...current, row];
    });
  };

  const reset = () => {
    setShowEarth(true);
    setShowApsides(false);
    setShowLabels(true);
  };

  const clearAll = () => {
    setSelected([]);
    if (searchParams.has("objects")) {
      const next = new URLSearchParams(searchParams);
      next.delete("objects");
      setSearchParams(next, { replace: true });
    }
  };

  const geometry = useMemo(() => {
    const size = 720;
    const center = size / 2;
    const valid = selected.filter((row) => row.a_au && row.e !== null && row.e >= 0 && row.e < 1);
    if (!valid.length) return null;
    const extent = Math.max(1.25, ...valid.map((row) => (row.a_au as number) * (1 + (row.e as number))));
    const scale = (size / 2 - 52) / extent;
    return { size, center, scale, valid };
  }, [selected]);

  return (
    <>
      <PageHeader
        eyebrow="Workspace 03 · Orbital workspace"
        title="Multi-orbit comparison"
        description={
          <>
            Overlay up to six near-Earth orbits, drawn from the osculating elements in the catalogue
            snapshot. This is a static geometric drawing at the reported epoch. It is not a simulation,
            not a propagated trajectory and not a prediction of approach.
          </>
        }
        actions={<Link to="/catalog" className="btn">Catalogue</Link>}
      />

      <Note tone="warn">
        <strong>Not a simulation.</strong> Each curve is the ellipse implied by semi-major axis,
        eccentricity, inclination, the longitude of the ascending node Ω and the argument of
        perihelion ω. The view looks down on the ecliptic plane, so the node and perihelion
        directions are real and the curves keep their true relative orientation. Crossing curves do
        not mean the objects meet: height above the ecliptic and each object&rsquo;s position along
        its orbit are not shown.
      </Note>

      {preloadQuery.isError && <div className="mt-4"><ErrorBox error={preloadQuery.error} /></div>}

      <Panel className="mt-4">
        <div className="flex flex-wrap items-end gap-3 p-4">
          <div className="min-w-[260px] flex-1">
            <label className="label mb-1.5 block" htmlFor="orbit-search">Add an object</label>
            <div className="relative">
              <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2" style={{ color: "var(--faint)" }} />
              <input
                id="orbit-search"
                className="input !pl-9"
                value={term}
                placeholder="e.g. 99942, Eros, 2000 SG344"
                onChange={(event) => setTerm(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter") setSearch(term.trim());
                }}
              />
            </div>
          </div>
          <button className="btn btn-primary" onClick={() => setSearch(term.trim())}>Search</button>
          <button className="btn" onClick={clearAll} disabled={!selected.length}>
            <RotateCcw size={15} /> Clear all
          </button>
        </div>

        {searchQuery.isError && <div className="px-4 pb-4"><ErrorBox error={searchQuery.error} /></div>}

        {search.trim().length >= 2 && (
          <div className="border-t" style={{ borderColor: "var(--border)" }}>
            {searchQuery.isLoading ? (
              <Spinner label="Searching the catalogue…" />
            ) : (searchQuery.data?.objects || []).length === 0 ? (
              <div className="px-4 py-3 text-[11px]" style={{ color: "var(--muted)" }}>No object matches that search.</div>
            ) : (
              <ul className="divide-y" style={{ borderColor: "var(--border)" }}>
                {searchQuery.data!.objects.map((row) => {
                  const already = selected.some((item) => item.spkid === row.spkid);
                  return (
                    <li key={row.spkid} className="flex flex-wrap items-center justify-between gap-2 px-4 py-2">
                      <div className="min-w-0">
                        <span className="text-[12px]">{row.full_name}</span>
                        <span className="ml-2 metric text-[10px]" style={{ color: "var(--faint)" }}>
                          a {fmt(row.a_au)} AU · e {fmt(row.e, 3)} · i {fmt(row.i_deg, 1)}°
                        </span>
                      </div>
                      <button
                        className="btn !py-1 !text-[11px]"
                        onClick={() => add(row)}
                        disabled={already || selected.length >= MAX_ORBITS}
                      >
                        <Plus size={13} /> {already ? "Added" : "Add to view"}
                      </button>
                    </li>
                  );
                })}
              </ul>
            )}
          </div>
        )}
      </Panel>

      <div className="mt-4 grid gap-4 xl:grid-cols-[1.3fr_1fr]">
        <Panel className="overflow-hidden">
          <PanelHeader
            title="Orbit overlay"
            subtitle={
              geometry
                ? `${geometry.valid.length} orbit${geometry.valid.length === 1 ? "" : "s"} · scale covers up to ${Math.max(...geometry.valid.map((row) => (row.a_au as number) * (1 + (row.e as number)))).toFixed(2)} AU`
                : "Add an object to draw its orbit"
            }
            icon={<Orbit size={15} />}
            actions={
              <div className="flex flex-wrap gap-1.5">
                <button className="btn !py-1 !text-[11px]" onClick={() => setShowEarth((value) => !value)}>
                  {showEarth ? "Hide" : "Show"} Earth
                </button>
                <button className="btn !py-1 !text-[11px]" onClick={() => setShowApsides((value) => !value)}>
                  {showApsides ? "Hide" : "Show"} apsides
                </button>
                <button className="btn !py-1 !text-[11px]" onClick={() => setShowLabels((value) => !value)}>
                  {showLabels ? "Hide" : "Show"} labels
                </button>
                <button className="btn !py-1 !text-[11px]" onClick={reset} title="Restore the default toggles">
                  <RotateCcw size={12} /> Reset view
                </button>
              </div>
            }
          />
          <div className="p-4">
            {!geometry ? (
              <EmptyState
                title="No orbits selected"
                description="Search above and add up to six objects to compare their orbits."
                icon={<Orbit size={20} />}
                compact
              />
            ) : (
              <>
                <svg
                  viewBox={`0 0 ${geometry.size} ${geometry.size}`}
                  className="w-full"
                  style={{ height: "auto" }}
                  role="img"
                  aria-label={`Orbits of ${geometry.valid.map((row) => row.full_name).join(", ")} around the Sun, with Earth's orbit for scale`}
                >
                  <circle cx={geometry.center} cy={geometry.center} r={geometry.size / 2 - 6}
                          fill="none" stroke="var(--border)" strokeDasharray="2 6" strokeWidth="0.6" />
                  {showEarth && (
                    <>
                      <circle cx={geometry.center} cy={geometry.center} r={geometry.scale}
                              fill="none" stroke="var(--accent-3)" strokeWidth="1" strokeDasharray="5 5" opacity="0.7" />
                      <text x={geometry.center + geometry.scale + 4} y={geometry.center - 6}
                            fontSize="9" fill="var(--accent-3)">Earth (1 AU)</text>
                    </>
                  )}
                  {geometry.valid.map((row, index) => {
                    const color = COLORS[index % COLORS.length];
                    const a = row.a_au as number;
                    const e = row.e as number;
                    const iDeg = row.i_deg ?? 0;
                    const omDeg = row.om_deg ?? 0;
                    const wDeg = row.w_deg ?? 0;
                    const peri = eclipticPoint(a, e, iDeg, omDeg, wDeg, 0);
                    const aphe = eclipticPoint(a, e, iDeg, omDeg, wDeg, Math.PI);
                    return (
                      <g key={row.spkid}>
                        <path d={orbitPath(a, e, iDeg, omDeg, wDeg, geometry.scale, geometry.center)}
                              fill="none" stroke={color} strokeWidth="1.7" opacity="0.9" />
                        {showApsides && (
                          <>
                            <circle cx={geometry.center + peri.x * geometry.scale}
                                    cy={geometry.center - peri.y * geometry.scale} r="2.5" fill={color} />
                            <circle cx={geometry.center + aphe.x * geometry.scale}
                                    cy={geometry.center - aphe.y * geometry.scale} r="2.5" fill={color} />
                          </>
                        )}
                      </g>
                    );
                  })}
                  {showLabels && (
                    <g>
                      {geometry.valid.map((row, index) => {
                        const color = COLORS[index % COLORS.length];
                        const label = row.full_name.length > 24 ? `${row.full_name.slice(0, 23)}…` : row.full_name;
                        return (
                          <g key={`legend-${row.spkid}`}>
                            <line x1={12} y1={18 + index * 14} x2={30} y2={18 + index * 14}
                                  stroke={color} strokeWidth={2} />
                            <text x={36} y={22 + index * 14} fontSize={10} fill={color}>{label}</text>
                          </g>
                        );
                      })}
                    </g>
                  )}
                  <circle cx={geometry.center} cy={geometry.center} r="5" fill="var(--warning)" />
                  <text x={geometry.center + 9} y={geometry.center + 14} fontSize="9" fill="var(--warning)">Sun</text>
                </svg>
                <div className="mt-3 flex flex-wrap gap-2">
                  {geometry.valid.map((row, index) => (
                    <span key={row.spkid} className="chip" style={{ borderColor: COLORS[index % COLORS.length] }}>
                      <span className="inline-block h-2 w-2 rounded-full" style={{ background: COLORS[index % COLORS.length] }} />
                      {row.full_name}
                      <button
                        className="ml-1"
                        aria-label={`Remove ${row.full_name}`}
                        onClick={() => setSelected((current) => current.filter((item) => item.spkid !== row.spkid))}
                      >
                        <X size={11} />
                      </button>
                    </span>
                  ))}
                </div>
                <p className="mt-3 text-[10px] leading-relaxed" style={{ color: "var(--muted)" }}>
                  <strong>Not a simulation.</strong> Static drawing of the osculating elements at the
                  epoch reported by JPL, seen from above the ecliptic plane. The node Ω and perihelion
                  ω angles set each curve&rsquo;s direction. An object with no published Ω or ω is
                  drawn with 0°. Not a propagation, not an ephemeris, and not an impact or
                  close-approach assessment.
                </p>
              </>
            )}
          </div>
        </Panel>

        <Panel className="overflow-hidden">
          <PanelHeader title="Orbital elements" subtitle="Published by JPL; epoch-dependent" />
          {selected.length === 0 ? (
            <div className="p-4 text-[11px]" style={{ color: "var(--muted)" }}>
              The comparison table appears here once objects are added.
            </div>
          ) : (
            <div className="overflow-x-auto scroll-thin">
              <table className="data-table">
                <thead>
                  <tr><th>Object</th><th>Group</th><th>a (AU)</th><th>e</th><th>i (°)</th><th>Ω (°)</th><th>ω (°)</th><th>q (AU)</th><th>Q (AU)</th><th>P (yr)</th></tr>
                </thead>
                <tbody>
                  {selected.map((row) => (
                    <tr key={row.spkid}>
                      <td>
                        <Link to={`/catalog/${row.spkid}`} className="text-[12px]">{row.full_name}</Link>
                      </td>
                      <td><Badge tone={groupTone(row.orbit_group)}>{row.orbit_group}</Badge></td>
                      <td className="metric">{fmt(row.a_au)}</td>
                      <td className="metric">{fmt(row.e, 4)}</td>
                      <td className="metric">{fmt(row.i_deg, 2)}</td>
                      <td className="metric">{fmt(row.om_deg, 1)}</td>
                      <td className="metric">{fmt(row.w_deg, 1)}</td>
                      <td className="metric">{fmt(row.q_au)}</td>
                      <td className="metric">{fmt(row.ad_au)}</td>
                      <td className="metric">{fmt(row.period_years, 2)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Panel>
      </div>
    </>
  );
}
