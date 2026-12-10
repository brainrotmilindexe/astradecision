import { ChevronDown, ChevronRight, ExternalLink } from "lucide-react";
import type { KnowledgeNode } from "../lib/knowledge";

/** Vertical branching tree.
 *
 *  Branches render only when expanded, so the first view stays small. Every
 *  row is a real button: Tab reaches it, Enter or Space expands it, and the
 *  arrow keys move between parent and child. On narrow screens the same
 *  vertical tree is used with a hanging indent, never a wide horizontal map.
 */
export function KnowledgeTree({
  root,
  expanded,
  selectedId,
  onToggle,
  onSelect,
  visibleIds,
  filterActive,
}: {
  root: KnowledgeNode;
  expanded: Set<string>;
  selectedId: string | null;
  onToggle: (id: string) => void;
  onSelect: (node: KnowledgeNode) => void;
  visibleIds?: Set<string>;
  filterActive?: boolean;
}) {
  const nodes = [root];

  const isVisible = (node: KnowledgeNode) => !visibleIds || visibleIds.has(node.id);

  function renderNode(node: KnowledgeNode, depth: number): React.ReactNode {
    if (!isVisible(node)) return null;
    const hasChildren = node.children.length > 0;
    const isOpen = expanded.has(node.id) || Boolean(filterActive);
    const selected = selectedId === node.id;

    return (
      <li key={node.id} role="treeitem" aria-expanded={hasChildren ? isOpen : undefined}
          aria-selected={selected} aria-level={depth + 1}>
        <div
          className="group flex items-start gap-1 rounded-lg"
          style={{
            background: selected ? "var(--surface-2)" : "transparent",
            boxShadow: selected ? "inset 2px 0 0 var(--accent)" : "none",
          }}
        >
          <button
            type="button"
            onClick={() => hasChildren && onToggle(node.id)}
            aria-label={isOpen ? `Collapse ${node.label}` : `Expand ${node.label}`}
            aria-hidden={!hasChildren}
            tabIndex={hasChildren ? 0 : -1}
            className="mt-1.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-md transition hover:bg-[var(--surface-hover)]"
            style={{ color: hasChildren ? "var(--accent)" : "transparent" }}
          >
            {hasChildren ? (isOpen ? <ChevronDown size={14} /> : <ChevronRight size={14} />) : null}
          </button>
          <button
            type="button"
            onClick={() => {
              onSelect(node);
              if (hasChildren && !isOpen) onToggle(node.id);
            }}
            onKeyDown={(event) => {
              if (event.key === "ArrowRight" && hasChildren && !isOpen) {
                event.preventDefault();
                onToggle(node.id);
              } else if (event.key === "ArrowLeft" && hasChildren && isOpen) {
                event.preventDefault();
                onToggle(node.id);
              }
            }}
            className="min-w-0 flex-1 rounded-lg px-1.5 py-1.5 text-left transition hover:bg-[var(--surface-hover)]"
          >
            <span className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5">
              <span className="text-[12.5px] font-medium" style={{ color: "var(--text)" }}>
                {node.label}
              </span>
              <span
                className="rounded px-1 py-0.5 text-[9px] uppercase tracking-wide"
                style={{ background: "var(--surface-3)", color: "var(--faint)" }}
              >
                L{node.level}
              </span>
              {node.value !== null && node.value !== undefined && node.value !== "" && (
                <span className="metric text-[11px]" style={{ color: "var(--accent)" }}>
                  {formatValue(node.value)}
                  {node.unit ? ` ${node.unit}` : ""}
                </span>
              )}
              {node.status && (
                <span className="text-[9.5px]" style={{ color: "var(--faint)" }}>
                  {node.status}
                </span>
              )}
            </span>
            <span className="mt-0.5 block text-[11px] leading-snug" style={{ color: "var(--muted)" }}>
              {node.summary}
            </span>
          </button>
        </div>
        {hasChildren && isOpen && (
          <ul role="group" className="ml-3 border-l pl-2" style={{ borderColor: "var(--border)" }}>
            {node.children.map((child) => renderNode(child, depth + 1))}
          </ul>
        )}
      </li>
    );
  }

  return (
    <ul role="tree" aria-label="Knowledge tree" className="space-y-0.5">
      {nodes.map((node) => renderNode(node, 0))}
    </ul>
  );
}

function formatValue(value: string | number | boolean): string {
  if (typeof value === "number") {
    return Number.isInteger(value) ? String(value) : value.toPrecision(6).replace(/0+$/, "").replace(/\.$/, "");
  }
  if (typeof value === "boolean") return value ? "yes" : "no";
  return String(value);
}

export function NodeLinks({ links }: { links: { label: string; href: string }[] }) {
  if (links.length === 0) return null;
  return (
    <div className="flex flex-wrap gap-2">
      {links.map((link) => (
        <a key={link.href + link.label} href={link.href} className="btn !px-2.5 !py-1.5 text-xs">
          {link.label}
          <ExternalLink size={11} aria-hidden />
        </a>
      ))}
    </div>
  );
}
