import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { ErrorBox, Note, PageHeader, Panel, Spinner } from "../components/ui";
import { knowledge } from "../lib/knowledge";

/** Interactive astronomy and decision-science glossary.
 *
 *  The entries are the same registry that search and the knowledge tree use.
 *  Selecting a term shows the plain meaning, the technical definition, the
 *  formula, the source and the page where it appears.
 */
export default function Glossary() {
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("all");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const { data, isLoading, error } = useQuery({
    queryKey: ["knowledge", "concepts"],
    queryFn: knowledge.concepts,
    staleTime: 10 * 60_000,
  });

  const concepts = data?.concepts ?? [];
  const categories = useMemo(
    () => Array.from(new Set(concepts.map((concept) => concept.category))).sort(),
    [concepts],
  );
  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return concepts.filter((concept) => {
      if (category !== "all" && concept.category !== category) return false;
      if (!needle) return true;
      return `${concept.term} ${concept.plain} ${concept.technical} ${concept.aliases.join(" ")}`
        .toLowerCase()
        .includes(needle);
    });
  }, [concepts, query, category]);

  const selected = concepts.find((concept) => concept.id === selectedId) ?? filtered[0] ?? null;

  return (
    <>
      <PageHeader
        eyebrow="Learning · glossary"
        title="Every term, in plain and technical language"
        description="Select a term to read what it means, how it is defined, the formula when one applies, the source, and the page where it is used. These entries feed search and the knowledge tree."
        actions={
          <Link to="/learn" className="btn">
            Open the knowledge tree
          </Link>
        }
      />

      <div className="mb-3 flex flex-wrap gap-2">
        <div className="relative min-w-[220px] flex-1">
          <Search size={14} className="absolute left-2.5 top-1/2 -translate-y-1/2" style={{ color: "var(--faint)" }} />
          <input
            className="input !pl-8"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search terms, e.g. eccentricity"
            aria-label="Search the glossary"
          />
        </div>
        <select
          className="input !w-auto"
          value={category}
          onChange={(event) => setCategory(event.target.value)}
          aria-label="Filter glossary by category"
        >
          <option value="all">All categories</option>
          {categories.map((name) => (
            <option key={name} value={name}>{name}</option>
          ))}
        </select>
      </div>

      {isLoading && <Panel><Spinner label="Loading glossary" /></Panel>}
      {error && <Panel><ErrorBox error={error} /></Panel>}

      <div className="grid gap-3 lg:grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)]">
        <Panel className="!p-3">
          <div className="mb-2 text-[11px]" style={{ color: "var(--faint)" }}>
            {filtered.length} of {concepts.length} terms
          </div>
          <ul className="max-h-[62vh] space-y-1 overflow-y-auto scroll-thin pr-1">
            {filtered.map((concept) => (
              <li key={concept.id}>
                <button
                  type="button"
                  onClick={() => setSelectedId(concept.id)}
                  aria-pressed={selected?.id === concept.id}
                  className="w-full rounded-lg border px-2.5 py-2 text-left transition hover:bg-[var(--surface-hover)]"
                  style={{
                    borderColor: selected?.id === concept.id ? "var(--accent)" : "var(--border)",
                    background: selected?.id === concept.id ? "var(--surface-2)" : "transparent",
                  }}
                >
                  <span className="flex items-start justify-between gap-2">
                    <span className="text-[12.5px] font-medium">{concept.term}</span>
                    <span className="shrink-0 text-[9px] uppercase tracking-wide" style={{ color: "var(--faint)" }}>
                      {concept.category}
                    </span>
                  </span>
                  <span className="mt-0.5 block text-[11px] leading-snug" style={{ color: "var(--muted)" }}>
                    {concept.plain}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </Panel>

        <Panel className="!p-5">
          {selected ? (
            <article>
              <div className="label">Concept · {selected.category}</div>
              <h2 className="font-display text-xl font-semibold">{selected.term}</h2>
              <p className="mt-1 text-[13px] leading-relaxed" style={{ color: "var(--muted)" }}>{selected.plain}</p>
              <dl className="mt-3 space-y-2">
                <div>
                  <dt className="label">Technical definition</dt>
                  <dd className="text-[12px] leading-relaxed" style={{ color: "var(--muted)" }}>{selected.technical}</dd>
                </div>
                {selected.formula && (
                  <div>
                    <dt className="label">Formula</dt>
                    <dd>
                      <pre className="overflow-x-auto rounded-lg border p-2 text-[12px]" style={{ borderColor: "var(--border)", background: "var(--surface-2)" }}>
                        <code>{selected.formula}</code>
                      </pre>
                    </dd>
                  </div>
                )}
                <div>
                  <dt className="label">Source and reliability</dt>
                  <dd className="text-[12px] leading-relaxed" style={{ color: "var(--muted)" }}>{selected.source}</dd>
                </div>
              </dl>
              <div className="mt-3 flex flex-wrap gap-1.5">
                <Link to={selected.page} className="btn !px-2.5 !py-1.5 text-xs">Where it is used</Link>
                <Link to={`/learn?concept=${selected.id}`} className="btn !px-2.5 !py-1.5 text-xs">Full knowledge-tree entry</Link>
                <Link to={`/search?q=${encodeURIComponent(selected.term)}`} className="btn !px-2.5 !py-1.5 text-xs">Search related records</Link>
              </div>
            </article>
          ) : (
            <p className="text-[12px]" style={{ color: "var(--muted)" }}>No term matches that filter.</p>
          )}
        </Panel>
      </div>

      <div className="mt-4">
        <Note>
          Glossary text explains the calculation registry. It does not store its own numbers.
          An asteroid's value is always read from that asteroid's record.
        </Note>
      </div>
    </>
  );
}
