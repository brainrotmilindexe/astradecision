import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Check, Copy, Download, ExternalLink } from "lucide-react";
import { Link } from "react-router-dom";
import { PageHeader, Panel, Note, Spinner } from "../components/ui";
import { useApp } from "../context/AppContext";

interface SnapshotRow {
  uid: string;
  created_at?: string;
  checksum?: string;
  kind?: string;
}

interface PaperRow {
  uid: string;
  title?: string;
  snapshot_uid?: string;
  version?: number;
}

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(`/api${path}`);
  if (!response.ok) throw new Error(`${response.status} ${response.statusText}`);
  return (await response.json()) as T;
}

/** Download centre: data, research artefacts, citations and API reference. */
export default function Downloads() {
  const { status } = useApp();
  const [copied, setCopied] = useState<string | null>(null);

  const snapshots = useQuery({
    queryKey: ["downloads", "snapshots"],
    queryFn: () => getJson<{ snapshots: SnapshotRow[] }>("/research/snapshots?limit=20"),
    retry: 0,
  });
  const papers = useQuery({
    queryKey: ["downloads", "papers"],
    queryFn: () => getJson<{ papers: PaperRow[] }>("/research/papers?limit=20"),
    retry: 0,
  });

  const latest = snapshots.data?.snapshots?.[0];
  const year = new Date().getFullYear();

  const citations = useMemo(() => {
    const dataset = latest
      ? `Dataset snapshot ${latest.uid}${latest.checksum ? `, checksum ${latest.checksum.slice(0, 16)}…` : ""}`
      : "Near-Earth object catalogue";
    return {
      bibtex: `@software{khagolanvesh_${year},
  title   = {KHAGOLANVESH: Scientific Intelligence Platform for Near-Earth Asteroid Research},
  author  = {{KHAGOLANVESH Research Platform}},
  year    = {${year}},
  url     = {https://astradecision.onrender.com},
  note    = {${dataset}. Calculations reproducible from recorded snapshot, weights, normalisation and seed.}
}`,
      apa: `KHAGOLANVESH Research Platform. (${year}). KHAGOLANVESH: Scientific intelligence platform for near-Earth asteroid research [Computer software]. https://astradecision.onrender.com`,
      plain: `KHAGOLANVESH Research Platform (${year}). KHAGOLANVESH: Scientific intelligence platform for near-Earth asteroid research. ${dataset}. https://astradecision.onrender.com`,
    };
  }, [latest, year]);

  const copy = async (label: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(label);
      window.setTimeout(() => setCopied((current) => (current === label ? null : current)), 2000);
    } catch {
      setCopied(null);
    }
  };

  return (
    <>
      <PageHeader
        eyebrow="Distribution"
        title="Download centre, citations and API reference"
        description="Take the data and the evidence with you. Each link below is served by the running backend. If a dataset or file has not been produced yet, the page says so instead of showing a broken download."
      />

      <div className="grid gap-3 lg:grid-cols-2">
        <Panel className="!p-4">
          <h2 className="font-display text-[15px] font-semibold">Catalogue data</h2>
          <p className="mt-1 text-[11.5px] leading-relaxed" style={{ color: "var(--muted)" }}>
            The SBDB near-Earth catalogue as CSV, with its source and endpoint in the file header.
            Filters are available on the catalogue page.
          </p>
          <div className="mt-2 flex flex-wrap gap-1.5">
            <a className="btn !px-2.5 !py-1.5 text-xs" href="/api/catalog/export.csv" download>
              <Download size={12} /> Catalogue CSV
            </a>
            <Link className="btn !px-2.5 !py-1.5 text-xs" to="/catalog">Open catalogue</Link>
            <a className="btn !px-2.5 !py-1.5 text-xs" href="/api/catalog/status" target="_blank" rel="noreferrer">
              <ExternalLink size={12} /> Catalogue status
            </a>
          </div>
          {status?.has_data ? (
            <p className="mt-2 text-[11px]" style={{ color: "var(--faint)" }}>
              Mission dataset ready: {status.counts?.eligible ?? status.counts?.ranked ?? 0} eligible candidates. Use the
              research studio for computation CSV and batch profiles.
            </p>
          ) : (
            <p className="mt-2 text-[11px]" style={{ color: "var(--faint)" }}>
              The NHATS mission dataset is not loaded in this deployment. Catalogue downloads
              still work; mission tables need a completed acquisition run.
            </p>
          )}
        </Panel>

        <Panel className="!p-4">
          <h2 className="font-display text-[15px] font-semibold">Calculation registry</h2>
          <p className="mt-1 text-[11.5px] leading-relaxed" style={{ color: "var(--muted)" }}>
            The documented formulas, variables, units, assumptions and implementation notes that
            every computed value uses.
          </p>
          <div className="mt-2 flex flex-wrap gap-1.5">
            <a className="btn !px-2.5 !py-1.5 text-xs" href="/api/compute/registry" target="_blank" rel="noreferrer">
              <Download size={12} /> Registry JSON
            </a>
            <a className="btn !px-2.5 !py-1.5 text-xs" href="/api/methodology" target="_blank" rel="noreferrer">
              <Download size={12} /> Methodology JSON
            </a>
            <Link className="btn !px-2.5 !py-1.5 text-xs" to="/methodology">Read methodology</Link>
          </div>
        </Panel>

        <Panel className="!p-4">
          <h2 className="font-display text-[15px] font-semibold">Research snapshots</h2>
          {snapshots.isLoading && <Spinner label="Loading snapshots" />}
          {snapshots.error && (
            <p className="mt-2 text-[11.5px]" style={{ color: "var(--faint)" }}>
              No snapshot list is available in this deployment yet. Create one in the research studio.
            </p>
          )}
          {snapshots.data && (
            <ul className="mt-2 space-y-1.5">
              {snapshots.data.snapshots.slice(0, 6).map((snapshot) => (
                <li key={snapshot.uid} className="rounded-lg border px-2.5 py-2" style={{ borderColor: "var(--border)" }}>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="metric text-[11px]">{snapshot.uid.slice(0, 16)}…</span>
                    <span className="text-[10px]" style={{ color: "var(--faint)" }}>
                      {snapshot.kind ?? "snapshot"} · {snapshot.created_at?.slice(0, 10) ?? "recorded"}
                    </span>
                  </div>
                  <div className="mt-1 flex flex-wrap gap-1.5">
                    <a className="text-[10.5px] underline" style={{ color: "var(--accent)" }} href={`/api/research/snapshots/${snapshot.uid}`} target="_blank" rel="noreferrer">
                      Snapshot JSON
                    </a>
                    <Link className="text-[10.5px] underline" style={{ color: "var(--accent)" }} to="/research-studio">
                      Open in studio
                    </Link>
                  </div>
                </li>
              ))}
              {snapshots.data.snapshots.length === 0 && (
                <li className="text-[11.5px]" style={{ color: "var(--faint)" }}>No snapshots have been recorded yet.</li>
              )}
            </ul>
          )}
        </Panel>

        <Panel className="!p-4">
          <h2 className="font-display text-[15px] font-semibold">Manuscripts</h2>
          {papers.isLoading && <Spinner label="Loading manuscripts" />}
          {papers.error && (
            <p className="mt-2 text-[11.5px]" style={{ color: "var(--faint)" }}>
              No manuscript list is available yet. Generate one from a verified snapshot.
            </p>
          )}
          {papers.data && (
            <ul className="mt-2 space-y-1.5">
              {papers.data.papers.slice(0, 6).map((paper) => (
                <li key={paper.uid} className="rounded-lg border px-2.5 py-2" style={{ borderColor: "var(--border)" }}>
                  <div className="text-[11.5px] font-medium">{paper.title ?? "Research manuscript"}</div>
                  <div className="text-[10px]" style={{ color: "var(--faint)" }}>
                    version {paper.version ?? 1} · snapshot {paper.snapshot_uid?.slice(0, 12) ?? "—"}
                  </div>
                  <div className="mt-1 flex flex-wrap gap-2">
                    {["md", "docx", "pdf", "json"].map((format) => (
                      <a
                        key={format}
                        className="text-[10.5px] underline uppercase"
                        style={{ color: "var(--accent)" }}
                        href={`/api/research/papers/${paper.uid}/file/${format}`}
                        download
                      >
                        {format}
                      </a>
                    ))}
                  </div>
                </li>
              ))}
              {papers.data.papers.length === 0 && (
                <li className="text-[11.5px]" style={{ color: "var(--faint)" }}>No manuscripts have been generated yet.</li>
              )}
            </ul>
          )}
        </Panel>
      </div>

      <div className="mt-3 grid gap-3 lg:grid-cols-2 [&>*]:min-w-0">
        <Panel className="!p-4">
          <h2 className="font-display text-[15px] font-semibold">Cite the platform</h2>
          <p className="mt-1 text-[11.5px]" style={{ color: "var(--muted)" }}>
            The citation includes the software and, when one exists, the exact dataset snapshot.
          </p>
          {(["bibtex", "apa", "plain"] as const).map((key) => (
            <div key={key} className="mt-2">
              <div className="flex items-center justify-between">
                <span className="label">{key === "plain" ? "Plain text" : key === "apa" ? "APA" : "BibTeX"}</span>
                <button type="button" className="btn !px-2 !py-1 text-[10.5px]" onClick={() => copy(key, citations[key])}>
                  {copied === key ? <Check size={11} /> : <Copy size={11} />}
                  {copied === key ? "Copied" : "Copy"}
                </button>
              </div>
              <pre className="mt-1 max-h-32 overflow-auto whitespace-pre-wrap break-words rounded-lg border p-2 text-[10.5px] leading-relaxed" style={{ borderColor: "var(--border)", background: "var(--surface-2)" }}>
{citations[key]}
              </pre>
            </div>
          ))}
        </Panel>

        <Panel className="!p-4">
          <h2 className="font-display text-[15px] font-semibold">Research API</h2>
          <p className="mt-1 text-[11.5px]" style={{ color: "var(--muted)" }}>
            All endpoints are read-only unless stated. Units follow the labels in the response.
          </p>
          <div className="mt-2 overflow-x-auto">
            <table className="data-table w-full text-[11px]">
              <thead>
                <tr>
                  <th>Endpoint</th>
                  <th>Returns</th>
                </tr>
              </thead>
              <tbody>
                {[
                  ["GET /api/catalog/objects", "Catalogue pages, filters and counts"],
                  ["GET /api/catalog/objects/{spkid}", "One catalogue record"],
                  ["GET /api/compute/registry", "Formulas, units, assumptions, versions"],
                  ["GET /api/compute/asteroid/{id}", "Full computation profile"],
                  ["GET /api/knowledge/tree/{id}", "Branching explanation with sources"],
                  ["GET /api/knowledge/search?q=", "Unified search results"],
                  ["POST /api/intelligence/ask", "Grounded answer with citations"],
                  ["GET /api/research/snapshots", "Recorded research snapshots"],
                  ["POST /api/research/snapshots/{uid}/paper", "Generate a manuscript"],
                  ["GET /api/research/papers/{uid}/file/{fmt}", "md, docx, pdf or json"],
                ].map(([path, description]) => (
                  <tr key={path}>
                    <td className="metric whitespace-nowrap">{path}</td>
                    <td>{description}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <a
            className="mt-2 inline-flex items-center gap-1 text-[11px]"
            style={{ color: "var(--accent)" }}
            href="/api/docs"
            target="_blank"
            rel="noreferrer"
          >
            Open the live OpenAPI documentation <ExternalLink size={10} />
          </a>
        </Panel>
      </div>

      <div className="mt-4">
        <Note>
          Downloads are produced by the same records that the website shows. A file is never
          generated from a separate calculation. No private credentials or unrestricted
          database access are exposed through these endpoints.
        </Note>
      </div>
    </>
  );
}
