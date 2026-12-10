import { useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeftRight, ExternalLink, Info, ScatterChart } from "lucide-react";
import { exploreApi, ScatterPoint } from "../lib/explore";
import { Badge, EmptyState, ErrorBox, Note, Panel, PanelHeader, PageHeader, Spinner, Stat } from "../components/ui";

const GROUP_COLOR: Record<string, string> = {
  Apollo: "var(--accent)",
  Amor: "var(--success)",
  Aten: "var(--warning)",
  Atira: "var(--accent-2)",
  Other: "var(--faint)",
};

function fmt(value: number | null | undefined, digits = 2): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  if (Math.abs(value) >= 10000) return value.toExponential(2);
  return value.toFixed(digits);
}

/** Round tick values to readable numbers. */
function niceTicks(min: number, max: number, count = 5): number[] {
  if (!Number.isFinite(min) || !Number.isFinite(max) || min === max) return [min];
  const span = max - min;
  const rawStep = span / (count - 1);
  const magnitude = Math.pow(10, Math.floor(Math.log10(rawStep)));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * magnitude).find((s) => s >= rawStep) || rawStep;
  const start = Math.ceil(min / step) * step;
  const ticks: number[] = [];
  for (let value = start; value <= max + step * 0.001; value += step) ticks.push(value);
  return ticks;
}

function quantile(values: number[], q: number): number {
  const sorted = [...values].sort((a, b) => a - b);
  const position = (sorted.length - 1) * q;
  const base = Math.floor(position);
  const rest = position - base;
  return sorted[base + 1] !== undefined
    ? sorted[base] + rest * (sorted[base + 1] - sorted[base])
    : sorted[base];
}

function Scatter({
  points, xLabel, yLabel, xUnit, yUnit, onSelect, selected, fullRange,
}: {
  points: ScatterPoint[];
  xLabel: string;
  yLabel: string;
  xUnit: string;
  yUnit: string;
  onSelect: (point: ScatterPoint) => void;
  selected: ScatterPoint | null;
  fullRange: boolean;
}) {
  const width = 760;
  const height = 460;
  const margin = { top: 14, right: 18, bottom: 46, left: 66 };
  const { domain, visible, hidden } = useMemo(() => {
    const xs = points.map((p) => p.x);
    const ys = points.map((p) => p.y);
    const bounds = (values: number[]): [number, number] =>
      fullRange
        ? [Math.min(...values), Math.max(...values)]
        : [quantile(values, 0.01), quantile(values, 0.99)];
    const raw = { x: bounds(xs), y: bounds(ys) };
    const pad = (range: [number, number]): [number, number] => {
      const span = range[1] - range[0] || Math.abs(range[1]) || 1;
      return [range[0] - span * 0.04, range[1] + span * 0.04];
    };
    const box = { x: pad(raw.x), y: pad(raw.y) };
    const inside = points.filter((p) =>
      p.x >= box.x[0] && p.x <= box.x[1] && p.y >= box.y[0] && p.y <= box.y[1]);
    return { domain: box, visible: inside, hidden: points.length - inside.length };
  }, [points, fullRange]);

  if (!points.length) {
    return <EmptyState title="No records" description="No catalogue object has both properties present." compact />;
  }

  const plotW = width - margin.left - margin.right;
  const plotH = height - margin.top - margin.bottom;
  const sx = (value: number) =>
    margin.left + ((value - domain.x[0]) / (domain.x[1] - domain.x[0] || 1)) * plotW;
  const sy = (value: number) =>
    margin.top + plotH - ((value - domain.y[0]) / (domain.y[1] - domain.y[0] || 1)) * plotH;
  const xTicks = niceTicks(domain.x[0], domain.x[1]);
  const yTicks = niceTicks(domain.y[0], domain.y[1]);

  return (
    <>
    <svg
      viewBox={`0 0 ${width} ${height}`}
      className="w-full"
      style={{ height: "auto" }}
      role="img"
      aria-label={`Scatter plot of ${yLabel} against ${xLabel} for ${visible.length} near-Earth objects`}
    >
      {yTicks.map((tick) => (
        <g key={`y${tick}`}>
          <line x1={margin.left} x2={width - margin.right} y1={sy(tick)} y2={sy(tick)}
                stroke="var(--border)" strokeWidth="0.6" strokeDasharray="2 4" />
          <text x={margin.left - 8} y={sy(tick) + 3} fontSize="9.5" textAnchor="end" fill="var(--muted)">
            {fmt(tick)}
          </text>
        </g>
      ))}
      {xTicks.map((tick) => (
        <g key={`x${tick}`}>
          <line y1={margin.top} y2={height - margin.bottom} x1={sx(tick)} x2={sx(tick)}
                stroke="var(--border)" strokeWidth="0.6" strokeDasharray="2 4" />
          <text x={sx(tick)} y={height - margin.bottom + 16} fontSize="9.5" textAnchor="middle" fill="var(--muted)">
            {fmt(tick)}
          </text>
        </g>
      ))}
      <line x1={margin.left} x2={width - margin.right} y1={height - margin.bottom}
            y2={height - margin.bottom} stroke="var(--border-strong)" strokeWidth="1" />
      <line x1={margin.left} x2={margin.left} y1={margin.top} y2={height - margin.bottom}
            stroke="var(--border-strong)" strokeWidth="1" />
      <text x={width / 2} y={height - 8} fontSize="10.5" textAnchor="middle" fill="var(--muted)">
        {xLabel}{xUnit && xUnit !== "—" ? ` (${xUnit})` : ""}
      </text>
      <text x={14} y={height / 2} fontSize="10.5" textAnchor="middle" fill="var(--muted)"
            transform={`rotate(-90 14 ${height / 2})`}>
        {yLabel}{yUnit && yUnit !== "—" ? ` (${yUnit})` : ""}
      </text>

      {visible.map((point) => {
        const isSelected = selected?.spkid === point.spkid;
        return (
          <circle
            key={point.spkid}
            cx={sx(point.x)}
            cy={sy(point.y)}
            r={isSelected ? 5 : 2.1}
            fill={GROUP_COLOR[point.group] || "var(--muted)"}
            opacity={isSelected ? 1 : 0.5}
            stroke={isSelected ? "var(--text)" : "none"}
            strokeWidth={isSelected ? 1.5 : 0}
            style={{ cursor: "pointer" }}
            onClick={() => onSelect(point)}
          >
            <title>{`${point.full_name} · ${point.group}\n${xLabel}: ${fmt(point.x, 3)} ${xUnit}\n${yLabel}: ${fmt(point.y, 3)} ${yUnit}\nclick to open the profile`}</title>
          </circle>
        );
      })}
    </svg>
    {hidden > 0 && (
      <p className="mt-1 text-[10px]" style={{ color: "var(--faint)" }}>
        {hidden.toLocaleString()} plotted points lie outside the 1st–99th percentile range and are
        held back so the axes stay readable. Switch to the full range to see them. Correlation and
        the fitted line still use every matching record.
      </p>
    )}
    </>
  );
}

export default function Explore() {
  const navigate = useNavigate();
  const [xKey, setXKey] = useState("a_au");
  const [yKey, setYKey] = useState("e");
  const [group, setGroup] = useState("all");
  const [phaOnly, setPhaOnly] = useState(false);
  const [fullRange, setFullRange] = useState(false);
  const [selected, setSelected] = useState<ScatterPoint | null>(null);

  const variablesQuery = useQuery({ queryKey: ["explore-variables"], queryFn: exploreApi.variables });
  const scatterQuery = useQuery({
    queryKey: ["explore-scatter", xKey, yKey, group, phaOnly],
    queryFn: () => exploreApi.scatter({ x: xKey, y: yKey, group, pha_only: phaOnly, limit: 4000 }),
  });
  const populationQuery = useQuery({ queryKey: ["explore-population"], queryFn: exploreApi.population });
  const similarQuery = useQuery({
    queryKey: ["explore-similar", selected?.spkid],
    queryFn: () => exploreApi.similar(selected!.spkid, 8),
    enabled: Boolean(selected),
  });

  const variables = variablesQuery.data?.variables || [];
  const scatter = scatterQuery.data;
  const population = populationQuery.data;

  const swap = () => {
    setXKey(yKey);
    setYKey(xKey);
    setSelected(null);
  };

  return (
    <>
      <PageHeader
        eyebrow="Workspace 02 · Catalogue analytics"
        title="Relationship explorer"
        description={
          <>
            Plot any two catalogue properties against each other and test the relationship with a
            real correlation. Every value comes from the stored SBDB snapshot; a missing value is
            left out of the plot, never replaced by zero.
          </>
        }
        actions={
          <Link to="/catalog" className="btn">Open the catalogue</Link>
        }
      />

      <Note tone="info">
        The catalogue is an <strong>observed</strong> sample of the near-Earth population. Small and
        dark objects are under-represented, so these distributions describe what has been detected,
        not the complete population.
      </Note>

      <Panel className="mt-4">
        <div className="flex flex-wrap items-end gap-3 p-4">
          <label className="block">
            <span className="label mb-1.5 block">Horizontal axis</span>
            <select className="input !w-auto" value={xKey} onChange={(event) => { setXKey(event.target.value); setSelected(null); }}>
              {variables.map((variable) => (
                <option key={variable.key} value={variable.key}>{variable.label}</option>
              ))}
            </select>
          </label>
          <button className="btn" onClick={swap} title="Swap the axes">
            <ArrowLeftRight size={15} /> Swap
          </button>
          <label className="block">
            <span className="label mb-1.5 block">Vertical axis</span>
            <select className="input !w-auto" value={yKey} onChange={(event) => { setYKey(event.target.value); setSelected(null); }}>
              {variables.map((variable) => (
                <option key={variable.key} value={variable.key}>{variable.label}</option>
              ))}
            </select>
          </label>
          <label className="block">
            <span className="label mb-1.5 block">Orbital group</span>
            <select className="input !w-auto" value={group} onChange={(event) => { setGroup(event.target.value); setSelected(null); }}>
              <option value="all">All groups</option>
              {["Apollo", "Amor", "Aten", "Atira"].map((name) => (
                <option key={name} value={name}>{name}</option>
              ))}
            </select>
          </label>
          <label className="flex items-center gap-2 pb-2 text-[11px]" style={{ color: "var(--muted)" }}>
            <input type="checkbox" checked={phaOnly} onChange={(event) => setPhaOnly(event.target.checked)} />
            Potentially hazardous only
          </label>
          <label className="flex items-center gap-2 pb-2 text-[11px]" style={{ color: "var(--muted)" }}>
            <input type="checkbox" checked={fullRange} onChange={(event) => setFullRange(event.target.checked)} />
            Full value range (otherwise 1st–99th percentile)
          </label>
        </div>
      </Panel>

      {scatterQuery.isError && <div className="mt-4"><ErrorBox error={scatterQuery.error} /></div>}

      <div className="mt-4 grid gap-4 xl:grid-cols-[1.6fr_1fr]">
        <Panel className="overflow-hidden">
          <PanelHeader
            title={`${scatter?.y.label ?? "…"} against ${scatter?.x.label ?? "…"}`}
            subtitle={
              scatter
                ? `${scatter.matched.toLocaleString()} records have both values · ${scatter.plotted.toLocaleString()} plotted · ${scatter.sampling}`
                : "Loading the relationship…"
            }
            icon={<ScatterChart size={15} />}
            actions={
              <div className="flex flex-wrap gap-1.5">
                {["Apollo", "Amor", "Aten", "Atira"].map((name) => (
                  <span key={name} className="inline-flex items-center gap-1 text-[10px]" style={{ color: "var(--muted)" }}>
                    <span className="inline-block h-2 w-2 rounded-full" style={{ background: GROUP_COLOR[name] }} />
                    {name}
                  </span>
                ))}
              </div>
            }
          />
          <div className="p-4">
            {scatterQuery.isLoading ? (
              <Spinner label="Computing the relationship…" />
            ) : scatter ? (
              <Scatter
                points={scatter.points}
                xLabel={scatter.x.label}
                yLabel={scatter.y.label}
                xUnit={scatter.x.unit}
                yUnit={scatter.y.unit}
                onSelect={setSelected}
                selected={selected}
                fullRange={fullRange}
              />
            ) : null}
            <p className="mt-2 text-[10px]" style={{ color: "var(--faint)" }}>
              Select a point to open its profile. Overlapping points are normal at this scale.
            </p>
          </div>
        </Panel>

        <div className="grid gap-4">
          <div className="grid grid-cols-2 gap-3">
            <Stat
              label="Pearson r"
              value={fmt(scatter?.correlation.pearson, 3)}
              note={`over all ${scatter?.correlation.n?.toLocaleString() ?? "—"} records`}
              accent="var(--accent)"
            />
            <Stat
              label="Spearman ρ"
              value={fmt(scatter?.correlation.spearman, 3)}
              note="rank correlation, robust to outliers"
              accent="var(--accent-2)"
            />
          </div>

          <Panel>
            <PanelHeader title="What the numbers mean" subtitle="Computed on the whole matching set, not the drawn sample." />
            <div className="space-y-2 p-4 text-[11px]" style={{ color: "var(--muted)" }}>
              <div>
                Least-squares line:{" "}
                <span className="metric">{scatter?.fit?.equation ?? "—"}</span>
              </div>
              {scatter && (
                <div>
                  <span className="metric">{scatter.x.label}</span> is{" "}
                  {scatter.x.kind === "derived" ? "derived by this platform" : "published by JPL"} per record.
                  Correlation does not establish cause.
                </div>
              )}
              {scatter?.correlation.note && <div style={{ color: "var(--faint)" }}>{scatter.correlation.note}</div>}
            </div>
          </Panel>

          <Panel>
            <PanelHeader
              title={selected ? "Selected object" : "Similar objects"}
              subtitle={selected ? selected.full_name : "Select a point to list its nearest neighbours."}
            />
            {!selected ? (
              <div className="p-4 text-[11px]" style={{ color: "var(--muted)" }}>
                Neighbours are found by distance in a documented standardised orbital-element space.
              </div>
            ) : similarQuery.isLoading ? (
              <Spinner label="Comparing orbits…" />
            ) : similarQuery.isError ? (
              <div className="p-4"><ErrorBox error={similarQuery.error} /></div>
            ) : similarQuery.data ? (
              <div>
                <div className="flex flex-wrap items-center gap-2 border-b px-4 py-2.5" style={{ borderColor: "var(--border)" }}>
                  <Badge tone="info">{selected.group}</Badge>
                  <span className="metric text-[10px]" style={{ color: "var(--faint)" }}>SPK-ID {selected.spkid}</span>
                  <button className="btn !py-1 !text-[11px]" onClick={() => navigate(`/catalog/${selected.spkid}`)}>
                    <ExternalLink size={13} /> Open profile
                  </button>
                </div>
                <ul className="divide-y" style={{ borderColor: "var(--border)" }}>
                  {similarQuery.data.neighbours.map((row) => (
                    <li key={row.spkid} className="flex items-center justify-between gap-2 px-4 py-2">
                      <Link to={`/catalog/${row.spkid}`} className="min-w-0 truncate text-[11.5px]">
                        {row.full_name}
                      </Link>
                      <span className="metric shrink-0 text-[10px]" style={{ color: "var(--muted)" }}>
                        d {row.distance.toFixed(2)} · Δa {fmt(row.delta_a_au, 3)} · Δi {fmt(row.delta_i_deg, 1)}°
                      </span>
                    </li>
                  ))}
                </ul>
                <div className="border-t px-4 py-2 text-[9.5px] leading-snug" style={{ borderColor: "var(--border)", color: "var(--faint)" }}>
                  {similarQuery.data.note}
                </div>
              </div>
            ) : null}
          </Panel>
        </div>
      </div>

      <Panel className="mt-4 overflow-hidden">
        <PanelHeader
          title="Population statistics and data completeness"
          subtitle="Every variable, how often it is present, and its distribution. Missing values are counted, not filled."
          icon={<Info size={15} />}
        />
        {populationQuery.isLoading ? (
          <Spinner label="Summarising the catalogue…" />
        ) : populationQuery.isError ? (
          <div className="p-4"><ErrorBox error={populationQuery.error} /></div>
        ) : population ? (
          <div className="overflow-x-auto scroll-thin">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Variable</th><th>Source</th><th>Present</th><th>Coverage</th>
                  <th>Minimum</th><th>Median</th><th>Maximum</th><th>Std. dev.</th>
                </tr>
              </thead>
              <tbody>
                {population.variables.map((variable) => (
                  <tr key={variable.key}>
                    <td>
                      <div className="text-[12px]">{variable.label}</div>
                      <div className="text-[9.5px]" style={{ color: "var(--faint)" }}>{variable.unit}</div>
                    </td>
                    <td><Badge tone={variable.kind === "derived" ? "violet" : "neutral"}>{variable.kind}</Badge></td>
                    <td className="metric">{variable.present.toLocaleString()}</td>
                    <td className="metric">{(variable.coverage * 100).toFixed(1)}%</td>
                    <td className="metric">{fmt(variable.min, 3)}</td>
                    <td className="metric">{fmt(variable.median, 3)}</td>
                    <td className="metric">{fmt(variable.max, 3)}</td>
                    <td className="metric">{fmt(variable.std, 3)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div className="border-t px-4 py-3 text-[10.5px] leading-relaxed" style={{ borderColor: "var(--border)", color: "var(--muted)" }}>
              {population.note}
              {population.outliers.length > 0 && (
                <>
                  {" "}Numerical outliers: {population.outliers.map((row) => `${row.label} (${row.count})`).join(", ")}.{" "}
                  {population.outlier_method}
                </>
              )}
            </div>
          </div>
        ) : null}
      </Panel>
    </>
  );
}
