import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowUpRight,
  Bot,
  Database,
  Eraser,
  Loader2,
  Send,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { PageHeader, Panel } from "../components/ui";
import {
  intelligence,
  type IntelligenceAnswer,
  type IntelligenceMode,
} from "../lib/intelligence";

const MODE_COPY: Record<IntelligenceMode, { label: string; text: string }> = {
  simple: { label: "Simple", text: "Plain language. No formulas." },
  scientific: { label: "Scientific", text: "Values, units and relationships." },
  research: { label: "Research", text: "Formulas, sources and limits." },
};

interface Entry {
  question: string;
  mode: IntelligenceMode;
  answer: IntelligenceAnswer;
}

const STORE_KEY = "khagolanvesh:intelligence:history";

function readHistory(): Entry[] {
  try {
    const parsed = JSON.parse(localStorage.getItem(STORE_KEY) || "[]");
    return Array.isArray(parsed) ? parsed.slice(-12) : [];
  } catch {
    return [];
  }
}

export default function Intelligence() {
  const [mode, setMode] = useState<IntelligenceMode>("scientific");
  const [question, setQuestion] = useState("");
  const [entries, setEntries] = useState<Entry[]>(() => readHistory());
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement>(null);

  const { data: meta } = useQuery({
    queryKey: ["intelligence", "meta"],
    queryFn: intelligence.meta,
    staleTime: 10 * 60_000,
  });

  useEffect(() => {
    try {
      localStorage.setItem(STORE_KEY, JSON.stringify(entries.slice(-12)));
    } catch {
      /* storage unavailable: the conversation stays in memory */
    }
  }, [entries]);

  const suggestions = useMemo(() => meta?.suggested_questions ?? [], [meta]);

  const submit = async (text: string, nextMode: IntelligenceMode = mode) => {
    const value = text.trim();
    if (value.length < 2 || busy) return;
    setBusy(true);
    setError(null);
    try {
      const answer = await intelligence.ask(value, nextMode);
      setEntries((current) => [...current, { question: value, mode: nextMode, answer }]);
      setQuestion("");
      window.setTimeout(() => endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" }), 50);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <PageHeader
        eyebrow="KHAGOLANVESH Intelligence"
        title="Ask the platform, not a generic chatbot"
        description="This guide answers from the live catalogue, the computation profile, the calculation registry and the recorded experiments. Every answer links to the record it used and states its limits."
        actions={
          <button
            type="button"
            className="btn"
            onClick={() => setEntries([])}
            disabled={entries.length === 0}
          >
            <Eraser size={14} /> Clear conversation
          </button>
        }
      />

      <div className="grid gap-3 xl:grid-cols-[minmax(0,1fr)_320px]">
        <Panel className="!p-0">
          <div className="border-b p-4" style={{ borderColor: "var(--border)" }}>
            <div className="flex flex-wrap gap-1.5" role="tablist" aria-label="Explanation mode">
              {(Object.keys(MODE_COPY) as IntelligenceMode[]).map((key) => (
                <button
                  key={key}
                  type="button"
                  role="tab"
                  aria-selected={mode === key}
                  className="rounded-lg border px-2.5 py-1.5 text-[12px] transition"
                  style={{
                    borderColor: mode === key ? "var(--accent)" : "var(--border)",
                    background: mode === key ? "var(--surface-2)" : "transparent",
                    color: mode === key ? "var(--text)" : "var(--muted)",
                  }}
                  onClick={() => setMode(key)}
                >
                  <span className="block font-medium">{MODE_COPY[key].label}</span>
                  <span className="block text-[10px]" style={{ color: "var(--faint)" }}>
                    {MODE_COPY[key].text}
                  </span>
                </button>
              ))}
            </div>
          </div>

          <div className="max-h-[56vh] space-y-3 overflow-y-auto scroll-thin p-4">
            {entries.length === 0 && (
              <div className="rounded-xl border p-4" style={{ borderColor: "var(--border)", background: "var(--surface-2)" }}>
                <div className="flex items-center gap-2 text-[12px] font-medium">
                  <Bot size={14} style={{ color: "var(--accent)" }} /> How this works
                </div>
                <p className="mt-1 text-[12px] leading-relaxed" style={{ color: "var(--muted)" }}>
                  Ask for an asteroid, a concept, an experiment or a page. I read the platform
                  records, then I show the source and the link. I do not guess a missing value.
                </p>
                <div className="mt-2 grid gap-1.5 sm:grid-cols-2">
                  {suggestions.slice(0, 6).map((item) => (
                    <button
                      key={item}
                      type="button"
                      className="rounded-lg border px-2 py-1.5 text-left text-[11.5px] transition hover:bg-[var(--surface-hover)]"
                      style={{ borderColor: "var(--border)" }}
                      onClick={() => submit(item)}
                    >
                      {item}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {entries.map((entry, index) => (
              <div key={`${entry.question}-${index}`} className="space-y-2">
                <div className="ml-auto w-fit max-w-[85%] rounded-xl px-3 py-2 text-[12.5px]" style={{ background: "var(--accent)", color: "var(--on-accent)" }}>
                  {entry.question}
                </div>
                <AnswerCard entry={entry} onFollowUp={(text) => submit(text, entry.mode)} />
              </div>
            ))}

            {busy && (
              <div className="flex items-center gap-2 text-[12px]" style={{ color: "var(--muted)" }}>
                <Loader2 size={14} className="animate-spin" /> Reading the platform records…
              </div>
            )}
            {error && (
              <div className="rounded-lg border px-3 py-2 text-[12px]" style={{ borderColor: "color-mix(in srgb, var(--error) 40%, transparent)", color: "var(--error)" }}>
                {error}
              </div>
            )}
            <div ref={endRef} />
          </div>

          <form
            className="flex gap-2 border-t p-3"
            style={{ borderColor: "var(--border)" }}
            onSubmit={(event) => {
              event.preventDefault();
              void submit(question);
            }}
          >
            <input
              className="input"
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              placeholder="Ask about an asteroid, eccentricity, Pareto, E3…"
              aria-label="Ask KHAGOLANVESH Intelligence"
            />
            <button type="submit" className="btn btn-primary" disabled={busy || question.trim().length < 2}>
              <Send size={14} /> Ask
            </button>
          </form>
        </Panel>

        <div className="space-y-3">
          <Panel className="!p-4">
            <div className="flex items-center gap-1.5 text-[12px] font-medium">
              <ShieldCheck size={13} style={{ color: "var(--success)" }} /> Reliability contract
            </div>
            <ul className="mt-2 space-y-1.5 text-[11.5px] leading-relaxed" style={{ color: "var(--muted)" }}>
              <li>• Values come from the catalogue and computation profile.</li>
              <li>• Concepts come from the documented registry.</li>
              <li>• Every answer lists the records it used.</li>
              <li>• A missing value is reported as missing.</li>
              <li>• No experiment is called complete without evidence.</li>
            </ul>
            {meta && (
              <p className="mt-2 text-[10.5px] leading-relaxed" style={{ color: "var(--faint)" }}>
                Engine: {meta.engine_kind}. {meta.registries.concepts} concepts and{" "}
                {meta.registries.calculations} documented calculations are available.
              </p>
            )}
          </Panel>

          <Panel className="!p-4">
            <div className="flex items-center gap-1.5 text-[12px] font-medium">
              <Database size={13} style={{ color: "var(--accent)" }} /> Look at the record
            </div>
            <p className="mt-1 text-[11.5px] leading-relaxed" style={{ color: "var(--muted)" }}>
              The assistant complements the visual tools. Open the tree for structure, or the
              research studio for evidence and exports.
            </p>
            <div className="mt-2 flex flex-wrap gap-1.5">
              <Link to="/learn" className="btn !px-2 !py-1 text-[11px]">Knowledge tree</Link>
              <Link to="/research-studio" className="btn !px-2 !py-1 text-[11px]">Research studio</Link>
              <Link to="/downloads" className="btn !px-2 !py-1 text-[11px]">Download centre</Link>
            </div>
          </Panel>

          <Panel className="!p-4">
            <div className="flex items-center gap-1.5 text-[12px] font-medium">
              <Sparkles size={13} style={{ color: "var(--accent-2)" }} /> Try a mode
            </div>
            <p className="mt-1 text-[11.5px] leading-relaxed" style={{ color: "var(--muted)" }}>
              Ask the same question in Simple, Scientific and Research mode. The answer keeps
              the same facts and adds the formula, source and limits.
            </p>
          </Panel>
        </div>
      </div>
    </>
  );
}

function AnswerCard({ entry, onFollowUp }: { entry: Entry; onFollowUp: (text: string) => void }) {
  const { answer } = entry;
  return (
    <div className="w-fit max-w-[92%] rounded-xl border p-3" style={{ borderColor: "var(--border)", background: "var(--surface)" }}>
      <div className="flex flex-wrap items-center gap-2 text-[10px] uppercase tracking-wide" style={{ color: "var(--faint)" }}>
        <span style={{ color: "var(--accent)" }}>{MODE_COPY[entry.mode].label} mode</span>
        <span>·</span>
        <span>{answer.intent.replace("-", " ")}</span>
        <span>·</span>
        <span>{answer.engine}</span>
      </div>
      <div className="mt-1.5 space-y-1.5">
        {answer.answer.map((line, index) => (
          <p key={index} className="text-[12.5px] leading-relaxed" style={{ color: index === 0 ? "var(--text)" : "var(--muted)" }}>
            {line}
          </p>
        ))}
      </div>

      {answer.citations.length > 0 && (
        <div className="mt-2 flex flex-wrap gap-1.5">
          {answer.citations.map((citation) => (
            <Link
              key={citation.href + citation.label}
              to={citation.href}
              className="inline-flex items-center gap-1 rounded-lg border px-2 py-1 text-[10.5px] transition hover:bg-[var(--surface-hover)]"
              style={{ borderColor: "var(--border)", color: "var(--accent)" }}
            >
              {citation.label} <ArrowUpRight size={10} />
            </Link>
          ))}
        </div>
      )}

      <details className="mt-2">
        <summary className="cursor-pointer text-[10.5px]" style={{ color: "var(--faint)" }}>
          Data used in this answer
        </summary>
        <pre className="mt-1 max-h-40 overflow-auto rounded-md border p-2 text-[10px]" style={{ borderColor: "var(--border)", background: "var(--surface-2)" }}>
{JSON.stringify(answer.data, null, 2)}
        </pre>
        <p className="mt-1 text-[10px] leading-relaxed" style={{ color: "var(--faint)" }}>
          {answer.disclaimer}
        </p>
      </details>

      <div className="mt-2 flex flex-wrap gap-1.5">
        {["Explain this in simple mode", "Show me the source", "What does the ranking mean?"].map((followUp) => (
          <button
            key={followUp}
            type="button"
            className="rounded border px-1.5 py-0.5 text-[10px] transition hover:bg-[var(--surface-hover)]"
            style={{ borderColor: "var(--border)", color: "var(--faint)" }}
            onClick={() => onFollowUp(followUp)}
          >
            {followUp}
          </button>
        ))}
      </div>
    </div>
  );
}
