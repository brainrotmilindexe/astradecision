import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowLeft,
  ChevronRight,
  CornerDownRight,
  ListTree,
  MinusSquare,
  PlusSquare,
  Search,
  TreePine,
} from "lucide-react";
import { Explain } from "../components/Explain";
import { KnowledgeTree, NodeLinks } from "../components/KnowledgeTree";
import { EmptyState, ErrorBox, Note, Panel, PageHeader, Spinner } from "../components/ui";
import { knowledge, type Concept, type KnowledgeNode, type KnowledgeTreeResponse } from "../lib/knowledge";

function flatten(node: KnowledgeNode, path: KnowledgeNode[] = []): Map<string, KnowledgeNode> {
  const nextPath = [...path, node];
  const map = new Map<string, KnowledgeNode>([[node.id, node]]);
  for (const child of node.children) {
    for (const [id, childNode] of flatten(child, nextPath)) map.set(id, childNode);
  }
  return map;
}

function pathTo(root: KnowledgeNode, id: string): KnowledgeNode[] {
  if (root.id === id) return [root];
  for (const child of root.children) {
    const found = pathTo(child, id);
    if (found.length > 0) return [root, ...found];
  }
  return [];
}

function collectIds(node: KnowledgeNode, into: Set<string>) {
  into.add(node.id);
  for (const child of node.children) collectIds(child, into);
}

/** Match filter text against a node and keep its ancestors visible. */
function filterTree(root: KnowledgeNode, needle: string): Set<string> {
  const visible = new Set<string>();
  const visit = (node: KnowledgeNode): boolean => {
    const own = `${node.label} ${node.summary} ${node.detail ?? ""} ${node.formula ?? ""}`.toLowerCase().includes(needle);
    let childMatch = false;
    for (const child of node.children) if (visit(child)) childMatch = true;
    if (own || childMatch) visible.add(node.id);
    return own || childMatch;
  };
  visit(root);
  return visible;
}

export default function Learn() {
  const [params, setParams] = useSearchParams();
  const objectParam = params.get("object") ?? "";
  const conceptParam = params.get("concept");
  const [identifier, setIdentifier] = useState(objectParam || "433");
  const [submitted, setSubmitted] = useState(objectParam || "433");
  const [expanded, setExpanded] = useState<Set<string>>(new Set());
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [history, setHistory] = useState<string[]>([]);
  const [filter, setFilter] = useState("");

  const treeQuery = useQuery({
    queryKey: ["knowledge", "tree", submitted],
    queryFn: () => knowledge.tree(submitted),
    enabled: submitted.length > 1,
    retry: 0,
  });
  const conceptQuery = useQuery({
    queryKey: ["knowledge", "concepts"],
    queryFn: knowledge.concepts,
    staleTime: 10 * 60_000,
  });
  const singleConcept = useQuery({
    queryKey: ["knowledge", "concept", conceptParam],
    queryFn: () => knowledge.concept(conceptParam as string),
    enabled: Boolean(conceptParam),
    retry: 0,
  });

  const tree = treeQuery.data;
  const nodes = useMemo(() => (tree ? flatten(tree.tree) : new Map<string, KnowledgeNode>()), [tree]);
  const node = selectedId ? nodes.get(selectedId) : null;
  const trail = tree && selectedId ? pathTo(tree.tree, selectedId) : [];
  const visibleIds = useMemo(
    () => (tree && filter.trim().length >= 2 ? filterTree(tree.tree, filter.trim().toLowerCase()) : undefined),
    [tree, filter],
  );

  useEffect(() => {
    if (!tree) return;
    setExpanded(new Set([tree.tree.id]));
    setSelectedId(tree.tree.id);
    setHistory([]);
  }, [tree?.input_digest, tree?.object]);

  useEffect(() => {
    if (objectParam && objectParam !== submitted) {
      setSubmitted(objectParam);
      setIdentifier(objectParam);
    }
  }, [objectParam]);

  const expandAll = () => {
    if (!tree) return;
    const ids = new Set<string>();
    collectIds(tree.tree, ids);
    setExpanded(ids);
  };
  const collapseAll = () => {
    if (!tree) return;
    setExpanded(new Set([tree.tree.id]));
    setSelectedId(tree.tree.id);
  };
  const toggle = (id: string) => {
    setExpanded((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };
  const select = (target: KnowledgeNode) => {
    if (selectedId && selectedId !== target.id) {
      setHistory((current) => [...current.slice(-24), selectedId]);
    }
    setSelectedId(target.id);
  };
  const back = () => {
    const previous = history[history.length - 1];
    if (!previous) return;
    setHistory((current) => current.slice(0, -1));
    setSelectedId(previous);
  };
  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    const value = identifier.trim();
    if (!value) return;
    setSubmitted(value);
    setParams({ object: value });
    setFilter("");
  };

  return (
    <>
      <PageHeader
        eyebrow="Knowledge system · progressive disclosure"
        title="Branch from a simple idea to the exact calculation"
        description="Start with one node. Open only the branches you need. Every value is read from the same computation profile that feeds the research snapshot, so the simple view and the scientific view can never disagree."
        actions={
          <form className="flex gap-1.5" onSubmit={submit}>
            <input
              className="input !w-[190px]"
              value={identifier}
              onChange={(event) => setIdentifier(event.target.value)}
              placeholder="Asteroid, e.g. 433"
              aria-label="Asteroid identifier"
            />
            <button type="submit" className="btn btn-primary">
              <ListTree size={14} /> Build tree
            </button>
          </form>
        }
      />

      {conceptParam && (
        <div className="mb-4">
          <Panel className="!p-5">
            <div className="flex items-center justify-between gap-2">
              <div className="label">Concept · {singleConcept.data?.category ?? "explanation"}</div>
              <Link to="/learn" className="text-[11px]" style={{ color: "var(--accent)" }}>
                Close concept
              </Link>
            </div>
            {singleConcept.isLoading && <Spinner label="Loading explanation" />}
            {singleConcept.error && <ErrorBox error={singleConcept.error} />}
            {singleConcept.data && <ConceptDetail concept={singleConcept.data} />}
          </Panel>
        </div>
      )}

      {!conceptParam && !submitted && (
        <Panel>
          <EmptyState
            title="Choose a starting point"
            description="Enter an asteroid identifier above, or open a concept below."
          />
        </Panel>
      )}

      {treeQuery.isLoading && <Panel><Spinner label={`Building the tree for ${submitted}`} /></Panel>}
      {treeQuery.error && (
        <Panel>
          <p className="mb-2 text-[12px]" style={{ color: "var(--muted)" }}>
            Tree unavailable for “{submitted}”. Try a designation such as 433, or a named NHATS candidate.
          </p>
          <ErrorBox error={treeQuery.error} />
        </Panel>
      )}

      {tree && (
        <div className="grid gap-3 xl:grid-cols-[minmax(0,1.15fr)_minmax(0,0.85fr)]">
          <Panel className="!p-4">
            <div className="mb-3 flex flex-wrap items-center gap-2">
              <div className="mr-auto">
                <div className="label">Interactive tree</div>
                <div className="font-display text-[15px] font-semibold">{tree.identity.full_name || tree.object}</div>
                <div className="text-[10.5px]" style={{ color: "var(--faint)" }}>
                  {tree.identity.classification || "near-Earth object"} · profile {tree.input_digest.slice(0, 12)}
                </div>
              </div>
              <button type="button" className="btn !px-2 !py-1 text-[11px]" onClick={expandAll}>
                <PlusSquare size={12} /> Expand all
              </button>
              <button type="button" className="btn !px-2 !py-1 text-[11px]" onClick={collapseAll}>
                <MinusSquare size={12} /> Collapse all
              </button>
            </div>

            <div className="relative mb-2">
              <Search size={13} className="absolute left-2.5 top-1/2 -translate-y-1/2" style={{ color: "var(--faint)" }} />
              <input
                className="input !py-1.5 !pl-8 text-xs"
                value={filter}
                onChange={(event) => setFilter(event.target.value)}
                placeholder="Search within this tree…"
                aria-label="Search within the knowledge tree"
              />
            </div>
            <div className="mb-2 flex flex-wrap items-center gap-2 text-[10.5px]" style={{ color: "var(--faint)" }}>
              <span>{nodes.size} nodes</span>
              {visibleIds && <span>· {visibleIds.size} match the filter</span>}
              <span>· Tab to a row, Enter to open, arrow keys to expand or collapse</span>
            </div>

            <div className="max-h-[68vh] overflow-y-auto scroll-thin pr-1">
              <KnowledgeTree
                root={tree.tree}
                expanded={expanded}
                selectedId={selectedId}
                onToggle={toggle}
                onSelect={select}
                visibleIds={visibleIds}
                filterActive={Boolean(visibleIds)}
              />
            </div>
          </Panel>

          <div className="space-y-3">
            <Panel className="!p-4">
              <div className="mb-2 flex flex-wrap items-center gap-1.5 text-[10.5px]" style={{ color: "var(--faint)" }}>
                {trail.map((step, index) => (
                  <span key={step.id} className="flex items-center gap-1.5">
                    {index > 0 && <ChevronRight size={10} aria-hidden />}
                    <button
                      type="button"
                      onClick={() => step.id !== selectedId && select(step)}
                      className="underline decoration-dotted underline-offset-2"
                      style={{ color: index === trail.length - 1 ? "var(--text)" : "var(--muted)" }}
                    >
                      {step.label}
                    </button>
                  </span>
                ))}
                {history.length > 0 && (
                  <button
                    type="button"
                    onClick={back}
                    className="btn ml-auto !px-2 !py-1 text-[10.5px]"
                    aria-label="Back to the previous branch"
                  >
                    <ArrowLeft size={11} /> Back
                  </button>
                )}
              </div>

              {node ? (
                <NodeDetail node={node} />
              ) : (
                <p className="text-[12px]" style={{ color: "var(--muted)" }}>
                  Select a branch to read its explanation, value, formula and source.
                </p>
              )}
            </Panel>

            <Panel className="!p-4">
              <div className="label mb-1.5">Scientific detail is preserved</div>
              <p className="text-[11.5px] leading-relaxed" style={{ color: "var(--muted)" }}>
                Level 1 is the plain statement. Level 2 is the branch and its value. Level 3
                is the definition, formula, source, assumptions and validation status.
                Collapsing a branch hides text only; it never removes data.
              </p>
              <div className="mt-2">
                <NodeLinks
                  links={[
                    { label: "Full computation profile", href: `/learn?object=${encodeURIComponent(tree.object)}&detail=1` },
                    { label: "Methodology", href: "/methodology" },
                    { label: "Data and audit", href: "/data-audit" },
                  ]}
                />
              </div>
            </Panel>
          </div>
        </div>
      )}

      {conceptQuery.data && (
        <section className="mt-4">
          <div className="mb-2 flex items-end justify-between">
            <div>
              <div className="label">Concept index</div>
              <h2 className="font-display text-[15px] font-semibold">All {conceptQuery.data.count} explained terms</h2>
            </div>
            <Link to="/search" className="text-[11px]" style={{ color: "var(--accent)" }}>Search everything</Link>
          </div>
          <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
            {conceptQuery.data.concepts.map((concept) => (
              <Link
                key={concept.id}
                to={`/learn?concept=${concept.id}`}
                className="rounded-lg border p-2.5 transition hover:bg-[var(--surface-hover)]"
                style={{ borderColor: "var(--border)", background: "var(--surface)" }}
              >
                <span className="flex items-center justify-between gap-2">
                  <span className="text-[12px] font-medium">{concept.term}</span>
                  <span className="text-[9px] uppercase tracking-wide" style={{ color: "var(--faint)" }}>{concept.category}</span>
                </span>
                <span className="mt-0.5 block text-[11px] leading-snug" style={{ color: "var(--muted)" }}>{concept.plain}</span>
              </Link>
            ))}
          </div>
        </section>
      )}

      <div className="mt-4">
      <Note>
        The tree does not store its own science. It reads the computation profile, which
        records the formula, input values, units, assumptions, validation status and
        source of each value. Expanding or collapsing a branch has no effect on results.
      </Note>
      </div>
    </>
  );
}

function ConceptDetail({ concept }: { concept: Concept }) {
  return (
    <div className="mt-2">
      <h2 className="font-display text-lg font-semibold">{concept.term}</h2>
      <p className="mt-1 text-[13px] leading-relaxed" style={{ color: "var(--muted)" }}>{concept.plain}</p>
      <dl className="mt-3 grid gap-2 sm:grid-cols-2">
        <div>
          <dt className="label mb-0.5">Technical definition</dt>
          <dd className="text-[12px] leading-relaxed" style={{ color: "var(--muted)" }}>{concept.technical}</dd>
        </div>
        <div>
          <dt className="label mb-0.5">Source and reliability</dt>
          <dd className="text-[12px] leading-relaxed" style={{ color: "var(--muted)" }}>{concept.source}</dd>
          <dd className="mt-1.5 text-[11px]" style={{ color: "var(--faint)" }}>
            Also appears in <Link to={concept.page} className="underline" style={{ color: "var(--accent)" }}>the workspace</Link>.
          </dd>
        </div>
      </dl>
      {concept.formula && (
        <div className="mt-3">
          <div className="label mb-1">Mathematical definition</div>
          <pre className="overflow-x-auto rounded-lg border p-2.5 text-[12px]" style={{ borderColor: "var(--border)", background: "var(--surface-2)" }}>
            <code>{concept.formula}</code>
          </pre>
        </div>
      )}
    </div>
  );
}

function NodeDetail({ node }: { node: KnowledgeNode }) {
  const hasValue = node.value !== null && node.value !== undefined && node.value !== "";
  return (
    <div>
      <div className="flex flex-wrap items-center gap-2">
        <span className="label">Level {node.level}</span>
        <span className="rounded px-1.5 py-0.5 text-[9px] uppercase tracking-wide" style={{ background: "var(--surface-3)", color: "var(--faint)" }}>
          {node.level === 1 ? "Understand" : node.level === 2 ? "Explore" : "Scientific detail"}
        </span>
        {node.status && <span className="text-[10px]" style={{ color: "var(--faint)" }}>Status · {node.status}</span>}
      </div>
      <h2 className="mt-1 font-display text-lg font-semibold leading-tight">{node.label}</h2>
      <p className="mt-1 text-[12.5px] leading-relaxed" style={{ color: "var(--muted)" }}>{node.summary}</p>

      {hasValue && (
        <div className="mt-2 rounded-lg border p-2.5" style={{ borderColor: "var(--border)", background: "var(--surface-2)" }}>
          <div className="label mb-0.5">Value on record</div>
          <div className="metric text-[16px]" style={{ color: "var(--accent)" }}>
            {String(node.value)}{node.unit ? ` ${node.unit}` : ""}
          </div>
        </div>
      )}

      {node.detail && <p className="mt-2 text-[11.5px] leading-relaxed" style={{ color: "var(--faint)" }}>{node.detail}</p>}

      {node.formula && (
        <div className="mt-2">
          <div className="label mb-1">Formula</div>
          <pre className="overflow-x-auto rounded-lg border p-2.5 text-[11.5px]" style={{ borderColor: "var(--border)", background: "var(--surface-2)" }}>
            <code>{node.formula}</code>
          </pre>
        </div>
      )}

      {node.source && (
        <div className="mt-2 text-[11px] leading-relaxed" style={{ color: "var(--faint)" }}>
          <span className="label mr-1">Source</span> {node.source}
        </div>
      )}

      {node.concept_id && (
        <div className="mt-2 text-[11.5px]" style={{ color: "var(--muted)" }}>
          Read the concept: <Explain conceptId={node.concept_id} />
        </div>
      )}

      {node.children.length > 0 && (
        <div className="mt-3">
          <div className="label mb-1">Branches</div>
          <ul className="space-y-1">
            {node.children.map((child) => (
              <li key={child.id} className="flex items-start gap-1.5 text-[11.5px]" style={{ color: "var(--muted)" }}>
                <CornerDownRight size={11} className="mt-0.5 shrink-0" style={{ color: "var(--faint)" }} aria-hidden />
                {child.label}
              </li>
            ))}
          </ul>
        </div>
      )}

      {node.links.length > 0 && (
        <div className="mt-3">
          <div className="label mb-1.5">Related</div>
          <NodeLinks links={node.links} />
        </div>
      )}
    </div>
  );
}
