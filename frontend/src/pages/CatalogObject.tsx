import { Link, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, Check, ExternalLink, Orbit, X } from "lucide-react";
import { catalogApi, groupTone } from "../lib/catalog";
import { useOrbitSelection } from "../lib/orbitSelection";
import { OrbitPlot } from "../components/OrbitPlot";
import { Badge, ErrorBox, Note, Panel, PanelHeader, PageHeader, Spinner } from "../components/ui";

function fmt(value: number | null | undefined, digits = 3): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return value.toFixed(digits);
}

function Row({ label, value, unit, note }: { label: string; value: string; unit?: string; note?: string }) {
  return (
    <div className="flex items-baseline justify-between gap-3 border-b py-1.5 last:border-0" style={{ borderColor: "var(--border)" }}>
      <div>
        <div className="text-[11px]">{label}</div>
        {note && <div className="text-[9.5px]" style={{ color: "var(--faint)" }}>{note}</div>}
      </div>
      <div className="metric text-right text-[12px]">{value}{unit ? <span className="ml-1 text-[10px]" style={{ color: "var(--muted)" }}>{unit}</span> : null}</div>
    </div>
  );
}

export default function CatalogObject() {
  const { id } = useParams();
  const spkid = id || "";
  const query = useQuery({ queryKey: ["catalog-object", spkid], queryFn: () => catalogApi.object(spkid), enabled: Boolean(spkid) });
  const object = query.data?.object;
  const { selected, max, isSelected, toggle, remove, clear } = useOrbitSelection();
  const compareHref = `/orbits?objects=${selected.map((item) => item.spkid).join(",")}`;

  // Declared before any early return: hook order must stay constant across renders.
  const neighbours = useQuery({
    queryKey: ["catalog-neighbours", object?.orbit_group, object?.a_au],
    queryFn: () => catalogApi.list({
      group: object!.orbit_group,
      min_a: object?.a_au ? Number((object.a_au * 0.98).toFixed(4)) : undefined,
      max_a: object?.a_au ? Number((object.a_au * 1.02).toFixed(4)) : undefined,
      sort: "a_au",
      page_size: 6,
    }),
    enabled: Boolean(object?.a_au),
  });

  if (query.isLoading) return <Spinner label="Loading object…" />;
  if (query.isError) return <ErrorBox error={query.error} />;
  if (!object) return <ErrorBox error={new Error("Object not found")} />;
  const data = query.data!;

  return (
    <>
      <Link to="/catalog" className="btn btn-ghost mb-4 !px-2 !text-xs"><ArrowLeft size={14} /> Back to catalogue</Link>

      <PageHeader
        eyebrow={`Near-Earth object · SPK-ID ${object.spkid}`}
        title={object.full_name}
        description={
          <>
            {object.orbit_group} group · published JPL class <span className="metric">{object.orbit_class || "—"}</span> ·
            elements from the SBDB catalogue snapshot. This record has no mission accessibility data.
          </>
        }
        actions={
          <>
            <button
              className={`btn ${isSelected(object.spkid) ? "btn-primary" : ""}`}
              aria-pressed={isSelected(object.spkid)}
              title={isSelected(object.spkid) ? "Remove from orbit comparison" : "Add to orbit comparison"}
              onClick={() => toggle({ spkid: object.spkid, full_name: object.full_name })}
              disabled={!isSelected(object.spkid) && selected.length >= max}
            >
              {isSelected(object.spkid)
                ? <><Check size={15} /> Selected for orbit view</>
                : <><Orbit size={15} /> Add to orbit view</>}
            </button>
            <a className="btn" target="_blank" rel="noreferrer"
               href={`https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=${encodeURIComponent(object.pdes)}`}>
              <ExternalLink size={15} /> JPL SBDB record
            </a>
          </>
        }
      />

      {data.derived.class_mismatch && (
        <div className="mb-4">
          <Note tone="warn">
            The published JPL class and the group derived from this snapshot&rsquo;s elements disagree.
            Boundary cases occur when the elements sit close to the Apollo/Amor or Aten/Apollo limits.
            Both values are shown; the derived group is used for filtering.
          </Note>
        </div>
      )}

      <div className="grid gap-4 xl:grid-cols-[1.15fr_1fr]">
        <Panel>
          <PanelHeader
            title="Orbit"
            subtitle="Keplerian ellipse from the osculating elements at the reported epoch"
            icon={<Orbit size={15} />}
            actions={<Badge tone={groupTone(object.orbit_group)}>{object.orbit_group}</Badge>}
          />
          <div className="p-4">
            <OrbitPlot aAu={object.a_au} e={object.e} iDeg={object.i_deg} label={object.full_name} height={330} />
          </div>
        </Panel>

        <div className="grid gap-4">
          <Panel>
            <PanelHeader title="Orbital elements" subtitle="Published by JPL; epoch-dependent" />
            <div className="p-4">
              <Row label="Semi-major axis, a" value={fmt(object.a_au, 4)} unit="AU" />
              <Row label="Eccentricity, e" value={fmt(object.e, 4)} />
              <Row label="Inclination, i" value={fmt(object.i_deg, 3)} unit="°" />
              <Row label="Longitude of ascending node, Ω" value={fmt(object.om_deg ?? null, 3)} unit="°" />
              <Row label="Argument of perihelion, ω" value={fmt(object.w_deg ?? null, 3)} unit="°" />
              <Row label="Mean anomaly, M" value={fmt(object.ma_deg ?? null, 3)} unit="°" note="at the epoch, not propagated" />
              <Row label="Perihelion distance, q" value={fmt(object.q_au, 4)} unit="AU" />
              <Row label="Aphelion distance, Q" value={fmt(object.ad_au, 4)} unit="AU" />
              <Row label="Orbital period" value={object.period_years === null ? "—" : fmt(object.period_years, 3)} unit="yr" note={object.period_days ? `${object.period_days.toFixed(1)} days on JPL's period field` : "derived from a by Kepler's third law"} />
              <Row label="Epoch" value={object.epoch_jd === null ? "—" : `JD ${object.epoch_jd.toFixed(1)}`} />
            </div>
          </Panel>

          <Panel>
            <PanelHeader title="Physical properties" subtitle="Missing values are shown as an em dash" />
            <div className="p-4">
              <Row label="Absolute magnitude, H" value={fmt(object.h_mag, 2)} unit="mag" />
              <Row
                label="Diameter"
                value={object.diameter_km === null ? "—" : fmt(object.diameter_km, 4)}
                unit={object.diameter_km === null ? undefined : "km"}
                note={object.diameter_km === null ? "no published diameter in SBDB for this object" : "published value, not an estimate made by this platform"}
              />
              <Row label="Albedo" value={object.albedo === null ? "—" : object.albedo.toFixed(4)} note={object.albedo === null ? "not published" : undefined} />
              <Row label="Orbit condition code" value={object.condition_code === null ? "—" : String(object.condition_code)} note="0 = well constrained orbit, 9 = very uncertain" />
              <Row label="Potentially hazardous" value={object.pha === null ? "—" : object.pha ? "yes (JPL flag)" : "no"} note="size and orbit criterion; not an impact forecast" />
            </div>
          </Panel>
        </div>
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-3">
        <Panel>
          <PanelHeader title="Derived values" subtitle="Computed by this platform from the published elements" />
          <div className="p-4">
            <Row label="Orbital group" value={data.derived.orbit_group} note="from a, q and Q; see catalogue group definitions" />
            <Row label="Mean orbital speed" value={data.derived.mean_orbital_speed_km_s === null ? "—" : fmt(data.derived.mean_orbital_speed_km_s, 3)} unit="km/s" note="2πa/P, circular approximation" />
            <Row label="Perihelion distance" value={data.derived.perihelion_km === null ? "—" : Math.round(data.derived.perihelion_km).toLocaleString()} unit="km" />
            <Row label="Aphelion distance" value={data.derived.aphelion_km === null ? "—" : Math.round(data.derived.aphelion_km).toLocaleString()} unit="km" />
          </div>
        </Panel>

        <Panel>
          <PanelHeader title="Data quality" subtitle="Fields absent from the source record" />
          <div className="p-4">
            {object.missing_fields.length ? (
              <div className="flex flex-wrap gap-1.5">
                {object.missing_fields.map((field) => <Badge key={field} tone="warn">{field}</Badge>)}
              </div>
            ) : (
              <Badge tone="good">all requested fields present</Badge>
            )}
            <p className="mt-3 text-[10.5px] leading-relaxed" style={{ color: "var(--muted)" }}>
              {object.diameter_km === null
                ? "Diameter is absent for most near-Earth objects. The platform never estimates one here."
                : "The diameter comes from SBDB and may rest on a radiometric or albedo-based determination; this platform does not recalculate it."}
            </p>
          </div>
        </Panel>

        <Panel>
          <PanelHeader title="Provenance" subtitle="Where this row came from" />
          <div className="space-y-2 p-4 text-[10.5px]" style={{ color: "var(--muted)" }}>
            <div>Source: <span className="metric">{data.provenance.source}</span></div>
            <div>Snapshot: <span className="metric">{data.provenance.catalog_uid.slice(0, 8)}…</span></div>
            <div>Retrieved: {data.provenance.retrieved_at ? new Date(data.provenance.retrieved_at).toLocaleString() : "—"}</div>
            <div className="break-all">Endpoint: <span className="metric text-[10px]">{data.provenance.endpoint}</span></div>
            <div className="break-all">Checksum: <span className="metric text-[10px]">{data.provenance.checksum?.slice(0, 24)}…</span></div>
          </div>
        </Panel>
      </div>

      <Panel className="mt-4">
        <PanelHeader title="Caveats" subtitle="What this profile does and does not tell you" />
        <ul className="list-disc space-y-1.5 p-5 pl-9 text-[11px] leading-relaxed" style={{ color: "var(--muted)" }}>
          {data.notes.map((note) => <li key={note}>{note}</li>)}
          <li>
            This catalogue holds orbital and physical data only. For mission accessibility, use the
            NHATS mission-target explorer, which is a different dataset.
          </li>
        </ul>
      </Panel>

      <Panel className="mt-4 overflow-hidden">
        <PanelHeader
          title="Similar semi-major axis"
          subtitle={object.a_au ? `${object.orbit_group} objects with a within ±2% of ${object.a_au.toFixed(3)} AU` : "Requires a semi-major axis"}
        />
        {neighbours.isLoading ? (
          <Spinner label="Finding nearby orbits…" />
        ) : neighbours.data && neighbours.data.objects.length ? (
          <div className="overflow-x-auto scroll-thin">
            <table className="data-table">
              <thead><tr><th>Object</th><th>Group</th><th>a (AU)</th><th>e</th><th>i (°)</th><th>Diameter (km)</th></tr></thead>
              <tbody>
                {neighbours.data.objects.filter((row) => row.spkid !== object.spkid).map((row) => (
                  <tr key={row.spkid}>
                    <td><Link to={`/catalog/${row.spkid}`} className="text-[12px]">{row.full_name}</Link></td>
                    <td><Badge tone={groupTone(row.orbit_group)}>{row.orbit_group}</Badge></td>
                    <td className="metric">{fmt(row.a_au, 3)}</td>
                    <td className="metric">{fmt(row.e, 3)}</td>
                    <td className="metric">{fmt(row.i_deg, 2)}</td>
                    <td className="metric">{row.diameter_km === null ? "—" : fmt(row.diameter_km, 3)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="p-4 text-[11px]" style={{ color: "var(--muted)" }}>No other object in this group lies in that semi-major axis window.</div>
        )}
        <div className="border-t px-4 py-2 text-[9.5px]" style={{ borderColor: "var(--border)", color: "var(--faint)" }}>
          Proximity in orbital size only. It says nothing about physical proximity or collision risk.
        </div>
      </Panel>

      {selected.length > 0 && (
        <div className="fixed bottom-4 left-1/2 z-40 w-[calc(100%-2rem)] max-w-2xl -translate-x-1/2">
          <div className="panel p-3 shadow-2xl">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="min-w-0 flex-1">
                <div className="label">Orbit comparison · {selected.length} of {max}</div>
                <div className="flex flex-wrap gap-1.5">
                  {selected.map((item) => (
                    <span key={item.spkid} className="chip">
                      {item.full_name}
                      <button className="ml-1" aria-label={`Remove ${item.full_name}`} onClick={() => remove(item.spkid)}>
                        <X size={11} />
                      </button>
                    </span>
                  ))}
                </div>
                <div className="mt-1 text-[9.5px]" style={{ color: "var(--muted)" }}>
                  The orbit view is a static drawing, not a simulation.
                </div>
              </div>
              <div className="flex items-center gap-2">
                <button className="btn !px-2 !py-1 !text-[11px]" onClick={clear} title="Clear orbit selection">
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
    </>
  );
}
