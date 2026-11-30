export function fmt(value: number | null | undefined, digits = 2): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return value.toLocaleString(undefined, {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

export function fmtCompact(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  if (Math.abs(value) >= 1_000_000) return `${(value / 1_000_000).toFixed(2)}M`;
  if (Math.abs(value) >= 10_000) return `${(value / 1000).toFixed(1)}k`;
  return value.toLocaleString();
}

export function pct(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return `${(value * 100).toFixed(digits)}%`;
}

export function shortName(candidate: { des: string; fullname?: string }): string {
  const name = (candidate.fullname || "").trim();
  const parts = name.split(/\s+/);
  if (parts.length > 1 && /^\d+$/.test(parts[0]) && !candidate.des.includes(" ")) {
    return parts.slice(1).join(" ").replace(/\s*\(.*\)$/, "");
  }
  return candidate.des;
}

/**
 * API timestamps are UTC but SQLite/Pydantic serialise them without an offset.
 * JavaScript would otherwise interpret them as browser-local time, producing
 * future dates and negative "ago" values. Treat zone-less strings as UTC.
 */
function parseApiTimestamp(iso: string): number {
  const hasZone = /(Z|[+-]\d{2}:?\d{2})$/i.test(iso);
  return new Date(hasZone ? iso : `${iso}Z`).getTime();
}

export function relativeTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const then = parseApiTimestamp(iso);
  if (Number.isNaN(then)) return "—";
  if (then > Date.now() + 60_000) return "just now";
  const seconds = Math.round((Date.now() - then) / 1000);
  if (seconds < 60) return `${seconds}s ago`;
  if (seconds < 3600) return `${Math.round(seconds / 60)}m ago`;
  if (seconds < 86400) return `${Math.round(seconds / 3600)}h ago`;
  return `${Math.round(seconds / 86400)}d ago`;
}

export function utcDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  const ms = parseApiTimestamp(iso);
  if (Number.isNaN(ms)) return "—";
  return new Date(ms).toISOString().replace("T", " ").slice(0, 19) + "Z";
}

export function downloadFile(name: string, content: string, type: string) {
  const blob = new Blob([content], { type });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = name;
  anchor.click();
  URL.revokeObjectURL(url);
}

export function downloadChartSvg(containerId: string, filename: string) {
  const container = document.getElementById(containerId);
  const svg = container?.querySelector("svg");
  if (!svg) return false;
  const clone = svg.cloneNode(true) as SVGElement;
  clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
  const background = getComputedStyle(document.body).backgroundColor;
  const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
  rect.setAttribute("width", "100%");
  rect.setAttribute("height", "100%");
  rect.setAttribute("fill", background);
  clone.insertBefore(rect, clone.firstChild);
  downloadFile(filename, new XMLSerializer().serializeToString(clone), "image/svg+xml");
  return true;
}

export const CRITERION_COLORS: Record<string, string> = {
  delta_v: "var(--accent)",
  duration: "var(--accent-2)",
  diameter: "var(--warning)",
  occ: "var(--accent-3)",
};

export function scoreColor(score: number | undefined): string {
  if (score === undefined) return "var(--faint)";
  if (score >= 0.75) return "var(--success)";
  if (score >= 0.5) return "var(--accent)";
  if (score >= 0.3) return "var(--accent-2)";
  return "var(--error)";
}
