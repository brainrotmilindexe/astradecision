import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, ArrowLeft, Download } from "lucide-react";
import { catalogApi, NeoRow, groupTone } from "../lib/catalog";
import { Badge, EmptyState, ErrorBox, Note, PageHeader, Panel, PanelHeader, Spinner, Stat } from "../components/ui";

const CLASS_NAMES: Record<string, string> = {
  APO: "Apollo",
  AMO: "Amor",
  ATE: "Aten",
  IEO: "Atira",
};

function fmt(value: number | null | undefined, digits = 3): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return value.toFixed(digits);
}

function publishedName(row: NeoRow): string {
  const code = (row.orbit_class || "").toUpperCase();
  return CLASS_NAMES[code] ? `${CLASS_NAMES[code]} (${code})` : row.orbit_class || "—";
}

function reason(row: NeoRow): string {
  const code = (row.orbit_class || "").toUpperCase();
  if (code === "AMO" && row.orbit_group === "Apollo") {
    return `q = ${fmt(row.q_au, 3)} AU. The platform uses q ≤ 1.017 AU for Apollo; JPL's Amor class implies q > 1.017 AU. The stored q sits on that rounded boundary.`;
  }
  if (code === "ATE" && row.orbit_group === "Atira") {
    return `Q = ${fmt(row.ad_au, 3)} AU, below the 0.983 AU Atira limit. The elements put the whole orbit inside Earth's orbit; JPL still publishes Aten.`;
  }
  return `The element rule gives ${row.orbit_group}; JPL publishes ${publishedName(row)}.`;
}

export default function CatalogMismatches() {
  const [page, setPage] = useState(1);
  const [exporting, setExporting] = useState(false);
  const query = useQuery({
    queryKey: ["catalog-mismatches", page],
    queryFn: () => catalogApi.list({
      class_mismatch: true,
      page,
      page_size: 200,
      sort: "pdes",
      order: "asc",
    }),
  });

  const rows = query.data?.objects || [];
  const total = query.data?.total ?? 0;
  const pages = query.data?.pages ?? 1;

  const pairs = useMemo(() => {
    const counts = new Map<string, number>();
    rows.forEach((row) => {
      const key = `${row.orbit_class || "—"} → ${row.orbit_group}`;
      counts.set(key, (counts.get(key) || 0) + 1);
    });
    return [...counts.entries()].sort((a, b) => b[1] - a[1]);
  }, [rows]);

  const downloadCsv = async () => {
    setExporting(true);
    try {
      // Read every page so the file is complete even when the table is paginated.
      const pageSize = 200;
      let collected: NeoRow[] = [];
      let total = query.data?.total ?? 0;
      let meta = query.data?.catalog;
      let pageNumber = 1;
      for (;;) {
        const batch = pageNumber === 1 && query.data
          ? query.data
          : await catalogApi.list({
              class_mismatch: true,
              page: pageNumber,
              page_size: pageSize,
              sort: "pdes",
              order: "asc",
            });
        collected = collected.concat(batch.objects);
        total = batch.total;
        meta = batch.catalog;
        if (collected.length >= total || batch.objects.length === 0) break;
        pageNumber += 1;
      }

      const cell = (value: unknown) => {
        const text = value === null || value === undefined ? "" : String(value);
        return `"${text.replace(/"/g, '""')}"`;
      };
      const lines = [
        "# KHAGOLANVESH class mismatches: published JPL class vs element-derived group",
        `# catalog_uid: ${meta?.uid ?? ""}  checksum: ${meta?.checksum ?? ""}`,
        `# retrieved_at: ${meta?.created_at ?? ""}`,
        "# rule (AU): Apollo a >= 1.0 and q <= 1.017; Amor 1.017 < q < 1.3; Aten a < 1.0 and Q > 0.983; Atira Q < 0.983",
        `# rows: ${collected.length}`,
        ["object", "spkid", "published_class", "derived_group", "a_au", "q_au", "Q_au", "reason"].join(","),
        ...collected.map((row) => [
          cell(row.full_name),
          cell(row.spkid),
          cell(publishedName(row)),
          cell(row.orbit_group),
          cell(fmt(row.a_au)),
          cell(fmt(row.q_au)),
          cell(fmt(row.ad_au)),
          cell(reason(row)),
        ].join(",")),
      ];
      const blob = new Blob([lines.join("\r\n") + "\r\n"], { type: "text/csv;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "khagolanvesh_class_mismatches.csv";
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    } finally {
      setExporting(false);
    }
  };

  if (query.isLoading) return <Spinner label="Loading class mismatches…" />;
  if (query.isError) return <ErrorBox error={query.error} />;

  return (
    <>
      <Link to="/catalog" className="btn btn-ghost mb-4 !px-2 !text-xs">
        <ArrowLeft size={14} /> Back to catalogue
      </Link>

      <PageHeader
        eyebrow="Workspace 01 · Catalogue quality"
        title="Class mismatches"
        description={
          <>
            Objects where the published JPL orbit class and the group derived from the stored
            elements disagree. The table shows the elements and the boundary rule that explains
            each difference.
          </>
        }
        actions={
          <>
            <button className="btn" onClick={downloadCsv} disabled={exporting || total === 0}>
              <Download size={15} /> {exporting ? "Preparing…" : "Export CSV"}
            </button>
            <Badge tone={total ? "warn" : "good"}>{total.toLocaleString()} mismatches</Badge>
          </>
        }
      />

      <Note tone="warn">
        <strong>This is a data-quality check, not an orbit error.</strong> JPL's published class is
        kept as published. The derived group applies one fixed rule to a, q and Q. A mismatch means
        the two disagree, usually at a rounded boundary.
      </Note>

      <div className="mt-4 grid gap-3 sm:grid-cols-3">
        <Stat label="Mismatches" value={total.toLocaleString()} note="current snapshot" accent="var(--warning)" />
        {pairs.map(([pair, count]) => (
          <Stat key={pair} label={pair} value={count.toLocaleString()} note="published class → derived group" />
        ))}
      </div>

      <Panel className="mt-4 overflow-hidden">
        <PanelHeader
          title="Objects and reasons"
          subtitle="Published class, derived group and the elements that decide the rule"
          icon={<AlertTriangle size={15} />}
        />
        {rows.length === 0 ? (
          <EmptyState
            title="No class mismatches"
            description="Every published class agrees with the group derived from the stored elements."
          />
        ) : (
          <>
          <div className="hidden overflow-x-auto scroll-thin md:block">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Object</th>
                  <th>Published JPL class</th>
                  <th>Derived group</th>
                  <th>a (AU)</th>
                  <th>q (AU)</th>
                  <th>Q (AU)</th>
                  <th>Why they differ</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr key={row.spkid}>
                    <td>
                      <Link to={`/catalog/${row.spkid}`} className="text-[12px]">{row.full_name}</Link>
                      <div className="metric text-[10px]" style={{ color: "var(--faint)" }}>SPK-ID {row.spkid}</div>
                    </td>
                    <td className="whitespace-nowrap">{publishedName(row)}</td>
                    <td><Badge tone={groupTone(row.orbit_group)}>{row.orbit_group}</Badge></td>
                    <td className="metric">{fmt(row.a_au)}</td>
                    <td className="metric">{fmt(row.q_au)}</td>
                    <td className="metric">{fmt(row.ad_au)}</td>
                    <td className="min-w-[320px] text-[11px] leading-relaxed">{reason(row)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="divide-y md:hidden" style={{ borderColor: "var(--border)" }}>
            {rows.map((row) => (
              <div key={row.spkid} className="p-4">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <Link to={`/catalog/${row.spkid}`} className="text-sm font-medium">{row.full_name}</Link>
                    <div className="metric text-[10px]" style={{ color: "var(--faint)" }}>SPK-ID {row.spkid}</div>
                  </div>
                  <Badge tone={groupTone(row.orbit_group)}>{row.orbit_group}</Badge>
                </div>
                <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-[10px]">
                  <span><span className="label">Published</span> {publishedName(row)}</span>
                  <span><span className="label">Derived</span> {row.orbit_group}</span>
                </div>
                <div className="mt-2 grid grid-cols-3 gap-2 text-[10px]">
                  <div><span className="label block">a</span><span className="metric">{fmt(row.a_au)} AU</span></div>
                  <div><span className="label block">q</span><span className="metric">{fmt(row.q_au)} AU</span></div>
                  <div><span className="label block">Q</span><span className="metric">{fmt(row.ad_au)} AU</span></div>
                </div>
                <p className="mt-2 text-[11px] leading-relaxed">{reason(row)}</p>
              </div>
            ))}
          </div>
          </>
        )}
        {pages > 1 && (
          <div className="flex items-center justify-between border-t px-4 py-3 text-[11px]" style={{ borderColor: "var(--border)" }}>
            <span style={{ color: "var(--muted)" }}>Page {page} of {pages}</span>
            <div className="flex gap-2">
              <button className="btn !py-1 !text-xs" onClick={() => setPage(Math.max(1, page - 1))} disabled={page <= 1}>Previous</button>
              <button className="btn !py-1 !text-xs" onClick={() => setPage(Math.min(pages, page + 1))} disabled={page >= pages}>Next</button>
            </div>
          </div>
        )}
      </Panel>

      <Panel className="mt-4">
        <PanelHeader title="Rules used" subtitle="Derived from the stored osculating elements" />
        <div className="grid gap-3 p-4 text-[11px] sm:grid-cols-2">
          <div><Badge tone="info">Apollo</Badge> a ≥ 1.0 AU and q ≤ 1.017 AU</div>
          <div><Badge tone="good">Amor</Badge> 1.017 AU &lt; q &lt; 1.3 AU</div>
          <div><Badge tone="warn">Aten</Badge> a &lt; 1.0 AU and Q &gt; 0.983 AU</div>
          <div><Badge tone="neutral">Atira</Badge> Q &lt; 0.983 AU</div>
        </div>
        <p className="border-t px-4 py-3 text-[10.5px] leading-relaxed" style={{ borderColor: "var(--border)", color: "var(--muted)" }}>
          The group names come from these element rules. JPL's published class can use slightly
          different boundary conventions or an earlier orbit solution. That is why the two values
          can disagree even when the elements are correct.
        </p>
      </Panel>
    </>
  );
}
