import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  Bot,
  BookOpen,
  Compass,
  FlaskConical,
  Globe2,
  Orbit,
  Search,
  Sparkles,
  TreePine,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { Explain } from "../components/Explain";
import { knowledge } from "../lib/knowledge";

/** Landing page: three questions answered, four clear ways in. */
export default function Home() {
  const { status } = useApp();
  const { data: concepts } = useQuery({
    queryKey: ["knowledge", "concepts"],
    queryFn: knowledge.concepts,
    staleTime: 10 * 60_000,
  });
  const starters = (concepts?.concepts ?? []).filter((concept) =>
    ["eccentricity", "delta-v", "weighted-score", "pareto", "monte-carlo", "snapshot"].includes(concept.id),
  );

  return (
    <div className="mx-auto max-w-[1180px]">
      <section
        className="panel relative overflow-hidden !p-6 md:!p-9"
        style={{ background: "linear-gradient(130deg, var(--surface) 0%, var(--bg-2) 100%)" }}
      >
        <div className="max-w-[720px]">
          <div className="label mb-2">Mission intelligence for near-Earth objects</div>
          <h1 className="font-display text-[30px] font-bold leading-[1.08] md:text-[44px]">
            Understand an asteroid.<br />
            <span style={{ color: "var(--accent)" }}>Then decide where to go.</span>
          </h1>
          <p className="mt-3 max-w-[620px] text-[14px] leading-relaxed" style={{ color: "var(--muted)" }}>
            KHAGOLANVESH brings NASA/JPL asteroid data, orbital mechanics and mission
            accessibility into one place. Start with a plain answer. Open a branch when
            you want the calculation, the source and the uncertainty behind it.
          </p>
          <div className="mt-4 flex flex-wrap gap-2">
            <Link to="/catalog" className="btn btn-primary">
              Explore asteroids <ArrowRight size={15} />
            </Link>
            <Link to="/learn" className="btn">
              <TreePine size={15} /> Open the knowledge tree
            </Link>
            <Link to="/overview" className="btn btn-ghost">
              Go to the full workspace
            </Link>
          </div>
          <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px]" style={{ color: "var(--faint)" }}>
            <span className="inline-flex items-center gap-1.5">
              <span
                className="inline-block h-1.5 w-1.5 rounded-full"
                style={{ background: status?.has_data ? "var(--success)" : "var(--warning)" }}
              />
              {status?.has_data
                ? `Mission dataset ready · ${(status.counts?.eligible ?? status.counts?.ranked ?? 0).toLocaleString()} eligible candidates`
                : "Live asteroid catalogue available · mission dataset loads from the pipeline"}
            </span>
            <span>{status?.software_version ? `Software ${status.software_version}` : "Reproducible calculations"}</span>
          </div>
        </div>
      </section>

      <section className="mt-3">
        <Link
          to="/intelligence"
          className="panel flex flex-wrap items-center gap-3 !p-4 transition hover:-translate-y-0.5"
        >
          <span className="flex h-9 w-9 items-center justify-center rounded-lg" style={{ background: "var(--accent)", color: "var(--on-accent)" }}>
            <Bot size={18} />
          </span>
          <span className="min-w-[200px] flex-1">
            <span className="block font-display text-[13.5px] font-semibold">
              Ask KHAGOLANVESH Intelligence
            </span>
            <span className="block text-[11.5px] leading-snug" style={{ color: "var(--muted)" }}>
              “Explain this asteroid's orbit.” “What does delta-v mean?” The guide answers from the
              real records and links to its evidence. It says when a value is missing.
            </span>
          </span>
          <span className="inline-flex items-center gap-1 text-[11.5px] font-medium" style={{ color: "var(--accent)" }}>
            Start a conversation <ArrowRight size={12} />
          </span>
        </Link>
      </section>

      <section className="mt-4" aria-labelledby="start-heading">
        <h2 id="start-heading" className="font-display text-lg font-semibold">What can I explore?</h2>
        <div className="mt-2 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <EntryCard
            to="/catalog"
            icon={<Globe2 size={18} />}
            title="Explore asteroids"
            text="Search the near-Earth catalogue. Read identity, size and orbit, with the source of every value."
            action="Open the catalogue"
          />
          <EntryCard
            to="/orbits"
            icon={<Compass size={18} />}
            title="Understand their orbits"
            text="Draw real orbits and see what semi-major axis, eccentricity and inclination describe."
            action="Open the orbit workspace"
          />
          <EntryCard
            to="/mission-lab"
            icon={<Orbit size={18} />}
            title="Compare mission targets"
            text="Change what matters to you, then see how the ranking responds. Scores are preferences, not feasibility."
            action="Open the mission lab"
          />
          <EntryCard
            to="/research-studio"
            icon={<FlaskConical size={18} />}
            title="Explore the research"
            text="Inspect experiments, reproducible snapshots and generated manuscripts with verified claims."
            action="Open the research studio"
          />
        </div>
      </section>

      <section className="mt-5 grid gap-3 lg:grid-cols-[1.05fr_0.95fr]">
        <div className="panel !p-5">
          <div className="label mb-2">Start here in three steps</div>
          <ol className="space-y-3">
            <Step number={1} title="Pick an object">
              Open <Link to="/catalog" className="underline decoration-dotted underline-offset-4" style={{ color: "var(--accent)" }}>NEO catalogue</Link>{" "}
              and choose an asteroid. The profile starts with the simplest facts.
            </Step>
            <Step number={2} title="Follow one branch">
              In the <Link to="/learn" className="underline decoration-dotted underline-offset-4" style={{ color: "var(--accent)" }}>knowledge tree</Link>,
              open Orbit, then Eccentricity. You will reach the definition, the real value, the formula and the source.
            </Step>
            <Step number={3} title="Go as deep as you need">
              Every page keeps a scientific-detail path. Nothing is removed from the advanced workspace.
            </Step>
          </ol>
          <div className="mt-4 flex flex-wrap gap-2">
            <Link to="/search" className="btn !px-3 !py-1.5 text-xs">
              <Search size={13} /> Search everything
            </Link>
            <Link to="/methodology" className="btn !px-3 !py-1.5 text-xs">
              <BookOpen size={13} /> Read the methodology
            </Link>
          </div>
        </div>

        <div className="panel !p-5">
          <div className="label mb-1">Words you will meet</div>
          <p className="mb-3 text-[12px] leading-relaxed" style={{ color: "var(--muted)" }}>
            Select a term for a plain explanation, the technical definition, the formula
            and the source. These are the same entries the search uses.
          </p>
          <div className="flex flex-wrap gap-2">
            {starters.map((concept) => (
              <span
                key={concept.id}
                className="rounded-lg border px-2.5 py-1.5 text-[12px]"
                style={{ borderColor: "var(--border)", background: "var(--surface-2)", color: "var(--text)" }}
              >
                <Explain conceptId={concept.id} />
              </span>
            ))}
          </div>
          <div className="mt-4 rounded-lg border p-3" style={{ borderColor: "var(--border)", background: "var(--surface-2)" }}>
            <div className="flex items-center gap-1.5 text-[11px] font-medium" style={{ color: "var(--accent)" }}>
              <Sparkles size={12} /> A simple rule
            </div>
            <p className="mt-1 text-[12px] leading-relaxed" style={{ color: "var(--muted)" }}>
              A high score means “this candidate fits the weights you chose”. It does not
              mean the mission is possible. Delta-v and duration come from NASA/JPL NHATS
              trajectory studies, and the assumptions stay visible on every result.
            </p>
          </div>
        </div>
      </section>

      <section className="mt-5 grid gap-3 md:grid-cols-3">
        <SmallLink to="/themes" title="100 visual themes" text="Browse the full library. Your saved choice is respected." />
        <SmallLink to="/data-audit" title="Data provenance" text="See where each dataset came from and how it is validated." />
        <SmallLink to="/tracker" title="NEO tracker" text="Watch upcoming close approaches from the live feed." />
      </section>
    </div>
  );
}

function EntryCard({ to, icon, title, text, action }: {
  to: string; icon: React.ReactNode; title: string; text: string; action: string;
}) {
  return (
    <Link
      to={to}
      className="panel group flex flex-col !p-4 transition hover:-translate-y-0.5"
      style={{ borderColor: "var(--border)" }}
    >
      <span className="flex h-8 w-8 items-center justify-center rounded-lg" style={{ background: "var(--surface-3)", color: "var(--accent)" }}>
        {icon}
      </span>
      <span className="mt-2 font-display text-[14px] font-semibold">{title}</span>
      <span className="mt-1 flex-1 text-[12px] leading-relaxed" style={{ color: "var(--muted)" }}>{text}</span>
      <span className="mt-3 inline-flex items-center gap-1 text-[11px] font-medium" style={{ color: "var(--accent)" }}>
        {action} <ArrowRight size={12} className="transition group-hover:translate-x-0.5" />
      </span>
    </Link>
  );
}

function Step({ number, title, children }: { number: number; title: string; children: React.ReactNode }) {
  return (
    <li className="flex gap-3">
      <span
        className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-[11px] font-semibold"
        style={{ background: "var(--accent)", color: "var(--on-accent)" }}
      >
        {number}
      </span>
      <span>
        <span className="block text-[12.5px] font-medium">{title}</span>
        <span className="block text-[12px] leading-relaxed" style={{ color: "var(--muted)" }}>{children}</span>
      </span>
    </li>
  );
}

function SmallLink({ to, title, text }: { to: string; title: string; text: string }) {
  return (
    <Link to={to} className="panel flex items-center justify-between gap-3 !p-3.5 transition hover:bg-[var(--surface-hover)]">
      <span>
        <span className="block text-[12.5px] font-medium">{title}</span>
        <span className="block text-[11px]" style={{ color: "var(--muted)" }}>{text}</span>
      </span>
      <ArrowRight size={14} style={{ color: "var(--accent)" }} />
    </Link>
  );
}
