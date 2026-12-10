import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Check, Palette, RotateCcw, Shuffle } from "lucide-react";
import clsx from "clsx";
import { useApp } from "../context/AppContext";
import { THEMES, type ThemeDefinition } from "../theme/themes";
import { getRecentThemes } from "../theme/themeManager";
import { PageHeader, Panel, Note } from "../components/ui";
import { api } from "../lib/api";

const FAMILIES = Array.from(new Set(THEMES.map((theme) => theme.family)));

/** Theme gallery: all 100 complete design systems, one card each.
 *
 *  A card shows the real tokens of its theme (background, surface, accents,
 *  display type and corner radius), so what you see is what you get. Selecting
 *  a card applies the theme immediately and saves it as the preference.
 */
export default function Themes() {
  const { theme, themeMode, setTheme, resumeAutoRotation, cycleTheme, randomTheme } = useApp();
  const [query, setQuery] = useState("");
  const [family, setFamily] = useState<string>("all");
  const [mode, setMode] = useState<"all" | "light" | "dark">("all");
  const [onlyRecent, setOnlyRecent] = useState(false);
  const recent = useMemo(() => getRecentThemes(), [theme]);
  const { data: health } = useQuery({ queryKey: ["status"], queryFn: api.status, enabled: false });

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return THEMES.filter((entry) => {
      if (family !== "all" && entry.family !== family) return false;
      if (mode !== "all" && entry.mode !== mode) return false;
      if (onlyRecent && !recent.includes(entry.id)) return false;
      if (!needle) return true;
      return (
        entry.name.toLowerCase().includes(needle) ||
        entry.family.toLowerCase().includes(needle) ||
        entry.description.toLowerCase().includes(needle)
      );
    });
  }, [query, family, mode, onlyRecent, recent]);

  return (
    <>
      <PageHeader
        eyebrow="Visual system · 100 themes"
        title="One library, one hundred complete identities"
        description="Every theme defines its own surfaces, text hierarchy, accents, semantic colours, chart palette, typography, corner radius and depth. Twenty visual families each carry five light models: Paper, Studio, Dusk, Night and Signal. No theme alters data or calculations."
        actions={
          <div className="flex flex-wrap gap-2">
            <button type="button" className="btn" onClick={() => cycleTheme(-1)}>Previous</button>
            <button type="button" className="btn" onClick={() => cycleTheme(1)}>Next</button>
            <button type="button" className="btn" onClick={randomTheme}>
              <Shuffle size={14} /> Random
            </button>
          </div>
        }
      />

      <div className="mb-4 grid gap-3 lg:grid-cols-[1fr_auto]">
        <Panel className="!p-4">
          <div className="flex flex-wrap items-end gap-3">
            <div className="min-w-[180px] flex-1">
              <label className="label mb-1 block" htmlFor="theme-search">Find a theme</label>
              <input
                id="theme-search"
                className="input"
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder="Name, family or description"
              />
            </div>
            <div>
              <label className="label mb-1 block" htmlFor="theme-family">Family</label>
              <select
                id="theme-family"
                className="input !w-auto"
                value={family}
                onChange={(event) => setFamily(event.target.value)}
              >
                <option value="all">All 20 families</option>
                {FAMILIES.map((name) => <option key={name} value={name}>{name}</option>)}
              </select>
            </div>
            <div>
              <label className="label mb-1 block" htmlFor="theme-mode">Light model</label>
              <select
                id="theme-mode"
                className="input !w-auto"
                value={mode}
                onChange={(event) => setMode(event.target.value as typeof mode)}
              >
                <option value="all">Light and dark</option>
                <option value="light">Light only</option>
                <option value="dark">Dark only</option>
              </select>
            </div>
            <label className="chip cursor-pointer select-none">
              <input
                type="checkbox"
                checked={onlyRecent}
                onChange={(event) => setOnlyRecent(event.target.checked)}
                className="mr-1"
              />
              Recent only
            </label>
          </div>
        </Panel>

        <Panel className="!p-4 lg:w-[300px]">
          <div className="label mb-1">Now showing</div>
          <div className="font-display text-sm font-semibold">{THEMES.find((entry) => entry.id === theme)?.name}</div>
          <div className="mt-1 text-[11px]" style={{ color: "var(--muted)" }}>
            {themeMode === "auto" ? "Automatic selection is on." : "Your saved preference is active."}
          </div>
          <div className="mt-2 flex flex-wrap gap-1.5">
            <button type="button" className="btn !px-2 !py-1 text-[11px]" onClick={randomTheme}>
              <Shuffle size={12} /> Random
            </button>
            <button
              type="button"
              className="btn !px-2 !py-1 text-[11px]"
              onClick={() => setTheme(theme)}
              disabled={themeMode === "manual"}
            >
              <Check size={12} /> Save this theme
            </button>
            <button type="button" className="btn !px-2 !py-1 text-[11px]" onClick={resumeAutoRotation}>
              <RotateCcw size={12} /> Automatic
            </button>
          </div>
        </Panel>
      </div>

      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <p className="text-[12px]" style={{ color: "var(--muted)" }}>
          {filtered.length} of {THEMES.length} themes
          {health?.has_data === false ? "" : ""}
        </p>
        <div className="flex flex-wrap gap-1.5">
          <span className="chip"><Palette size={12} /> 20 families</span>
          <span className="chip">50 light · 50 dark</span>
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4">
        {filtered.map((entry) => (
          <ThemeCard
            key={entry.id}
            entry={entry}
            active={entry.id === theme}
            recent={recent.includes(entry.id)}
            onSelect={() => setTheme(entry.id)}
          />
        ))}
      </div>
      {filtered.length === 0 && (
        <Panel className="mt-3">
          <p className="text-sm" style={{ color: "var(--muted)" }}>
            No theme matches those filters. Clear the search or choose another family.
          </p>
        </Panel>
      )}

      <div className="mt-4">
      <Note>
        Contrast is built into the token values: text and labels use lightness levels
        chosen for their own surface. Charts use five theme tokens. Selecting a theme
        changes presentation only; it never changes a number, a calculation or a saved
        preference in your research data.
      </Note>
      </div>
    </>
  );
}

function ThemeCard({
  entry,
  active,
  recent,
  onSelect,
}: {
  entry: ThemeDefinition;
  active: boolean;
  recent: boolean;
  onSelect: () => void;
}) {
  const t = entry.tokens;
  return (
    <button
      type="button"
      onClick={onSelect}
      aria-pressed={active}
      className={clsx(
        "group overflow-hidden rounded-xl border text-left transition",
        active ? "" : "hover:-translate-y-0.5",
      )}
      style={{
        borderColor: active ? "var(--accent)" : "var(--border)",
        background: t.bg,
        boxShadow: active ? "0 0 0 1px var(--accent)" : t.shadow,
        fontFamily: t.fonts.body,
      }}
    >
      <div className="p-3" style={{ background: t.bg }}>
        <div className="flex items-start justify-between gap-2">
          <span style={{ fontFamily: t.fonts.display, color: t.text }} className="text-[13px] font-semibold leading-snug">
            {entry.name}
          </span>
          <span
            className="shrink-0 rounded px-1.5 py-0.5 text-[9px] uppercase tracking-wide"
            style={{ background: t.surface2, color: t.muted }}
          >
            {entry.mode}
          </span>
        </div>
        <div
          className="mt-2 rounded-lg border p-2"
          style={{ background: t.surface, borderColor: t.border, borderRadius: t.radius }}
        >
          <div className="flex items-center justify-between gap-2">
            <span style={{ color: t.text, fontFamily: t.fonts.display }} className="text-[11px]">
              Orbital period
            </span>
            <span style={{ color: t.accent, fontFamily: t.fonts.mono }} className="text-[10.5px]">
              643.04 d
            </span>
          </div>
          <div className="mt-1.5 flex gap-1" aria-hidden>
            {t.chart.map((colour) => (
              <span key={colour} className="h-1.5 flex-1 rounded-sm" style={{ background: colour }} />
            ))}
          </div>
          <div className="mt-1.5 flex gap-1" aria-hidden>
            <span className="h-5 flex-1 rounded" style={{ background: t.surface2 }} />
            <span className="h-5 w-8 rounded" style={{ background: t.accent, borderRadius: t.radius }} />
          </div>
        </div>
      </div>
      <div
        className="flex items-center justify-between gap-2 border-t px-3 py-2"
        style={{ borderColor: t.border, background: t.surface }}
      >
        <span className="min-w-0">
          <span className="block truncate text-[10.5px]" style={{ color: t.text }}>{entry.family}</span>
          <span className="block truncate text-[9.5px]" style={{ color: t.faint }}>{entry.description}</span>
        </span>
        {active ? (
          <span className="flex items-center gap-1 text-[10px]" style={{ color: t.accent }}>
            <Check size={11} /> Active
          </span>
        ) : recent ? (
          <span className="text-[9px] uppercase tracking-wide" style={{ color: t.faint }}>Recent</span>
        ) : null}
      </div>
    </button>
  );
}
