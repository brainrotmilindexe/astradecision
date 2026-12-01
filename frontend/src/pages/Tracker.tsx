import { useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from "recharts";
import {
  AlertTriangle,
  ArrowUpRight,
  CalendarRange,
  Crosshair,
  ExternalLink,
  Info,
  Orbit,
  RefreshCw,
  RotateCcw,
  Search,
  ShieldAlert,
  Telescope,
} from "lucide-react";
import { api, type NeoApproach, type TrackerObjectDetail } from "../lib/api";
import {
  AU_KM,
  categoryColor,
  categoryOf,
  distanceLabel,
  formatUtcFromEpoch,
  lunarLabel,
} from "../lib/tracker";
import { fmt, relativeTime, utcDate } from "../lib/format";
import { Badge, EmptyState, ErrorBox, Note, Panel, PanelHeader, PageHeader, Segmented, Spinner, Stat } from "../components/ui";
import { EncounterScene } from "../components/EncounterScene";

type SortKey = "approach" | "distance" | "velocity" | "size" | "name";

function todayIso(): string {
  return new Date().toISOString().slice(0, 10);
}

function addDays(iso: string, days: number): string {
  const date = new Date(`${iso}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}

function spanDays(start: string, end: string): number {
  const a = Date.parse(`${start}T00:00:00Z`);
  const b = Date.parse(`${end}T00:00:00Z`);
  if (!Number.isFinite(a) || !Number.isFinite(b)) return 0;
  return Math.round((b - a) / 86_400_000) + 1;
}

function diameterText(min: number | null, max: number | null): string {
  if (min === null || max === null) return "not published";
  const low = min < 1 ? `${(min * 1000).toFixed(0)} m` : `${min.toFixed(3)} km`;
  const high = max < 1 ? `${(max * 1000).toFixed(0)} m` : `${max.toFixed(3)} km`;
  return `${low} – ${high}`;
}

function numberOrNull(value: string | number | null | undefined): number | null {
  if (typeof value === "number") return Number.isFinite(value) ? value : null;
  if (typeof value === "string" && value.trim() !== "") {
    const parsed = Number(value);
    return Number.isFinite(parsed) ? parsed : null;
  }
  return null;
}

function TrackerDetail({
  approach,
  detail,
  loading,
  error,
}: {
  approach: NeoApproach;
  detail?: TrackerObjectDetail;
  loading: boolean;
  error: unknown;
}) {
  const object = detail?.object;
  const elements = detail?.orbital_data.elements;
  const closeApproaches = detail?.close_approaches || [];
  const detailedApproach = closeApproaches.find((row) => row.epoch_ms === approach.epoch_ms);
  const position = detailedApproach?.position || approach.position;
  return (
    <div className="max-h-[720px] overflow-y-auto scroll-thin p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <div className="font-display text-lg font-semibold">{object?.des || approach.des}</div>
          <div className="metric mt-0.5 text-[10px]" style={{ color: "var(--faint)" }}>
            NeoWs ID {approach.neo_id}
          </div>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {approach.is_pha && <Badge tone="bad">PHA</Badge>}
          {approach.is_sentry && <Badge tone="warn">Sentry watch</Badge>}
          {detail?.cached && <Badge tone="neutral">cached</Badge>}
        </div>
      </div>

      <div className="mt-3 grid grid-cols-2 gap-2 text-[11px]">
        <div className="panel-flat px-3 py-2">
          <div className="label">Closest approach</div>
          <div className="metric mt-1 text-[12px]">{formatUtcFromEpoch(approach.epoch_ms)}</div>
        </div>
        <div className="panel-flat px-3 py-2">
          <div className="label">Miss distance</div>
          <div className="metric mt-1 text-[12px]">{distanceLabel(approach.miss_distance_au)}</div>
          <div className="text-[10px]" style={{ color: "var(--muted)" }}>
            {lunarLabel(approach.miss_distance_lunar)} · measured
          </div>
        </div>
        <div className="panel-flat px-3 py-2">
          <div className="label">Relative velocity</div>
          <div className="metric mt-1 text-[12px]">{fmt(approach.velocity_km_s, 3)} km/s</div>
          <div className="text-[10px]" style={{ color: "var(--muted)" }}>
            {approach.velocity_km_h ? `${Math.round(approach.velocity_km_h).toLocaleString()} km/h` : "—"}
          </div>
        </div>
        <div className="panel-flat px-3 py-2">
          <div className="label">Diameter</div>
          <div className="metric mt-1 text-[12px]">{diameterText(approach.diameter_min_km, approach.diameter_max_km)}</div>
          <div className="text-[10px]" style={{ color: "var(--muted)" }}>
            estimated range · mean {approach.diameter_mean_km ? `${(approach.diameter_mean_km * 1000).toFixed(0)} m` : "—"}
          </div>
        </div>
      </div>

      <div className="mt-2 rounded-xl border px-3 py-2.5" style={{ borderColor: "var(--border)", background: "var(--surface-2)" }}>
        <div className="flex items-center justify-between gap-2">
          <span className="label">Earth-fixed sub-point at closest approach</span>
          {position?.status === "resolved" ? (
            <Badge tone="good">JPL Horizons</Badge>
          ) : position?.status === "pending" ? (
            <Badge tone="info">resolving</Badge>
          ) : (
            <Badge tone="warn">illustrative fallback</Badge>
          )}
        </div>
        {position?.status === "resolved" ? (
          <>
            <div className="metric mt-1 text-[15px] text-[var(--success)]">
              {position.lat_text} · {position.lon_text}
            </div>
            <div className="mt-1 text-[9.5px] leading-relaxed" style={{ color: "var(--muted)" }}>
              Geocentric RA {position.ra_deg?.toFixed(4)}°, Dec {position.dec_deg?.toFixed(4)}° rotated by GMST.{" "}
              {position.accuracy_note}{" "}
              <a className="underline" href={position.source_url} target="_blank" rel="noreferrer">
                JPL Horizons
              </a>
            </div>
          </>
        ) : position?.status === "pending" ? (
          <div className="mt-1 text-[10.5px]" style={{ color: "var(--muted)" }}>
            Resolving this object with JPL Horizons. The 3D marker is currently at an illustrative direction.
          </div>
        ) : (
          <div className="mt-1 text-[10.5px] leading-relaxed" style={{ color: "var(--muted)" }}>
            Horizons could not resolve this object, so the 3D direction is illustrative.{" "}
            {position?.reason ? `Reason: ${position.reason}` : "No position was fabricated."}
          </div>
        )}
      </div>

      {loading && <Spinner label="Retrieving orbital characteristics from NeoWs…" />}
      {Boolean(error) && <div className="mt-3"><ErrorBox error={error} /></div>}

      {detail && (
        <>
          <div className="mt-4">
            <div className="label mb-2">Physical characteristics</div>
            <div className="grid grid-cols-2 gap-x-4 gap-y-1.5 text-[11px]">
              <div className="flex justify-between border-b py-1" style={{ borderColor: "var(--border)" }}>
                <span style={{ color: "var(--muted)" }}>Absolute magnitude H</span>
                <span className="metric">{fmt(object?.absolute_magnitude_h, 2)}</span>
              </div>
              <div className="flex justify-between border-b py-1" style={{ borderColor: "var(--border)" }}>
                <span style={{ color: "var(--muted)" }}>Orbit class</span>
                <span className="metric">{detail.orbital_data.orbit_class_type || "—"}</span>
              </div>
              <div className="flex justify-between border-b py-1" style={{ borderColor: "var(--border)" }}>
                <span style={{ color: "var(--muted)" }}>Orbit uncertainty</span>
                <span className="metric">{fmt(numberOrNull(elements?.orbit_uncertainty), 0)}</span>
              </div>
              <div className="flex justify-between border-b py-1" style={{ borderColor: "var(--border)" }}>
                <span style={{ color: "var(--muted)" }}>Data arc</span>
                <span className="metric">{fmt(numberOrNull(elements?.data_arc_in_days), 0)} d</span>
              </div>
            </div>
            {detail.orbital_data.orbit_class_description && (
              <p className="mt-2 text-[10.5px] leading-relaxed" style={{ color: "var(--muted)" }}>
                {detail.orbital_data.orbit_class_description}
                {detail.orbital_data.orbit_class_range ? ` (${detail.orbital_data.orbit_class_range})` : ""}
              </p>
            )}
          </div>

          <div className="mt-4">
            <div className="label mb-2">Osculating orbital elements</div>
            <div className="grid grid-cols-2 gap-x-4 gap-y-1 text-[11px]">
              {[
                ["Semi-major axis", elements?.semi_major_axis_au, "AU"],
                ["Eccentricity", elements?.eccentricity, ""],
                ["Inclination", elements?.inclination_deg, "°"],
                ["Ascending node", elements?.ascending_node_longitude_deg, "°"],
                ["Perihelion", elements?.perihelion_distance_au, "AU"],
                ["Aphelion", elements?.aphelion_distance_au, "AU"],
                ["Orbital period", elements?.orbital_period_days, "d"],
                ["Mean anomaly", elements?.mean_anomaly_deg, "°"],
              ].map(([label, value, unit]) => (
                <div key={String(label)} className="flex justify-between border-b py-1" style={{ borderColor: "var(--border)" }}>
                  <span style={{ color: "var(--muted)" }}>{label}</span>
                  <span className="metric">
                    {fmt(numberOrNull(value as string | number | null), 4)}{unit ? ` ${unit}` : ""}
                  </span>
                </div>
              ))}
            </div>
            {elements?.orbit_determination_date && (
              <div className="mt-2 text-[10px]" style={{ color: "var(--faint)" }}>
                Elements determined {String(elements.orbit_determination_date)} · epoch{" "}
                {String(elements.epoch_osculation || "—")} · {fmt(numberOrNull(elements?.observations_used), 0)} observations
              </div>
            )}
          </div>

          <div className="mt-4">
            <div className="label mb-2">Close approaches in the NeoWs record</div>
            <div className="max-h-[170px] overflow-auto scroll-thin">
              <table className="data-table">
                <thead>
                  <tr><th>UTC</th><th>Miss</th><th>Velocity</th></tr>
                </thead>
                <tbody>
                  {[...closeApproaches].sort((a, b) => b.epoch_ms - a.epoch_ms).slice(0, 8).map((row) => (
                    <tr key={row.id}>
                      <td className="metric text-[10px]">{formatUtcFromEpoch(row.epoch_ms)}</td>
                      <td className="metric text-[10px]">{lunarLabel(row.miss_distance_lunar)}</td>
                      <td className="metric text-[10px]">{fmt(row.velocity_km_s, 2)} km/s</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="mt-3 flex flex-wrap gap-2">
            {detail.links.jpl && (
              <a className="btn !py-1.5 !text-[11px]" href={detail.links.jpl} target="_blank" rel="noreferrer">
                JPL Small-Body Database <ExternalLink size={12} />
              </a>
            )}
            <a className="btn !py-1.5 !text-[11px]" href={detail.links.cneos} target="_blank" rel="noreferrer">
              CNEOS <ExternalLink size={12} />
            </a>
          </div>
          <div className="mt-2 text-[9.5px] leading-relaxed" style={{ color: "var(--faint)" }}>
            {detail.stale
              ? "Stale cached NeoWs detail"
              : detail.cached
                ? "Cached NeoWs detail"
                : "Fresh NeoWs detail"}{" "}
            retrieved {utcDate(detail.retrieved_at)} ·{" "}
            {detail.source.api_key_mode === "DEMO_KEY" ? "public DEMO_KEY" : "configured API key"}. {detail.disclaimer}
          </div>
        </>
      )}
    </div>
  );
}

function Disclosure({
  title,
  tone,
  children,
}: {
  title: string;
  tone: string;
  children: React.ReactNode;
}) {
  return (
    <div className="rounded-xl border px-3.5 py-3" style={{ borderColor: "var(--border)", background: "var(--surface-2)" }}>
      <div className="mb-2 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider" style={{ color: tone }}>
        <span className="h-1.5 w-1.5 rounded-full" style={{ background: tone }} />
        {title}
      </div>
      <div className="text-[10.5px] leading-relaxed" style={{ color: "var(--muted)" }}>
        {children}
      </div>
    </div>
  );
}

export default function Tracker() {
  const [start, setStart] = useState(() => todayIso());
  const [end, setEnd] = useState(() => addDays(todayIso(), 6));
  const [search, setSearch] = useState("");
  const [phaOnly, setPhaOnly] = useState(false);
  const [minDiameter, setMinDiameter] = useState("");
  const [maxVelocity, setMaxVelocity] = useState("");
  const [maxDistance, setMaxDistance] = useState("");
  const [sort, setSort] = useState<SortKey>("approach");
  const [logScale, setLogScale] = useState(true);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [resetKey, setResetKey] = useState(0);

  const rangeValid = spanDays(start, end) >= 1 && spanDays(start, end) <= 31;

  const feed = useQuery({
    queryKey: ["tracker", "feed", start, end],
    queryFn: () => api.trackerFeed({ start_date: start, end_date: end }),
    enabled: rangeValid,
    staleTime: 5 * 60_000,
    retry: 0,
    // Horizons sub-points resolve in the background; poll until none are pending.
    refetchInterval: (query) => (query.state.data?.position_summary?.pending ? 5000 : false),
  });

  const rows = feed.data?.approaches || [];

  useEffect(() => {
    if (selectedId && !rows.some((row) => row.id === selectedId)) setSelectedId(null);
  }, [rows, selectedId]);

  const filtered = useMemo(() => {
    const term = search.trim().toLowerCase();
    const minD = minDiameter.trim() === "" ? null : Number(minDiameter);
    const maxV = maxVelocity.trim() === "" ? null : Number(maxVelocity);
    const maxAu = maxDistance.trim() === "" ? null : Number(maxDistance);
    const result = rows.filter((row) => {
      if (term && !`${row.name} ${row.des} ${row.neo_id}`.toLowerCase().includes(term)) return false;
      if (phaOnly && !row.is_pha) return false;
      if (minD !== null && Number.isFinite(minD) && (row.diameter_mean_km ?? 0) < minD) return false;
      if (maxV !== null && Number.isFinite(maxV) && maxV > 0 && row.velocity_km_s > maxV) return false;
      if (maxAu !== null && Number.isFinite(maxAu) && maxAu > 0 && row.miss_distance_au > maxAu) return false;
      return true;
    });
    return result.sort((a, b) => {
      if (sort === "distance") return a.miss_distance_au - b.miss_distance_au;
      if (sort === "velocity") return b.velocity_km_s - a.velocity_km_s;
      if (sort === "size") return (b.diameter_mean_km ?? -1) - (a.diameter_mean_km ?? -1);
      if (sort === "name") return a.des.localeCompare(b.des);
      return a.epoch_ms - b.epoch_ms;
    });
  }, [rows, search, phaOnly, minDiameter, maxVelocity, maxDistance, sort]);

  const selected = rows.find((row) => row.id === selectedId) || null;
  const detail = useQuery({
    queryKey: ["tracker", "neo", selected?.neo_id, selected?.epoch_ms],
    queryFn: () => api.trackerObject(selected!.neo_id, selected!.epoch_ms),
    enabled: Boolean(selected?.neo_id),
    staleTime: 10 * 60_000,
    retry: 0,
  });

  const chartData = useMemo(
    () => filtered.filter((row) => row.miss_distance_au > 0),
    [filtered],
  );
  const maxAu = useMemo(
    () => Math.max(...filtered.map((row) => row.miss_distance_au), 0.01),
    [filtered],
  );
  const minAu = useMemo(
    () => Math.min(...chartData.map((row) => row.miss_distance_au), maxAu),
    [chartData, maxAu],
  );

  const setPreset = (days: number) => {
    const from = todayIso();
    setStart(from);
    setEnd(addDays(from, days - 1));
  };

  return (
    <>
      <PageHeader
        eyebrow="Live tracking · NASA NeoWs"
        title="Near-Earth encounter tracker"
        description="Every close approach in the selected window, retrieved live from NASA's Near Earth Object Web Service with its reported distance, velocity and diameter range. PHAs are flagged by orbit classification — never as impact predictions."
        actions={
          <>
            <a className="btn" href="https://cneos.jpl.nasa.gov/" target="_blank" rel="noreferrer">
              <Telescope size={15} /> CNEOS
            </a>
            <button
              className="btn btn-primary"
              onClick={() => feed.refetch()}
              disabled={feed.isFetching || !rangeValid}
            >
              <RefreshCw size={15} className={feed.isFetching ? "animate-spin" : ""} />
              {feed.isFetching ? "Refreshing…" : "Refresh live data"}
            </button>
          </>
        }
      />

      <Panel className="mb-4">
        <div className="grid gap-3 p-4 md:grid-cols-2 xl:grid-cols-[1fr_1fr_1.4fr]">
          <div className="grid grid-cols-2 gap-2">
            <label className="block">
              <span className="label mb-1 block">Start date (UTC)</span>
              <input className="input" type="date" value={start} onChange={(event) => setStart(event.target.value)} />
            </label>
            <label className="block">
              <span className="label mb-1 block">End date (UTC)</span>
              <input className="input" type="date" value={end} onChange={(event) => setEnd(event.target.value)} />
            </label>
            <div className="col-span-2 flex flex-wrap gap-1.5">
              {[7, 14, 30].map((days) => (
                <button key={days} className="chip cursor-pointer" onClick={() => setPreset(days)}>
                  Next {days} days
                </button>
              ))}
              <span className="text-[10px] leading-5" style={{ color: "var(--faint)" }}>
                NeoWs supports 7-day queries; longer ranges are assembled from cached windows.
              </span>
            </div>
          </div>

          <div className="space-y-2">
            <label className="block">
              <span className="label mb-1 block">Search name or designation</span>
              <div className="relative">
                <Search size={14} className="absolute left-2.5 top-1/2 -translate-y-1/2" style={{ color: "var(--faint)" }} />
                <input
                  className="input !pl-8"
                  placeholder="e.g. 2021 GB, Eros, 101955"
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                />
              </div>
            </label>
            <label className="flex min-h-[44px] cursor-pointer items-center gap-3 py-1 text-[12px]" style={{ color: "var(--muted)" }}>
              <input
                type="checkbox"
                className="h-[18px] w-[18px] shrink-0 accent-[var(--accent)]"
                checked={phaOnly}
                onChange={(event) => setPhaOnly(event.target.checked)}
              />
              Potentially Hazardous Asteroids only
            </label>
            <div className="flex flex-wrap gap-2 text-[11px]">
              <label className="flex items-center gap-1.5">
                <span style={{ color: "var(--muted)" }}>Min Ø km</span>
                <input className="input !w-20 !py-1 !text-[11px]" inputMode="decimal" value={minDiameter} onChange={(event) => setMinDiameter(event.target.value)} placeholder="any" />
              </label>
              <label className="flex items-center gap-1.5">
                <span style={{ color: "var(--muted)" }}>Max v km/s</span>
                <input className="input !w-20 !py-1 !text-[11px]" inputMode="decimal" value={maxVelocity} onChange={(event) => setMaxVelocity(event.target.value)} placeholder="any" />
              </label>
              <label className="flex items-center gap-1.5">
                <span style={{ color: "var(--muted)" }}>Max AU</span>
                <input className="input !w-20 !py-1 !text-[11px]" inputMode="decimal" value={maxDistance} onChange={(event) => setMaxDistance(event.target.value)} placeholder="any" />
              </label>
            </div>
          </div>

          <div className="space-y-2">
            <label className="block">
              <span className="label mb-1 block">Sort encounters</span>
              <select className="input" value={sort} onChange={(event) => setSort(event.target.value as SortKey)}>
                <option value="approach">Closest approach time</option>
                <option value="distance">Miss distance (near → far)</option>
                <option value="velocity">Relative velocity (fast → slow)</option>
                <option value="size">Estimated diameter (large → small)</option>
                <option value="name">Designation (A–Z)</option>
              </select>
            </label>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="label">3D distance scale</span>
              <Segmented
                size="sm"
                value={logScale ? "log" : "linear"}
                onChange={(value) => setLogScale(value === "log")}
                options={[
                  { value: "log", label: "Logarithmic" },
                  { value: "linear", label: "Linear" },
                ]}
              />
            </div>
            <button
              className="btn !py-1.5 !text-[11px]"
              onClick={() => {
                setSearch("");
                setPhaOnly(false);
                setMinDiameter("");
                setMaxVelocity("");
                setMaxDistance("");
                setSort("approach");
                setSelectedId(null);
              }}
            >
              <RotateCcw size={12} /> Reset filters
            </button>
          </div>
        </div>

        {!rangeValid && (
          <div className="px-4 pb-4">
            <Note tone="warn">Select a valid window: end date on or after start, at most 31 days.</Note>
          </div>
        )}

        {feed.data && (
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 border-t px-4 py-2.5 text-[10px]" style={{ borderColor: "var(--border)", color: "var(--faint)" }}>
            <span className="inline-flex items-center gap-1">
              <span className="h-1.5 w-1.5 rounded-full" style={{ background: feed.data.stale ? "var(--warning)" : "var(--success)" }} />
              {feed.data.stale ? "Stale cached window" : feed.data.cached ? "Cached NeoWs response" : "Live NeoWs response"}
            </span>
            <span>{feed.data.source.name}</span>
            <span>· updated {utcDate(feed.data.last_updated)} ({relativeTime(feed.data.last_updated)})</span>
            <span>· {feed.data.window.api_windows} API {feed.data.window.api_windows === 1 ? "window" : "windows"}</span>
            {feed.data.completeness && (
              <span className={feed.data.completeness.complete ? "text-[var(--success)]" : "text-[var(--warning)]"}>
                · {feed.data.completeness.normalised_approaches}/{feed.data.completeness.raw_approaches} raw
                approaches retained
                {feed.data.completeness.complete ? " (complete)" : " (not complete)"}
              </span>
            )}
            <span>· key: {feed.data.source.api_key_mode}</span>
            <span>
              · windows {feed.data.coverage.api_windows - feed.data.coverage.failed_windows}/
              {feed.data.coverage.api_windows} available
              {feed.data.coverage.stale_windows ? ` · ${feed.data.coverage.stale_windows} stale cache` : ""}
            </span>
            <span>· positions {feed.data.position_summary.resolved}/{feed.data.position_summary.total} Horizons
              {feed.data.position_summary.pending ? ` (${feed.data.position_summary.pending} resolving)` : ""}
              {feed.data.position_summary.unavailable ? ` (${feed.data.position_summary.unavailable} fallback)` : ""}
            </span>
            {feed.data.warnings.length > 0 && (
              <span className="text-[var(--warning)]">· {feed.data.warnings.length} warning(s)</span>
            )}
          </div>
        )}
      </Panel>

      {feed.isError && (
        <div className="mb-4">
          <ErrorBox error={feed.error} />
          <div className="mt-2">
            <Note tone="warn">
              {feed.error.message.toLowerCase().includes("rate limit")
                ? "No cached data was available for this window, so the tracker is empty rather than showing unverified rows."
                : <>The public DEMO_KEY is rate-limited. Wait for the quota window to reset, or set a free{" "}
                  <span className="metric">NASA_API_KEY</span> in the backend environment and restart the API.</>}
            </Note>
          </div>
        </div>
      )}

      {feed.isLoading && <Panel><Spinner label="Retrieving close approaches from NASA NeoWs…" /></Panel>}

      {feed.data && (feed.data.coverage.partial || feed.data.coverage.stale_windows > 0 || !feed.data.completeness.complete) && (
        <div className="mb-4">
          <div
            className="rounded-xl border px-4 py-3 text-[11.5px] leading-relaxed"
            style={{ borderColor: "color-mix(in srgb, var(--warning) 45%, transparent)", background: "color-mix(in srgb, var(--warning) 10%, transparent)", color: "var(--muted)" }}
          >
            <div className="mb-1 flex items-center gap-1.5 font-semibold" style={{ color: "var(--warning)" }}>
              <AlertTriangle size={14} />
              {feed.data.coverage.partial
                ? "Partial data: some dates could not be retrieved"
                : feed.data.coverage.stale_windows > 0
                  ? "Showing cached data: live refresh failed"
                  : "Data check failed: some returned records could not be used"}
            </div>
            {feed.data.coverage.partial && (
              <div>
                {feed.data.coverage.failed_windows} of {feed.data.coverage.api_windows} seven-day window(s)
                could not be loaded:{" "}
                {feed.data.coverage.failed_ranges
                  .map((range) => `${range.start_date} to ${range.end_date}`)
                  .join(", ")}
                . Counts and the table cover only the {feed.data.coverage.api_windows - feed.data.coverage.failed_windows}{" "}
                available window(s); no rows were invented for the missing dates.{" "}
                {feed.data.coverage.failed_ranges.find((range) => range.error)?.error
                  ? `NASA response: ${feed.data.coverage.failed_ranges.find((range) => range.error)?.error}.`
                  : ""}
              </div>
            )}
            {feed.data.coverage.stale_windows > 0 && (
              <div className={feed.data.coverage.partial ? "mt-1" : ""}>
                {feed.data.coverage.stale_windows} window(s) failed live refresh and are shown from the last
                verified cache. Cached data is older than the live feed; check the "updated" timestamp above.{" "}
                3D marker sub-points may still resolve separately from JPL Horizons.
              </div>
            )}
            {!feed.data.completeness.complete && !feed.data.coverage.partial && (
              <div>
                {feed.data.completeness.raw_approaches} raw records returned,{" "}
                {feed.data.completeness.normalised_approaches} usable after validation,{" "}
                {feed.data.completeness.rejected_records} rejected. No values were substituted.
                {feed.data.completeness.element_count_mismatches.length > 0 && (
                  <div className="mt-1">
                    NASA's reported object count disagreed with the rows returned for{" "}
                    {feed.data.completeness.element_count_mismatches.length} window(s). The response is
                    flagged as incomplete rather than treated as a full population.
                  </div>
                )}
              </div>
            )}
            {feed.data.warnings.length > 0 && (
              <details className="mt-1.5">
                <summary className="cursor-pointer select-none">Technical details</summary>
                <ul className="mt-1 list-disc space-y-0.5 pl-4 text-[10.5px]">
                  {feed.data.warnings.map((warning, index) => (
                    <li key={index}>{warning}</li>
                  ))}
                </ul>
              </details>
            )}
          </div>
        </div>
      )}

      {feed.data && (
        <>
          <div className="mb-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-4 [&>*]:min-w-0">
            <Stat label="Encounters in window" value={fmt(feed.data.counts.approaches, 0)} note={`${feed.data.counts.unique_objects} unique objects · ${feed.data.window.days} days`} accent="var(--accent)" />
            <Stat label="Potentially hazardous" value={fmt(feed.data.counts.pha_objects, 0)} note="Orbit classification, not impact risk" accent="var(--error)" />
            <Stat label="Closest approach" value={feed.data.extremes.closest ? `${feed.data.extremes.closest.miss_distance_au.toFixed(4)} AU` : "—"} note={feed.data.extremes.closest ? `${feed.data.extremes.closest.des} · ${lunarLabel(feed.data.extremes.closest.miss_distance_lunar)}` : "No approaches"} accent="var(--accent-3)" />
            <Stat label="Fastest encounter" value={feed.data.extremes.fastest ? `${fmt(feed.data.extremes.fastest.velocity_km_s, 1)} km/s` : "—"} note={feed.data.extremes.fastest?.des || "No approaches"} accent="var(--warning)" />
          </div>

          <div className="grid gap-4 xl:grid-cols-[1.55fr_1fr] [&>*]:min-w-0">
            <div className="space-y-4">
              <Panel className="overflow-hidden">
                <PanelHeader
                  title="Earth encounter geometry"
                  subtitle="Resolved markers sit above JPL Horizons Earth-fixed sub-points; unresolved objects use clearly labelled illustrative directions."
                  icon={<Orbit size={15} />}
                  actions={
                    <>
                      <Segmented
                        size="sm"
                        value={logScale ? "log" : "linear"}
                        onChange={(value) => setLogScale(value === "log")}
                        options={[{ value: "log", label: "Log" }, { value: "linear", label: "Linear" }]}
                      />
                      <button className="btn !px-2 !py-1" onClick={() => setResetKey((key) => key + 1)} title="Reset camera">
                        <RotateCcw size={13} />
                      </button>
                    </>
                  }
                />
                <EncounterScene
                  items={filtered}
                  selectedId={selectedId}
                  onSelect={(item) => setSelectedId(item.id)}
                  logScale={logScale}
                  height={500}
                  resetKey={resetKey}
                />
              </Panel>

              <Panel>
                <PanelHeader
                  title="Miss distance vs relative velocity"
                  subtitle={`Filtered encounters (${chartData.length}). Horizontal axis: miss distance in AU, logarithmic (the same scale toggle is available in the 3D view). Vertical axis: relative velocity in km/s. Marker size follows estimated diameter.`}
                  icon={<Crosshair size={15} />}
                />
                <div className="h-[300px] p-3">
                  {chartData.length ? (
                    <ResponsiveContainer width="100%" height="100%">
                      <ScatterChart margin={{ top: 8, right: 16, bottom: 8, left: 0 }}>
                        <CartesianGrid strokeDasharray="2 4" />
                        <XAxis
                          type="number"
                          dataKey="miss_distance_au"
                          scale="log"
                          domain={[Math.max(minAu * 0.8, 0.00001), maxAu * 1.2]}
                          tickFormatter={(value) => {
                            const distance = Number(value);
                            return distance >= 1 ? distance.toFixed(1) : distance >= 0.1 ? distance.toFixed(2) : distance.toFixed(3);
                          }}
                          tick={{ fill: "var(--faint)", fontSize: 9 }}
                          stroke="var(--grid)"
                          name="Miss distance (AU)"
                        />
                        <YAxis
                          type="number"
                          dataKey="velocity_km_s"
                          width={44}
                          tickFormatter={(value) => String(Math.round(Number(value)))}
                          tick={{ fill: "var(--faint)", fontSize: 9 }}
                          stroke="var(--grid)"
                          name="Velocity (km/s)"
                        />
                        <ZAxis type="number" dataKey="diameter_mean_km" range={[25, 180]} />
                        <Tooltip
                          cursor={{ strokeDasharray: "3 3" }}
                          content={({ active, payload }: any) => {
                            if (!active || !payload?.length) return null;
                            const row = payload[0].payload as NeoApproach;
                            return (
                              <div className="panel max-w-[240px] px-3 py-2 text-[10.5px]">
                                <div className="font-semibold">{row.des}</div>
                                <div className="metric mt-1" style={{ color: "var(--muted)" }}>
                                  {row.miss_distance_au.toFixed(4)} AU · {row.velocity_km_s.toFixed(2)} km/s
                                </div>
                              </div>
                            );
                          }}
                        />
                        <Scatter data={chartData} onClick={(point: any) => point?.payload?.id && setSelectedId(point.payload.id)}>
                          {chartData.map((row) => (
                            <Cell key={row.id} fill={categoryColor(categoryOf(row))} />
                          ))}
                        </Scatter>
                      </ScatterChart>
                    </ResponsiveContainer>
                  ) : (
                    <EmptyState title="No encounters match the filters" description="Adjust the date window or filters." />
                  )}
                </div>
              </Panel>
            </div>

            <Panel>
              <PanelHeader
                title={selected ? "Encounter detail" : "Encounter summary"}
                subtitle={selected ? "Live NeoWs object record, physical characteristics and orbital elements." : "Closest filtered encounters. Select a marker, chart point or table row."}
                icon={<ShieldAlert size={15} />}
                actions={selected ? <button className="btn !px-2 !py-1 !text-[10px]" onClick={() => setSelectedId(null)}>Clear</button> : undefined}
              />
              {selected ? (
                <TrackerDetail approach={selected} detail={detail.data} loading={detail.isLoading} error={detail.error} />
              ) : (
                <div className="p-4">
                  {filtered.slice(0, 6).map((row) => (
                    <button
                      key={row.id}
                      onClick={() => setSelectedId(row.id)}
                      className="mb-1 flex w-full items-center justify-between gap-2 rounded-lg px-2.5 py-2 text-left transition hover:bg-[var(--surface-3)]"
                    >
                      <span className="min-w-0">
                        <span className="block truncate text-[11.5px] font-medium">{row.des}</span>
                        <span className="metric block text-[9px]" style={{ color: "var(--faint)" }}>
                          {formatUtcFromEpoch(row.epoch_ms)}
                        </span>
                      </span>
                      <span className="text-right">
                        <span className="metric block text-[10.5px]">{lunarLabel(row.miss_distance_lunar)}</span>
                        <span className="metric block text-[10px]" style={{ color: "var(--faint)" }}>{fmt(row.velocity_km_s, 1)} km/s</span>
                      </span>
                    </button>
                  ))}
                  {!filtered.length && <div className="py-6 text-center text-[11px]" style={{ color: "var(--muted)" }}>No encounters match the filters.</div>}
                  <div className="mt-3">
                    <Note tone="info">
                      A PHA flag is an orbital classification based on size and minimum orbit intersection distance. It is
                      not a collision forecast. {feed.data.position_note}
                    </Note>
                  </div>
                  <div className="mt-3 text-[10px] leading-relaxed" style={{ color: "var(--faint)" }}>
                    Source: NASA NeoWs · {feed.data.counts.rejected_records} invalid record(s) rejected ·{" "}
                    {Object.keys(feed.data.missing_fields).length
                      ? `missing fields: ${Object.entries(feed.data.missing_fields).map(([k, v]) => `${k} (${v})`).join(", ")}`
                      : "no missing fields in this window"}
                    .
                  </div>
                </div>
              )}
            </Panel>
          </div>

          <Panel className="mt-4 overflow-hidden">
            <PanelHeader
              title="All close approaches"
              subtitle={`${filtered.length} of ${rows.length} encounters after filtering · dates and times in UTC · click a row for details`}
              icon={<CalendarRange size={15} />}
              actions={<span className="chip">{feed.data.source.api_key_mode}</span>}
            />
            <div className="max-h-[520px] overflow-auto scroll-thin">
              <table className="data-table min-w-[680px]">
                <thead className="sticky top-0" style={{ background: "var(--surface)" }}>
                  <tr>
                    <th>Closest approach (UTC)</th>
                    <th>Object</th>
                    <th>Diameter (est.)</th>
                    <th>Velocity</th>
                    <th>Miss distance</th>
                    <th>Category</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {filtered.map((row) => (
                    <tr key={row.id} className="cursor-pointer" onClick={() => setSelectedId(row.id)}>
                      <td className="metric whitespace-nowrap text-[10.5px]">{formatUtcFromEpoch(row.epoch_ms)}</td>
                      <td>
                        <div className="text-[11.5px] font-medium">{row.des}</div>
                        <div className="metric text-[10px]" style={{ color: "var(--faint)" }}>NeoWs {row.neo_id}</div>
                      </td>
                      <td className="metric text-[10.5px]">{diameterText(row.diameter_min_km, row.diameter_max_km)}</td>
                      <td className="metric text-[10.5px]">{fmt(row.velocity_km_s, 2)} km/s</td>
                      <td>
                        <div className="metric text-[10.5px]">{distanceLabel(row.miss_distance_au)}</div>
                        <div className="metric text-[10px]" style={{ color: "var(--faint)" }}>{lunarLabel(row.miss_distance_lunar)}</div>
                      </td>
                      <td>
                        {row.is_pha ? <Badge tone="bad">PHA</Badge> : categoryOf(row) === "close" ? <Badge tone="warn">&lt; 1 LD</Badge> : <span style={{ color: "var(--faint)" }}>—</span>}
                      </td>
                      <td>
                        <button className="btn btn-ghost !px-2 !py-1 !text-[10px]" onClick={(event) => { event.stopPropagation(); setSelectedId(row.id); }}>
                          Details <ArrowUpRight size={11} />
                        </button>
                      </td>
                    </tr>
                  ))}
                  {!filtered.length && (
                    <tr><td colSpan={7} className="py-10 text-center text-[11px]" style={{ color: "var(--muted)" }}>No encounters match the active filters.</td></tr>
                  )}
                </tbody>
              </table>
            </div>
          </Panel>

          <Panel className="mt-4">
            <PanelHeader
              title="Scientific transparency"
              subtitle="What is measured, what is calculated, what is illustrative, and what this view does not claim."
              icon={<Info size={15} />}
            />
            <div className="grid gap-4 p-5 md:grid-cols-2 xl:grid-cols-4 [&>*]:min-w-0">
              <Disclosure title="Measured · NeoWs + Horizons" tone="var(--success)">
                <ul className="space-y-1.5">
                  <li>Close-approach date and time (UTC) and epoch from NASA NeoWs.</li>
                  <li>Geocentric relative velocity and miss distance to Earth&apos;s <em>centre</em>.</li>
                  <li>PHA and Sentry flags, absolute magnitude H and close-approach count.</li>
                  <li>Orbital elements in the detail panel, as published for their stated epoch.</li>
                  <li>JPL Horizons geocentric astrometric RA/Dec at the encounter epoch, used for resolved sub-points.</li>
                </ul>
              </Disclosure>
              <Disclosure title="Derived · display calculations" tone="var(--accent)">
                <ul className="space-y-1.5">
                  <li>Diameter range is estimated by NeoWs from H and an assumed albedo; the mean is the midpoint of that range.</li>
                  <li>Unit conversions and the miss-distance sort use the reported values without adjustment.</li>
                  <li>3D radius is a compressed mapping of measured distance — logarithmic by default, optionally linear. It is <strong>not proportional</strong>, and Earth&apos;s drawn radius is not to scale with it.</li>
                  <li>Marker size encodes the estimated diameter on a compressed scale, deliberately exaggerated so objects remain visible.</li>
                  <li>Resolved sub-point = Horizons RA/Dec rotated by Greenwich Mean Sidereal Time to geocentric latitude and east longitude. Light-time, polar motion and Earth&apos;s oblateness are not modelled.</li>
                </ul>
              </Disclosure>
              <Disclosure title="Illustrative · fallback only" tone="var(--warning)">
                <ul className="space-y-1.5">
                  <li>Markers with a Horizons sub-point do <strong>not</strong> use fabricated directions. Objects Horizons cannot resolve keep a deterministic, hash-based direction explicitly labelled “illustrative fallback”.</li>
                  <li>No trajectory is inferred from NeoWs: NeoWs publishes encounter geometry, not a state vector, so no flight path or direction arrow is drawn.</li>
                  <li>Reference rings are distance guides only. Asteroids are drawn as spheres, not shape models.</li>
                </ul>
              </Disclosure>
              <Disclosure title="Not provided · read carefully" tone="var(--error)">
                <ul className="space-y-1.5">
                  <li>No impact probability, risk corridor or collision forecast.</li>
                  <li>No uncertainty ellipse, ephemeris fit, terrain impact point or non-Earth encounters.</li>
                  <li>A resolved sub-point indicates direction only; it is not where material would reach the ground.</li>
                  <li>NeoWs and Horizons are not a live sky survey; use Horizons astrometry for precise work.</li>
                </ul>
              </Disclosure>
            </div>
            <div className="grid gap-3 border-t px-5 py-4 text-[10.5px] leading-relaxed lg:grid-cols-[1.4fr_1fr]" style={{ borderColor: "var(--border)", color: "var(--muted)" }}>
              <div>
                <strong style={{ color: "var(--text)" }}>PHA definition.</strong>{" "}
                NASA/JPL classifies an asteroid as potentially hazardous when its orbit can come within 0.05 AU
                (about 7.5 million km) of Earth&apos;s orbit and its estimated diameter exceeds roughly 140 m. The label
                describes orbital geometry and size — it is not a prediction that the object will hit Earth.{" "}
                {feed.data.disclaimer}
              </div>
              <div className="font-mono text-[9.5px] leading-relaxed" style={{ color: "var(--faint)" }}>
                1 AU = 149,597,870.7 km<br />
                1 lunar distance (LD) = 384,400 km<br />
                Date filter = closest-approach date (UTC)<br />
                {feed.data.source.name} · key {feed.data.source.api_key_mode}<br />
                JPL Horizons sub-points: {feed.data.position_summary.resolved}/{feed.data.position_summary.total} resolved
                {feed.data.position_summary.unavailable ? `, ${feed.data.position_summary.unavailable} fallback` : ""}
                <br />tracker {feed.data.software_version}
              </div>
            </div>
          </Panel>
        </>
      )}

      {feed.data && rows.length === 0 && (
        <Panel className="mt-4">
          <EmptyState
            icon={<Info size={20} />}
            title="No Earth close approaches in this window"
            description="NeoWs returned no Earth encounters for the selected dates. Try a different window; no observations are invented to fill the gap."
          />
        </Panel>
      )}

      <div className="mt-4 text-[10px] leading-relaxed" style={{ color: "var(--faint)" }}>
        Data sources: NASA NeoWs (api.nasa.gov) and JPL Horizons (ssd.jpl.nasa.gov) · 1 AU = {AU_KM.toLocaleString()} km ·
        PHA flags and orbital elements from JPL/CNEOS · velocities are geocentric relative velocities · tracker
        calculations are limited to display scaling, filtering and Earth-fixed sub-point derivation; no trajectory
        propagation is performed · Earth texture: NASA Blue Marble (public domain).
      </div>
    </>
  );
}
