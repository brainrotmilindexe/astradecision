import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Info, X } from "lucide-react";
import { knowledge } from "../lib/knowledge";

/** Contextual explanation control.
 *
 *  Wrap any technical term to get a plain explanation, the technical
 *  definition, the formula and the source, without leaving the page. The text
 *  comes from the same concept registry that feeds search and the knowledge
 *  tree, so explanations cannot drift from each other.
 */
export function Explain({
  conceptId,
  children,
  className,
}: {
  conceptId: string;
  children?: React.ReactNode;
  className?: string;
}) {
  const [open, setOpen] = useState(false);
  const wrapper = useRef<HTMLSpanElement>(null);
  const { data } = useQuery({
    queryKey: ["knowledge", "concepts"],
    queryFn: knowledge.concepts,
    staleTime: 10 * 60_000,
  });
  const concept = data?.concepts.find((item) => item.id === conceptId);

  useEffect(() => {
    if (!open) return;
    const onOutside = (event: MouseEvent | TouchEvent) => {
      if (wrapper.current && !wrapper.current.contains(event.target as Node)) setOpen(false);
    };
    const onEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onOutside);
    document.addEventListener("touchstart", onOutside);
    document.addEventListener("keydown", onEscape);
    return () => {
      document.removeEventListener("mousedown", onOutside);
      document.removeEventListener("touchstart", onOutside);
      document.removeEventListener("keydown", onEscape);
    };
  }, [open]);

  return (
    <span ref={wrapper} className={`relative inline-flex items-center gap-1 ${className ?? ""}`}>
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        aria-expanded={open}
        aria-label={`Explain ${concept?.term ?? conceptId}`}
        className="inline-flex items-center gap-1 text-left underline decoration-dotted underline-offset-4 transition hover:text-[var(--accent)]"
        style={{ color: "inherit" }}
      >
        {children ?? concept?.term ?? conceptId}
        <Info size={11} aria-hidden style={{ color: "var(--faint)" }} />
      </button>
      {open && (
        <span
          role="dialog"
          aria-label={concept?.term ?? "Explanation"}
          className="absolute left-0 top-full z-40 mt-1.5 block w-[320px] max-w-[calc(100vw-2.5rem)] rounded-xl border p-3 text-left"
          style={{
            background: "var(--surface)",
            borderColor: "var(--border)",
            boxShadow: "var(--shadow)",
            color: "var(--text)",
          }}
        >
          <span className="flex items-start justify-between gap-2">
            <span className="font-display text-[13px] font-semibold">
              {concept?.term ?? conceptId}
            </span>
            <button
              type="button"
              onClick={() => setOpen(false)}
              aria-label="Close explanation"
              className="rounded p-0.5"
              style={{ color: "var(--faint)" }}
            >
              <X size={12} />
            </button>
          </span>
          {concept ? (
            <>
              <span className="mt-1.5 block text-[12px] leading-relaxed" style={{ color: "var(--muted)" }}>
                {concept.plain}
              </span>
              <span className="mt-2 block text-[11px] leading-relaxed" style={{ color: "var(--faint)" }}>
                {concept.technical}
              </span>
              {concept.formula && (
                <code
                  className="mt-2 block overflow-x-auto rounded-md border px-2 py-1.5 text-[11px]"
                  style={{ borderColor: "var(--border)", background: "var(--surface-2)" }}
                >
                  {concept.formula}
                </code>
              )}
              <span className="mt-2 block text-[10px] leading-relaxed" style={{ color: "var(--faint)" }}>
                Source: {concept.source}
              </span>
              <Link
                to={`/learn?concept=${concept.id}`}
                onClick={() => setOpen(false)}
                className="mt-2 inline-block text-[11px] font-medium"
                style={{ color: "var(--accent)" }}
              >
                Open the full explanation →
              </Link>
            </>
          ) : (
            <span className="mt-2 block text-[11px]" style={{ color: "var(--faint)" }}>
              Explanation is loading.
            </span>
          )}
        </span>
      )}
    </span>
  );
}
