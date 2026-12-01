import { type ReactNode, useMemo } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  PolarAngleAxis,
  PolarGrid,
  PolarRadiusAxis,
  Radar,
  RadarChart,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from "recharts";
import type { BreakdownEntry, Candidate } from "../lib/api";
import { fmt, pct, shortName } from "../lib/format";

const AXIS = { stroke: "var(--grid)", tick: { fill: "var(--faint)", fontSize: 10 } };

export function ChartFrame({
  id,
  title,
  subtitle,
  actions,
  children,
  height = 320,
}: {
  id?: string;
  title: string;
  subtitle?: string;
  actions?: ReactNode;
  children: ReactNode;
  height?: number;
}) {
  return (
    <div className="panel overflow-hidden">
      <div className="flex flex-wrap items-start justify-between gap-2 px-5 pt-4">
        <div>
          <h3 className="font-display text-sm font-semibold">{title}</h3>
          {subtitle && (
            <p className="mt-0.5 text-[11px] leading-relaxed" style={{ color: "var(--muted)" }}>
              {subtitle}
            </p>
          )}
        </div>
        {actions}
      </div>
      <div id={id} style={{ height }} className="px-2 pb-3 pt-2">
        {children}
      </div>
    </div>
  );
}

const tooltipStyle = {
  background: "var(--surface)",
  border: "1px solid var(--border)",
  borderRadius: 12,
  color: "var(--text)",
  fontSize: 11,
  boxShadow: "var(--shadow)",
};

export function ContributionBars({
  breakdown,
  score,
  showLabels = true,
}: {
  breakdown: BreakdownEntry[];
  score?: number;
  showLabels?: boolean;
}) {
  return (
    <div className="space-y-2">
      {breakdown.map((entry) => (
        <div key={entry.criterion}>
          <div className="mb-1 flex items-center justify-between gap-2 text-[11px]">
            <span className="flex items-center gap-1.5" style={{ color: "var(--muted)" }}>
              <span className="inline-block h-2 w-2 rounded-full" style={{ background: entry.color }} />
              {entry.label}
              {entry.exploratory && <span className="chip !px-1.5 !py-0 !text-[9px]">exploratory</span>}
            </span>
            <span className="metric" style={{ color: "var(--faint)" }}>
              {fmt(entry.raw, entry.unit === "km/s" ? 3 : 2)} {entry.unit} → {fmt(entry.normalized, 3)}
            </span>
          </div>
          <div className="flex items-center gap-2">
            <div className="h-2.5 flex-1 overflow-hidden rounded-full" style={{ background: "var(--surface-3)" }}>
              <div
                className="h-full rounded-full"
                style={{ width: `${Math.max(0, entry.contribution) * 100}%`, background: entry.color }}
              />
            </div>
            <span className="metric w-16 text-right text-[11px]" style={{ color: "var(--text)" }}>
              {fmt(entry.contribution, 3)}
            </span>
            {showLabels && (
              <span className="metric w-14 text-right text-[10px]" style={{ color: "var(--faint)" }}>
                w {pct(entry.weight, 1)}
              </span>
            )}
          </div>
        </div>
      ))}
      {score !== undefined && (
        <div className="flex items-center justify-between border-t pt-2 text-xs" style={{ borderColor: "var(--border)" }}>
          <span style={{ color: "var(--muted)" }}>Composite score</span>
          <span className="metric font-semibold" style={{ color: "var(--accent)" }}>
            {fmt(score, 4)}
          </span>
        </div>
      )}
    </div>
  );
}

export function LandscapeScatter({
  candidates,
  yKey,
  colorKey = "pareto",
  height = 380,
  onSelect,
  selectedIds = [],
}: {
  candidates: Candidate[];
  yKey: "min_dv_duration_days" | "diameter_km" | "occ";
  colorKey?: "pareto" | "score" | "occ";
  height?: number;
  onSelect?: (id: number) => void;
  selectedIds?: number[];
}) {
  const data = useMemo(
    () =>
      candidates
        .filter((c) => c.min_dv_km_s !== null && c[yKey] !== null)
        .map((c) => ({
          id: c.id,
          name: shortName(c),
          des: c.des,
          dv: c.min_dv_km_s,
          y: c[yKey] as number,
          diameter: c.diameter_km || 1,
          score: c.score ?? 0,
          pareto: c.pareto,
          occ: c.occ,
          fill:
            colorKey === "pareto"
              ? c.pareto
                ? "var(--success)"
                : "color-mix(in srgb, var(--accent-2) 55%, transparent)"
              : colorKey === "score"
                ? `hsl(${170 + (1 - (c.score ?? 0)) * 180}, 85%, ${55 + (c.score ?? 0) * 10}%)`
                : `hsl(${140 - (c.occ ?? 0) * 14}, 70%, 55%)`,
          selected: selectedIds.includes(c.id),
        })),
    [candidates, yKey, colorKey, selectedIds],
  );

  const label =
    yKey === "min_dv_duration_days"
      ? "Mission duration (days)"
      : yKey === "diameter_km"
        ? "Diameter (km)"
        : "Orbit condition code";

  return (
    <ResponsiveContainer width="100%" height={height}>
      <ScatterChart margin={{ top: 8, right: 26, bottom: 18, left: 4 }}>
        <CartesianGrid stroke="var(--grid)" strokeDasharray="3 3" />
        <XAxis
          type="number"
          dataKey="dv"
          name="Delta-v"
          tickFormatter={(value) => Number(value).toFixed(1)}
          tick={{ fill: "var(--faint)", fontSize: 10 }}
          stroke="var(--grid)"
          domain={["dataMin - 0.2", "dataMax + 0.2"]}
          label={{ value: "Mission delta-v (km/s)", position: "insideBottom", offset: -8, fill: "var(--faint)", fontSize: 10 }}
        />
        <YAxis
          type="number"
          dataKey="y"
          name={label}
          tick={{ fill: "var(--faint)", fontSize: 10 }}
          stroke="var(--grid)"
          scale={yKey === "diameter_km" ? "log" : "linear"}
          domain={yKey === "diameter_km" ? ["auto", "auto"] : ["auto", "auto"]}
          label={{ value: label, angle: -90, position: "insideLeft", fill: "var(--faint)", fontSize: 10 }}
        />
        <ZAxis type="number" dataKey="diameter" range={[18, 220]} />
        <Tooltip
          contentStyle={tooltipStyle}
          formatter={(value: any, name: any) => [typeof value === "number" ? fmt(value, 3) : value, name]}
          labelFormatter={() => ""}
          content={({ payload }) => {
            const point = payload?.[0]?.payload;
            if (!point) return null;
            return (
              <div style={tooltipStyle} className="p-3">
                <div className="font-semibold">{point.name}</div>
                <div className="metric mt-1 text-[10px]" style={{ color: "var(--muted)" }}>
                  {point.des}
                </div>
                <div className="metric mt-1.5 space-y-0.5 text-[10px]">
                  <div>Δv {fmt(point.dv, 3)} km/s</div>
                  <div>duration {fmt(point.y, 0)} d</div>
                  <div>diameter {fmt(point.diameter, 4)} km</div>
                  <div>score {fmt(point.score, 4)}</div>
                  <div>OCC {point.occ ?? "—"}</div>
                </div>
              </div>
            );
          }}
        />
        <Scatter
          data={data}
          onClick={(point: any) => point?.id && onSelect?.(point.id)}
          cursor={onSelect ? "pointer" : "default"}
        >
          {data.map((entry) => (
            <Cell
              key={entry.id}
              fill={entry.selected ? "var(--warning)" : entry.fill}
              stroke={entry.selected ? "var(--warning)" : entry.pareto ? "var(--success)" : "color-mix(in srgb, var(--accent-2) 40%, transparent)"}
              strokeWidth={entry.selected ? 2 : entry.pareto ? 1.2 : 0.6}
              fillOpacity={entry.pareto ? 0.85 : 0.55}
            />
          ))}
        </Scatter>
      </ScatterChart>
    </ResponsiveContainer>
  );
}

export function ScoreHistogram({
  edges,
  counts,
  color = "var(--accent)",
}: {
  edges: number[];
  counts: number[];
  color?: string;
}) {
  const data = counts.map((count, index) => ({
    bin: `${fmt(edges[index], 2)}`,
    count,
    range: `${fmt(edges[index], 2)}–${fmt(edges[index + 1], 2)}`,
  }));
  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart data={data} margin={{ top: 8, right: 8, bottom: 20, left: 0 }}>
        <CartesianGrid stroke="var(--grid)" strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey="bin" tick={{ fill: "var(--faint)", fontSize: 9 }} stroke="var(--grid)"
               interval={3} label={{ value: "Composite score", position: "insideBottom", offset: -10, fill: "var(--faint)", fontSize: 10 }} />
        <YAxis tick={{ fill: "var(--faint)", fontSize: 9 }} stroke="var(--grid)" />
        <Tooltip contentStyle={tooltipStyle} formatter={(value: any) => [`${value} candidates`, "Count"]}
                 labelFormatter={(label: any, payload: any) => payload?.[0]?.payload?.range || label} />
        <Bar dataKey="count" fill={color} radius={[3, 3, 0, 0]} />
      </BarChart>
    </ResponsiveContainer>
  );
}

export function RobustnessBars({
  data,
  valueKey = "top1_freq",
  color = "var(--accent-2)",
  limit = 15,
}: {
  data: { name: string; top1_freq: number; top3_freq: number; top5_freq: number; mean_rank: number }[];
  valueKey?: "top1_freq" | "top3_freq" | "top5_freq";
  color?: string;
  limit?: number;
}) {
  const series = data.slice(0, limit);
  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart data={series} layout="vertical" margin={{ top: 4, right: 26, bottom: 4, left: 8 }}>
        <CartesianGrid stroke="var(--grid)" strokeDasharray="3 3" horizontal={false} />
        <XAxis type="number" tick={{ fill: "var(--faint)", fontSize: 10 }} stroke="var(--grid)"
               tickFormatter={(v: number) => `${Math.round(v * 100)}%`} domain={[0, "dataMax"]} />
        <YAxis type="category" dataKey="name" width={86} tick={{ fill: "var(--faint)", fontSize: 10 }} stroke="var(--grid)" />
        <Tooltip contentStyle={tooltipStyle}
                 formatter={(value: any) => [`${(Number(value) * 100).toFixed(1)}%`, "Frequency"]} />
        <Bar dataKey={valueKey} radius={[0, 4, 4, 0]} fill={color} />
      </BarChart>
    </ResponsiveContainer>
  );
}

export function WeightSweepChart({
  sweeps,
  criteria,
  colors,
}: {
  sweeps: Record<string, { weight: number; spearman_vs_base: number | null }[]>;
  criteria: string[];
  colors: Record<string, string>;
}) {
  const length = Math.max(...criteria.map((c) => sweeps[c]?.length || 0));
  const data = Array.from({ length }, (_, index) => {
    const row: Record<string, number | null> = { weight: sweeps[criteria[0]]?.[index]?.weight ?? 0 };
    criteria.forEach((criterion) => {
      row[criterion] = sweeps[criterion]?.[index]?.spearman_vs_base ?? null;
    });
    return row;
  });
  return (
    <ResponsiveContainer width="100%" height="100%">
      <LineChart data={data} margin={{ top: 8, right: 12, bottom: 16, left: 0 }}>
        <CartesianGrid stroke="var(--grid)" strokeDasharray="3 3" />
        <XAxis dataKey="weight" tick={{ fill: "var(--faint)", fontSize: 10 }} stroke="var(--grid)"
               tickFormatter={(v: number) => `${Math.round(v * 100)}%`} />
        <YAxis domain={[-1, 1]} tick={{ fill: "var(--faint)", fontSize: 10 }} stroke="var(--grid)" />
        <Tooltip contentStyle={tooltipStyle} formatter={(value: any) => [fmt(value, 3), "Spearman ρ"]} />
        {criteria.map((criterion) => (
          <Line key={criterion} type="monotone" dataKey={criterion} stroke={colors[criterion] || "var(--accent)"}
                strokeWidth={2} dot={{ r: 2 }} connectNulls />
        ))}
      </LineChart>
    </ResponsiveContainer>
  );
}

export function RankHeatmap({
  rows,
  simulations,
}: {
  rows: { des: string; counts_first_20: number[]; count_beyond_20: number }[];
  simulations: number;
}) {
  const max = Math.max(1, ...rows.flatMap((r) => r.counts_first_20));
  return (
    <div className="overflow-x-auto scroll-thin">
      <div className="min-w-[640px]">
        <div className="mb-1 grid" style={{ gridTemplateColumns: "110px repeat(20, minmax(0, 1fr)) 44px" }}>
          <div />
          {Array.from({ length: 20 }, (_, i) => (
            <div key={i} className="metric text-center text-[8.5px]" style={{ color: "var(--faint)" }}>
              {i + 1}
            </div>
          ))}
          <div className="metric text-center text-[8.5px]" style={{ color: "var(--faint)" }}>&gt;20</div>
        </div>
        {rows.map((row) => (
          <div key={row.des} className="mb-1 grid items-center gap-0.5"
               style={{ gridTemplateColumns: "110px repeat(20, minmax(0, 1fr)) 44px" }}>
            <div className="truncate pr-2 text-[10px]" style={{ color: "var(--muted)" }} title={row.des}>
              {row.des}
            </div>
            {row.counts_first_20.map((count, index) => {
              const intensity = count / max;
              return (
                <div
                  key={index}
                  title={`rank ${index + 1}: ${count} (${((count / simulations) * 100).toFixed(1)}%)`}
                  className="h-5 rounded-[3px]"
                  style={{
                    background: count === 0 ? "var(--surface-3)" : `rgba(34,211,238,${0.12 + intensity * 0.85})`,
                  }}
                />
              );
            })}
            <div
              title={`rank >20: ${row.count_beyond_20}`}
              className="h-5 rounded-[3px]"
              style={{
                background: row.count_beyond_20 === 0 ? "var(--surface-3)" : `rgba(180,108,255,${0.15 + (row.count_beyond_20 / simulations) * 0.8})`,
              }}
            />
          </div>
        ))}
      </div>
    </div>
  );
}

export function CorrelationMatrix({
  matrix,
  criteria,
}: {
  matrix: { criterion: string; values: (number | null)[] }[];
  criteria: string[];
}) {
  const color = (value: number | null) => {
    if (value === null) return "var(--surface-3)";
    if (value >= 0) return `rgba(34,211,238,${0.12 + Math.abs(value) * 0.68})`;
    return `rgba(255,107,107,${0.12 + Math.abs(value) * 0.68})`;
  };
  return (
    <div className="overflow-x-auto scroll-thin">
      <table className="w-full text-xs">
        <thead>
          <tr>
            <th />
            {criteria.map((c) => (
              <th key={c} className="px-2 py-1 text-[9px] uppercase tracking-wide" style={{ color: "var(--faint)" }}>
                {c}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {matrix.map((row) => (
            <tr key={row.criterion}>
              <td className="pr-2 text-[10px]" style={{ color: "var(--muted)" }}>{row.criterion}</td>
              {row.values.map((value, index) => (
                <td key={index} className="p-0.5">
                  <div
                    className="metric flex h-9 items-center justify-center rounded-md text-[10px]"
                    style={{ background: color(value), color: "var(--text)" }}
                    title={`${row.criterion} vs ${criteria[index]}: ${value === null ? "insufficient data" : value}`}
                  >
                    {value === null ? "—" : value.toFixed(2)}
                  </div>
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function ParallelCoordinates({
  candidates,
  criteria,
  colors,
  limit = 40,
}: {
  candidates: Candidate[];
  criteria: string[];
  colors: Record<string, string>;
  limit?: number;
}) {
  const rows = candidates
    .filter((c) => c.normalized && criteria.every((k) => c.normalized?.[k] !== undefined))
    .slice(0, limit);
  if (!rows.length) {
    return <div className="p-4 text-xs" style={{ color: "var(--muted)" }}>No normalised records available.</div>;
  }
  const width = 720;
  const height = 260;
  const padding = { left: 56, right: 56, top: 18, bottom: 30 };
  const x = (index: number) =>
    padding.left + (index / Math.max(1, criteria.length - 1)) * (width - padding.left - padding.right);
  const y = (value: number) => padding.top + (1 - value) * (height - padding.top - padding.bottom);
  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="w-full" role="img" aria-label="Parallel coordinates of normalised criterion values">
      {criteria.map((criterion, index) => (
        <g key={criterion}>
          <line x1={x(index)} x2={x(index)} y1={padding.top} y2={height - padding.bottom}
                stroke="var(--grid)" strokeWidth={1} />
          <text x={x(index)} y={height - 10} textAnchor="middle" fontSize={9} fill="var(--faint)">
            {criterion}
          </text>
          <text x={x(index)} y={padding.top - 6} textAnchor="middle" fontSize={8} fill={colors[criterion] || "var(--faint)"}>
            1.0
          </text>
          <text x={x(index)} y={height - padding.bottom + 10} textAnchor="middle" fontSize={8} fill="var(--faint)">
            0.0
          </text>
        </g>
      ))}
      {rows.map((row) => (
        <polyline
          key={row.id}
          fill="none"
          stroke={row.pareto ? "var(--success)" : colors[criteria[0]] || "var(--accent-2)"}
          strokeWidth={row.pareto ? 1.8 : 1}
          strokeOpacity={row.pareto ? 0.85 : 0.32}
          points={criteria.map((criterion, index) => `${x(index)},${y(row.normalized?.[criterion] ?? 0)}`).join(" ")}
        >
          <title>{`${row.des}: ${criteria.map((c) => `${c}=${fmt(row.normalized?.[c], 3)}`).join(", ")}`}</title>
        </polyline>
      ))}
    </svg>
  );
}

export function CandidateRadar({
  candidates,
  criteria,
  colors,
}: {
  candidates: Candidate[];
  criteria: string[];
  colors: Record<string, string>;
}) {
  // Accent and accent-2 can be near-identical warm tones in the solar and
  // martian palettes, so series alternate warm/cool to stay distinguishable.
  const palette = ["var(--accent)", "var(--info)", "var(--success)", "var(--accent-3)", "var(--error)", "var(--accent-2)"];
  const data = criteria.map((criterion) => {
    const row: Record<string, string | number> = { criterion };
    candidates.forEach((candidate) => {
      // The comparison endpoint returns per-criterion breakdowns rather than a
      // `normalized` map, so fall back to the breakdown value. Without this the
      // radar collapsed every candidate onto the origin.
      const entry = candidate.breakdown?.find((item) => item.criterion === criterion);
      row[candidate.des] = candidate.normalized?.[criterion] ?? entry?.normalized ?? 0;
    });
    return row;
  });
  return (
    <ResponsiveContainer width="100%" height="100%">
      <RadarChart data={data} outerRadius="76%">
        <PolarGrid stroke="var(--grid)" />
        <PolarAngleAxis dataKey="criterion" tick={{ fill: "var(--muted)", fontSize: 10.5 }} />
        {/* The radius ticks sat diagonally across the profiles and read as clutter;
            the exact normalised values are in the breakdown and the table. */}
        <PolarRadiusAxis domain={[0, 1]} tick={false} axisLine={false} stroke="var(--grid)" />
        {candidates.map((candidate, index) => (
          <Radar
            key={candidate.id}
            name={shortName(candidate)}
            dataKey={candidate.des}
            stroke={palette[index % palette.length]}
            fill={palette[index % palette.length]}
            fillOpacity={0.2}
            strokeWidth={2.2}
          />
        ))}
        <Tooltip contentStyle={tooltipStyle} formatter={(value: any) => fmt(Number(value), 3)} />
      </RadarChart>
    </ResponsiveContainer>
  );
}
