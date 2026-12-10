import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Check, ChevronLeft, ChevronRight, Palette, RotateCcw, Shuffle } from "lucide-react";
import clsx from "clsx";
import { THEMES, THEMES_BY_ID } from "../theme/themes";
import type { ThemeId } from "../theme/themes";
import type { ThemeMode } from "../theme/themeManager";

/** Compact theme control for the application header.
 *
 *  Shows the current theme, steps to the previous or next theme, offers a
 *  random theme and links to the full gallery of 100. Automatic selection can
 *  be resumed here. The gallery is the place to browse and preview.
 */
export function ThemeSelector({
  theme,
  mode,
  onSelect,
  onResume,
  onCycle,
  onRandom,
}: {
  theme: ThemeId;
  mode: ThemeMode;
  onSelect: (id: ThemeId) => void;
  onResume: () => void;
  onCycle?: (direction: 1 | -1) => void;
  onRandom?: () => void;
}) {
  const [open, setOpen] = useState(false);
  const wrapper = useRef<HTMLDivElement>(null);
  const active = THEMES_BY_ID[theme] ?? THEMES[0];

  useEffect(() => {
    if (!open) return;
    const closeOnOutside = (event: MouseEvent | TouchEvent) => {
      if (wrapper.current && !wrapper.current.contains(event.target as Node)) setOpen(false);
    };
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", closeOnOutside);
    document.addEventListener("touchstart", closeOnOutside);
    document.addEventListener("keydown", closeOnEscape);
    return () => {
      document.removeEventListener("mousedown", closeOnOutside);
      document.removeEventListener("touchstart", closeOnOutside);
      document.removeEventListener("keydown", closeOnEscape);
    };
  }, [open]);

  const cycle = (direction: 1 | -1) => {
    if (onCycle) onCycle(direction);
    else {
      const index = THEMES.findIndex((entry) => entry.id === theme);
      const next = THEMES[(index + direction + THEMES.length) % THEMES.length];
      onSelect(next.id);
    }
  };

  return (
    <div className="relative" ref={wrapper}>
      <div className="flex items-center">
        <button
          type="button"
          className="btn min-h-[34px] !gap-2 !px-2.5 !py-1.5 text-xs sm:min-h-0"
          onClick={() => setOpen((current) => !current)}
          aria-haspopup="dialog"
          aria-expanded={open}
          aria-label={`Visual theme: ${active.name}. Open theme controls`}
          title={`Theme · ${active.name}`}
        >
          <span
            className="h-3.5 w-3.5 rounded-full border"
            style={{ background: active.tokens.accent, borderColor: "var(--border-strong)" }}
            aria-hidden
          />
          <span className="hidden max-w-[140px] truncate lg:inline">{active.name}</span>
          <Palette size={13} className="lg:hidden" />
        </button>
      </div>

      {open && (
        <div
          role="dialog"
          aria-label="Theme controls"
          className="absolute right-0 z-40 mt-2 w-[300px] max-w-[calc(100vw-2rem)] overflow-hidden rounded-xl border p-3"
          style={{ background: "var(--surface)", borderColor: "var(--border)", boxShadow: "var(--shadow)" }}
        >
          <div className="label pb-2">Visual theme</div>
          <div
            className="mb-2 overflow-hidden rounded-lg border p-2.5"
            style={{ background: active.tokens.bg, borderColor: active.tokens.border }}
          >
            <div className="flex items-center justify-between gap-2">
              <span className="text-[12.5px] font-semibold" style={{ color: active.tokens.text }}>
                {active.name}
              </span>
              <span className="text-[10px] uppercase tracking-wide" style={{ color: active.tokens.faint }}>
                {active.mode}
              </span>
            </div>
            <div className="mt-2 flex gap-1" aria-hidden>
              {[active.tokens.accent, active.tokens.accent2, active.tokens.accent3, active.tokens.info, active.tokens.warning].map(
                (colour) => (
                  <span key={colour} className="h-2.5 flex-1 rounded-sm" style={{ background: colour }} />
                ),
              )}
            </div>
            <div className="mt-2 flex gap-1" aria-hidden>
              <span className="h-6 flex-1 rounded" style={{ background: active.tokens.surface }} />
              <span className="h-6 flex-1 rounded" style={{ background: active.tokens.surface2 }} />
            </div>
            <div className="mt-1.5 text-[10px]" style={{ color: active.tokens.faint }}>
              {active.family}
            </div>
          </div>

          <div className="mb-2 grid grid-cols-[1fr_1fr_auto] gap-1.5">
            <button type="button" className="btn !px-2 !py-1.5 text-xs" onClick={() => cycle(-1)}>
              <ChevronLeft size={13} aria-hidden /> Previous
            </button>
            <button type="button" className="btn !px-2 !py-1.5 text-xs" onClick={() => cycle(1)}>
              Next <ChevronRight size={13} aria-hidden />
            </button>
            <button
              type="button"
              className="btn !px-2 !py-1.5 text-xs"
              onClick={onRandom}
              aria-label="Random theme"
              title="Random theme that is not recent"
            >
              <Shuffle size={13} aria-hidden />
            </button>
          </div>

          <Link
            to="/themes"
            onClick={() => setOpen(false)}
            className="mb-2 flex items-center justify-center gap-1.5 rounded-lg border px-2 py-1.5 text-[12px] transition hover:bg-[var(--surface-hover)]"
            style={{ borderColor: "var(--border)", color: "var(--text)" }}
          >
            <Palette size={13} aria-hidden /> Browse all 100 themes
          </Link>

          <button
            type="button"
            role="switch"
            aria-checked={mode === "auto"}
            onClick={() => {
              onResume();
              setOpen(false);
            }}
            className="flex w-full items-center gap-2 rounded-lg px-2 py-2 text-left text-[12px] transition hover:bg-[var(--surface-hover)]"
            style={{ color: mode === "auto" ? "var(--text)" : "var(--muted)" }}
          >
            <RotateCcw size={13} style={{ color: mode === "auto" ? "var(--accent)" : "var(--faint)" }} aria-hidden />
            <span className="flex-1">Automatic selection</span>
            {mode === "auto" && <Check size={13} style={{ color: "var(--accent)" }} aria-hidden />}
          </button>
          <p className="px-2 pb-0.5 text-[10px] leading-relaxed" style={{ color: "var(--faint)" }}>
            {mode === "auto"
              ? "Every fresh session takes the next theme. The last 12 are skipped."
              : "Your saved theme stays until you turn automatic selection back on."}
          </p>
        </div>
      )}
    </div>
  );
}
