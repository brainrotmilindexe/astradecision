import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { EmptyState, ErrorBox, Note, Panel, PageHeader, Spinner } from "../components/ui";
import { knowledge, type SearchHit } from "../lib/knowledge";

const GROUPS: { key: keyof Awaited<ReturnType<typeof knowledge.search>>["results"]; title: string; blurb: string }[] = [
  { key: "concepts", title: "Concepts", blurb: "Plain explanation, technical definition, formula and source." },
  { key: "asteroids", title: "Asteroids", blurb: "Real records that match the query." },
  { key: "calculations", title: "Calculations", blurb: "Documented methods in the computation registry." },
  { key: "experiments", title: "Experiments", blurb: "Recorded research experiments." },
  { key: "pages", title: "Workspace", blurb: "Pages and tools." },
];

export default function SearchPage() {
  const [params, setParams] = useSearchParams();
  const initial = params.get("q") ?? "";
  const [text, setText] = useState(initial);
  const [submitted, setSubmitted] = useState(initial);
  const query = submitted.trim();

  useEffect(() => {
    setText(initial);
    setSubmitted(initial);
  }, [initial]);

  const { data, isFetching, error } = useQuery({
    queryKey: ["knowledge", "search", query],
    queryFn: () => knowledge.search(query),
    enabled: query.length >= 2,
    retry: 0,
  });

  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    const value = text.trim();
    setSubmitted(value);
    if (value) setParams({ q: value });
    else setParams({});
  };

  return (
    <>
      <PageHeader
        eyebrow="Unified search"
        title="Search asteroids, concepts, calculations and experiments"
        description="One query reaches the asteroid catalogue, the calculation registry, the research experiments, the page index and the concept glossary. Every result is a working destination."
      />

      <Panel className="!p-4">
        <form onSubmit={submit} className="flex flex-wrap gap-2">
          <div className="relative min-w-[220px] flex-1">
            <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2" style={{ color: "var(--faint)" }} />
            <input
              className="input !pl-9"
              value={text}
              onChange={(event) => setText(event.target.value)}
              placeholder="eccentricity, Pareto, Eros, delta-v…"
              aria-label="Search the knowledge system"
              autoFocus
            />
          </div>
          <button type="submit" className="btn btn-primary">Search</button>
        </form>
        <div className="mt-2 flex flex-wrap gap-1.5">
          {["eccentricity", "delta-v", "Pareto", "Monte Carlo", "Eros", "checksum"].map((example) => (
            <button
              key={example}
              type="button"
              className="chip hover:bg-[var(--surface-hover)]"
              onClick={() => {
                setText(example);
                setSubmitted(example);
                setParams({ q: example });
              }}
            >
              {example}
            </button>
          ))}
        </div>
      </Panel>

      {isFetching && <Panel className="mt-3"><Spinner label="Searching" /></Panel>}
      {error && <Panel className="mt-3"><ErrorBox error={error} /></Panel>}

      {!isFetching && query.length < 2 && (
        <Panel className="mt-3">
          <EmptyState title="Type at least two characters" description="Search uses the same vocabulary as the explanation controls and the knowledge tree." />
        </Panel>
      )}

      {data && (
        <div className="mt-3">
          <div className="mb-2 text-[12px]" style={{ color: "var(--muted)" }}>
            {data.total} results for <strong style={{ color: "var(--text)" }}>“{data.query}”</strong>
          </div>
          {data.total === 0 && (
            <Panel>
              <EmptyState
                title="No match"
                description="Try a designation from the catalogue, or a term such as eccentricity, delta-v or Pareto."
              />
            </Panel>
          )}
          <div className="grid gap-3 lg:grid-cols-2">
            {GROUPS.map((group) => {
              const hits = data.results[group.key] as SearchHit[];
              if (!hits || hits.length === 0) return null;
              return (
                <Panel key={group.key} className="!p-4">
                  <div className="mb-1 flex items-baseline justify-between gap-2">
                    <h2 className="font-display text-[14px] font-semibold">{group.title}</h2>
                    <span className="metric text-[10px]" style={{ color: "var(--faint)" }}>{hits.length}</span>
                  </div>
                  <p className="mb-2 text-[10.5px]" style={{ color: "var(--faint)" }}>{group.blurb}</p>
                  <ul className="space-y-1">
                    {hits.map((hit) => (
                      <li key={`${group.key}-${hit.id}`}>
                        <Link
                          to={hit.href}
                          className="block rounded-lg border px-2.5 py-2 transition hover:bg-[var(--surface-hover)]"
                          style={{ borderColor: "var(--border)" }}
                        >
                          <span className="flex items-center justify-between gap-2">
                            <span className="text-[12.5px] font-medium">{hit.title}</span>
                            <span className="text-[9px] uppercase tracking-wide" style={{ color: "var(--faint)" }}>{hit.category}</span>
                          </span>
                          <span className="mt-0.5 block text-[11px] leading-snug" style={{ color: "var(--muted)" }}>{hit.summary}</span>
                        </Link>
                      </li>
                    ))}
                  </ul>
                </Panel>
              );
            })}
          </div>
        </div>
      )}

      <div className="mt-4">
      <Note>
        Search reads live application data. Concepts and calculations come from the
        documented registries, so a hit always names a real destination. Asteroid hits
        open the knowledge tree for that object.
      </Note>
      </div>
    </>
  );
}
