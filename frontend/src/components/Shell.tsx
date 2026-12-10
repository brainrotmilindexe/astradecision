import { Suspense, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  Activity,
  Atom,
  BookOpen,
  Columns3,
  Compass,
  DatabaseZap,
  FileText,
  FlaskConical,
  Bot,
  BookMarked,
  Download,
  Globe2,
  LayoutDashboard,
  Menu,
  Orbit,
  Palette,
  Radar,
  ScatterChart,
  Search,
  SlidersHorizontal,
  TerminalSquare,
  TreePine,
  X,
} from "lucide-react";
import clsx from "clsx";
import { useApp } from "../context/AppContext";
import { relativeTime } from "../lib/format";
import { ThemeSelector } from "./ThemeSelector";
import { ErrorBoundary } from "./ErrorBoundary";

const NAV = [
  {
    group: "Start here",
    items: [
      { to: "/", label: "Home", icon: LayoutDashboard, blurb: "What this is, where to begin" },
      { to: "/learn", label: "Knowledge tree", icon: TreePine, blurb: "Branch to the science" },
      { to: "/search", label: "Search", icon: Search, blurb: "Everything, one query" },
      { to: "/themes", label: "Theme gallery", icon: Palette, blurb: "All 100 visual themes" },
      { to: "/intelligence", label: "Intelligence", icon: Bot, blurb: "Ask the grounded guide" },
      { to: "/glossary", label: "Glossary", icon: BookMarked, blurb: "Every term explained" },
      { to: "/downloads", label: "Download centre", icon: Download, blurb: "Data, files, citations, API" },
    ],
  },
  {
    group: "Near-Earth objects",
    items: [
      { to: "/catalog", label: "NEO catalogue", icon: Globe2, blurb: "SBDB orbital database" },
      { to: "/explore", label: "Relationship explorer", icon: ScatterChart, blurb: "Properties & population" },
      { to: "/orbits", label: "Orbit workspace", icon: Compass, blurb: "Compare up to six orbits" },
    ],
  },
  {
    group: "Mission intelligence",
    items: [
      { to: "/overview", label: "Overview", icon: LayoutDashboard, blurb: "Dataset & leaderboard" },
      { to: "/asteroids", label: "Asteroid explorer", icon: Orbit, blurb: "Search & inspect" },
      { to: "/tracker", label: "NEO tracker", icon: Radar, blurb: "Live close approaches" },
      { to: "/mission-lab", label: "Mission profile lab", icon: SlidersHorizontal, blurb: "Weights & scores" },
      { to: "/scenarios", label: "Scenario workspace", icon: FlaskConical, blurb: "Save, run, report" },
    ],
  },
  {
    group: "Analysis",
    items: [
      { to: "/trade-offs", label: "Trade-offs & Pareto", icon: ScatterChart, blurb: "Multi-objective" },
      { to: "/robustness", label: "Robustness lab", icon: Activity, blurb: "Monte Carlo" },
      { to: "/compare", label: "Candidate comparison", icon: Columns3, blurb: "Side by side" },
    ],
  },
  {
    group: "Research",
    items: [
      { to: "/data-audit", label: "Data & audit", icon: DatabaseZap, blurb: "Provenance" },
      { to: "/methodology", label: "Methodology", icon: BookOpen, blurb: "Equations & limits" },
      { to: "/research-studio", label: "Research studio", icon: Atom, blurb: "Compute, snapshot, publish" },
      { to: "/research", label: "Research & export", icon: FileText, blurb: "Reports & files" },
    ],
  },
  {
    group: "Operations",
    items: [{ to: "/pipeline", label: "Pipeline control", icon: TerminalSquare, blurb: "Acquire & jobs" }],
  },
];

function Logo() {
  return (
    <div className="flex items-center gap-3 px-5 py-5">
      <svg width="34" height="34" viewBox="0 0 40 40" fill="none" aria-hidden>
        <circle cx="20" cy="20" r="18" stroke="var(--border-strong)" strokeWidth="1" />
        <ellipse cx="20" cy="20" rx="18" ry="7" stroke="var(--accent)" strokeWidth="1.2" transform="rotate(-28 20 20)" />
        <ellipse cx="20" cy="20" rx="18" ry="7" stroke="var(--accent-2)" strokeWidth="1" transform="rotate(32 20 20)" opacity="0.7" />
        <circle cx="20" cy="20" r="4.6" fill="url(#g)" />
        <circle cx="34" cy="14" r="2" fill="var(--warning)" />
        <defs>
          <linearGradient id="g" x1="14" y1="14" x2="26" y2="26">
            <stop stopColor="var(--success)" />
            <stop offset="1" stopColor="var(--accent-2)" />
          </linearGradient>
        </defs>
      </svg>
      <div>
        <div className="font-display text-[14px] font-bold tracking-[0.12em]">KHAGOLANVESH</div>
        <div className="text-[9px] uppercase tracking-[0.16em]" style={{ color: "var(--faint)" }}>
          खगोलान्वेष · Explore the cosmos
        </div>
      </div>
    </div>
  );
}

export function Shell() {
  const {
    status, compareIds, theme, themeMode, setTheme, resumeAutoRotation, cycleTheme, randomTheme,
  } = useApp();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [search, setSearch] = useState("");
  const location = useLocation();
  const navigate = useNavigate();

  const flat = NAV.flatMap((group) => group.items.map((item) => ({ ...item, group: group.group })));
  const current = location.pathname === "/"
    ? flat.find((item) => item.to === "/")
    : flat.find((item) => item.to !== "/" && location.pathname.startsWith(item.to));

  const submitSearch = (event: React.FormEvent) => {
    event.preventDefault();
    const value = search.trim();
    if (value) navigate(`/search?q=${encodeURIComponent(value)}`);
  };

  const snapshotHealthy = status?.has_data && !status.stale;

  return (
    <div className="flex min-h-screen">
      {/* Desktop rail */}
      <aside
        className="app-rail fixed inset-y-0 left-0 z-30 hidden w-[248px] flex-col border-r lg:flex"
        style={{ borderColor: "var(--border)", backdropFilter: "blur(18px)" }}
      >
        <Logo />
        <nav className="flex-1 overflow-y-auto scroll-thin px-3 pb-4">
          {NAV.map((group) => (
            <div key={group.group} className="mb-4">
              <div className="label px-2 pb-1.5">{group.group}</div>
              {group.items.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  className={({ isActive }) =>
                    clsx(
                      "group mb-0.5 flex items-start gap-2.5 rounded-xl px-2.5 py-2 transition",
                      isActive ? "nav-active" : "hover:bg-[var(--surface-3)]",
                    )
                  }
                  style={({ isActive }) => (isActive ? undefined : { background: "transparent" })}
                >
                  {({ isActive }) => (
                    <>
                      <item.icon
                        size={16}
                        className="mt-0.5 shrink-0"
                        style={{ color: isActive ? "var(--accent)" : "var(--faint)" }}
                      />
                      <span>
                        <span className="block text-[12.5px] font-medium leading-tight"
                              style={{ color: isActive ? "var(--text)" : "var(--muted)" }}>
                          {item.label}
                        </span>
                        <span className="block text-[10px] leading-tight" style={{ color: "var(--faint)" }}>
                          {item.blurb}
                        </span>
                      </span>
                    </>
                  )}
                </NavLink>
              ))}
            </div>
          ))}
        </nav>
        <div className="border-t px-4 py-3 text-[10px]" style={{ borderColor: "var(--border)", color: "var(--faint)" }}>
          <div className="flex items-center justify-between">
            <span>Software</span>
            <span className="metric">{status?.software_version || "1.0.0"}</span>
          </div>
          <div className="mt-1 flex items-center justify-between">
            <span>Model</span>
            <span className="metric">{status?.model_version || "mcda-1.0.0"}</span>
          </div>
        </div>
      </aside>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div className="absolute inset-0 bg-veil-strong" onClick={() => setMobileOpen(false)} />
          <aside className="app-rail absolute inset-y-0 left-0 w-[280px] overflow-y-auto border-r"
                 style={{ background: "var(--surface)", borderColor: "var(--border)" }}>
            <div className="flex items-center justify-between">
              <Logo />
              <button className="btn btn-ghost mr-3" onClick={() => setMobileOpen(false)} aria-label="Close menu">
                <X size={18} />
              </button>
            </div>
            <nav className="px-3 pb-8">
              {NAV.map((group) => (
                <div key={group.group} className="mb-4">
                  <div className="label px-2 pb-1.5">{group.group}</div>
                  {group.items.map((item) => (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      onClick={() => setMobileOpen(false)}
                      className="mb-0.5 flex items-center gap-2.5 rounded-xl px-2.5 py-2 text-[13px]"
                      style={({ isActive }) => ({
                        background: isActive ? "var(--surface-2)" : "transparent",
                        color: isActive ? "var(--text)" : "var(--muted)",
                      })}
                    >
                      <item.icon size={16} />
                      {item.label}
                    </NavLink>
                  ))}
                </div>
              ))}
            </nav>
          </aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col lg:pl-[248px]">
        <header
          className="sticky top-0 z-20 flex flex-wrap items-center gap-3 border-b px-4 py-3 md:px-6"
          style={{ background: "color-mix(in srgb, var(--bg) 82%, transparent)", borderColor: "var(--border)", backdropFilter: "blur(16px)" }}
        >
          <button className="btn btn-ghost px-2 lg:hidden" onClick={() => setMobileOpen(true)} aria-label="Open menu">
            <Menu size={18} />
          </button>
          <div className="mr-auto min-w-0">
            <div className="label">{current?.group || "Workspace"}</div>
            <div className="truncate font-display text-sm font-semibold">{current?.label || "KHAGOLANVESH"}</div>
          </div>

          <form onSubmit={submitSearch} className="relative hidden md:block">
            <Search size={14} className="absolute left-2.5 top-1/2 -translate-y-1/2" style={{ color: "var(--faint)" }} />
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search anything…"
              className="input !w-56 !py-1.5 !pl-8 text-xs"
              aria-label="Search asteroids, concepts and experiments"
            />
          </form>

          <div className="chip" title={status?.snapshot ? `Snapshot ${status.snapshot.snapshot_uid}` : "No dataset"}>
            <span
              className="inline-block h-1.5 w-1.5 rounded-full"
              style={{ background: !status?.has_data ? "var(--error)" : snapshotHealthy ? "var(--success)" : "var(--warning)" }}
            />
            {status?.has_data
              ? `${status.stale ? "Cached" : "Live"} · ${relativeTime(status.snapshot?.created_at)}`
              : "No dataset"}
          </div>

          <NavLink to="/intelligence" className="btn !px-2.5 !py-1.5 text-xs" title="Ask KHAGOLANVESH Intelligence">
            <Bot size={14} />
            <span className="hidden lg:inline">Ask</span>
          </NavLink>

          <NavLink to="/compare" className="btn !px-2.5 !py-1.5 text-xs" title="Comparison workspace">
            <Columns3 size={14} />
            <span className="metric">{compareIds.length}</span>
          </NavLink>

          <ThemeSelector
            theme={theme}
            mode={themeMode}
            onSelect={setTheme}
            onResume={resumeAutoRotation}
            onCycle={cycleTheme}
            onRandom={randomTheme}
          />
        </header>

        <main className="engraved-field mx-auto w-full max-w-[1560px] flex-1 px-4 py-5 md:px-6 md:py-6">
          <ErrorBoundary>
            <Suspense
              fallback={
                <div className="panel flex min-h-[220px] items-center justify-center !p-6" role="status">
                  <span className="text-xs" style={{ color: "var(--muted)" }}>Loading workspace…</span>
                </div>
              }
            >
              <Outlet />
            </Suspense>
          </ErrorBoundary>
        </main>

        <footer className="border-t px-6 py-4 text-[10px]" style={{ borderColor: "var(--border)", color: "var(--faint)" }}>
          KHAGOLANVESH · explore the cosmos, understand the science · data from NASA/JPL NHATS &amp;
          SBDB · calculations reproducible from the recorded snapshot, weights, normalisation and seed
        </footer>
      </div>

      <Toast />
    </div>
  );
}

function Toast() {
  const { toast } = useApp();
  if (!toast) return null;
  return (
    <div className="fixed bottom-5 left-1/2 z-50 -translate-x-1/2">
      <div className="panel flex items-center gap-2 px-4 py-2.5 text-xs shadow-lg">
        <span className="inline-block h-1.5 w-1.5 rounded-full" style={{ background: "var(--accent)" }} />
        {toast}
      </div>
    </div>
  );
}
