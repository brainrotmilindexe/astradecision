import { useEffect, useRef, useState } from "react";
import { Check, RotateCcw, Palette } from "lucide-react";
import clsx from "clsx";
import { THEMES } from "../theme/themes";
import type { ThemeId } from "../theme/themes";
import type { ThemeMode } from "../theme/themeManager";

/** Compact theme selector for the application header.
 *
 *  Three named themes with a colour preview and a clear selected state, plus an
 *  option to resume the automatic rotation. Works in the mobile header too.
 */
export function ThemeSelector({
  theme,
  mode,
  onSelect,
  onResume,
}: {
  theme: ThemeId;
  mode: ThemeMode;
  onSelect: (id: ThemeId) => void;
  onResume: () => void;
}) {
  const [open, setOpen] = useState(false);
  const wrapper = useRef<HTMLDivElement>(null);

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

  const active = THEMES.find((entry) => entry.id === theme) ?? THEMES[0];

  return (
    <div className="relative" ref={wrapper}>
      <button
        type="button"
        className="btn min-h-[34px] !gap-2 !px-2.5 !py-1.5 text-xs sm:min-h-0"
        onClick={() => setOpen((current) => !current)}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label={`Colour theme: ${active.name}. Open theme selector`}
        title={`Theme · ${active.name}`}
      >
        <span className="flex items-center gap-0.5" aria-hidden>
          <span className="h-3 w-3 rounded-full" style={{ background: active.preview.accent }} />
          <span className="h-3 w-3 rounded-full" style={{ background: active.preview.accent2 }} />
        </span>
        <span className="hidden sm:inline">{active.name}</span>
        <Palette size={13} className="sm:hidden" />
      </button>

      {open && (
        <div
          role="menu"
          aria-label="Theme selection"
          className="absolute left-0 z-40 mt-2 w-[262px] max-w-[calc(100vw-2rem)] overflow-hidden rounded-xl border p-1.5 sm:left-auto sm:right-0"
          style={{ background: "var(--surface)", borderColor: "var(--border)", boxShadow: "var(--shadow)" }}
        >
          <div className="label px-2 pb-1.5 pt-1">Appearance</div>
          {THEMES.map((option) => {
            const selected = option.id === theme;
            return (
              <button
                key={option.id}
                type="button"
                role="menuitemradio"
                aria-checked={selected}
                onClick={() => {
                  onSelect(option.id);
                  setOpen(false);
                }}
                className={clsx(
                  "mb-1 flex w-full items-center gap-2.5 rounded-lg px-2 py-2 text-left transition",
                  selected ? "" : "hover:bg-[var(--surface-hover)]",
                )}
                style={{
                  background: selected ? "var(--surface-2)" : "transparent",
                  boxShadow: selected ? "inset 2px 0 0 var(--accent)" : "none",
                  border: `1px solid ${selected ? "var(--border-strong)" : "transparent"}`,
                }}
              >
                <span
                  className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md border"
                  style={{ background: option.preview.background, borderColor: "var(--border)" }}
                  aria-hidden
                >
                  <span className="flex flex-col gap-0.5">
                    <span className="h-1 w-3.5 rounded-sm" style={{ background: option.preview.accent }} />
                    <span className="h-1 w-3.5 rounded-sm" style={{ background: option.preview.accent2 }} />
                    <span className="h-1 w-3.5 rounded-sm" style={{ background: option.preview.surface }} />
                  </span>
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-[12.5px] font-medium" style={{ color: "var(--text)" }}>
                    {option.name}
                  </span>
                  <span className="block truncate text-[10px]" style={{ color: "var(--faint)" }}>
                    {option.tagline}
                  </span>
                </span>
                {selected && <Check size={14} style={{ color: "var(--accent)" }} aria-hidden />}
              </button>
            );
          })}

          <div className="my-1 border-t" style={{ borderColor: "var(--border)" }} />
          <button
            type="button"
            role="menuitemradio"
            aria-checked={mode === "auto"}
            onClick={() => {
              onResume();
              setOpen(false);
            }}
            className="flex w-full items-center gap-2 rounded-lg px-2 py-2 text-left text-[12px] transition hover:bg-[var(--surface-hover)]"
            style={{ color: mode === "auto" ? "var(--text)" : "var(--muted)" }}
          >
            <RotateCcw size={13} style={{ color: mode === "auto" ? "var(--accent)" : "var(--faint)" }} aria-hidden />
            <span className="flex-1">Resume automatic rotation</span>
            {mode === "auto" && <Check size={13} style={{ color: "var(--accent)" }} aria-hidden />}
          </button>
          <p className="px-2 pb-1 pt-0.5 text-[10px] leading-relaxed" style={{ color: "var(--faint)" }}>
            {mode === "auto"
              ? "Each new browser session uses the next theme in the sequence."
              : "Manual theme for this session. Rotation continues from the next new session."}
          </p>
        </div>
      )}
    </div>
  );
}
