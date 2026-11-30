import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, BookOpen, CheckCircle2, FlaskConical, FunctionSquare } from "lucide-react";
import { useAnalysisConfig, useApp } from "../context/AppContext";
import { api } from "../lib/api";
import { fmt, pct } from "../lib/format";
import { ContributionBars } from "../components/charts";
import { Badge, Note, Panel, PanelHeader, PageHeader, Spinner } from "../components/ui";

function Equation({ children, note }: { children: React.ReactNode; note?: string }) {
  return (
    <div className="my-3 rounded-xl border px-4 py-3" style={{ borderColor: "var(--border)", background: "var(--surface-2)" }}>
      <div className="font-display text-lg tracking-wide" style={{ color: "var(--text)" }}>{children}</div>
      {note && <div className="mt-1 text-[10.5px]" style={{ color: "var(--faint)" }}>{note}</div>}
    </div>
  );
}

export default function Methodology() {
  const { status, config } = useApp();
  const analysisConfig = useAnalysisConfig();
  const [selectedId, setSelectedId] = useState<number | undefined>(undefined);

  const rankQuery = useQuery({
    queryKey: ["rank", analysisConfig, "methodology"],
    queryFn: () => api.rank({ ...analysisConfig, limit: 200, include_baseline: false }),
    enabled: Boolean(status?.has_data),
  });
  const methodologyQuery = useQuery({
    queryKey: ["methodology", selectedId],
    queryFn: () => api.methodology(selectedId),
  });

  const data = methodologyQuery.data;
  const example = data?.worked_example;
  const equations = data?.equations;
  const limitations: string[] = data?.limitations || [];

  return (
    <>
      <PageHeader
        eyebrow="Workspace 07 · Methodology & equation explorer"
        title="How every number is produced"
        description="The analytical pipeline, its equations, and a live worked example computed from the verified dataset. Change the selected candidate to see the actual substitution the backend performed."
        actions={<Link to="/research" className="btn btn-primary">Research workspace <ArrowRight size={15} /></Link>}
      />

      <div className="grid min-w-0 gap-4 xl:grid-cols-[1.5fr_1fr]">
        <div className="min-w-0 space-y-4">
          <Panel>
            <PanelHeader title="A. Rocket equation" icon={<FunctionSquare size={15} />} subtitle="Why delta-v is a propulsion proxy, and what this platform does not compute" />
            <div className="p-5 text-[12px] leading-relaxed" style={{ color: "var(--muted)" }}>
              <Equation note="v_e = effective exhaust velocity (m/s), m0 = initial mass, mf = final mass">
                Δv = v<sub>e</sub> · ln(m<sub>0</sub> / m<sub>f</sub>)
              </Equation>
              <p>
                The ideal rocket equation relates the achievable velocity change to the exhaust velocity and the
                wet-to-dry mass ratio. NHATS reports an achievable total mission delta-v for a specific trajectory
                under fixed assumptions about the launch system, stay time and launch window.
              </p>
              <p className="mt-2">
                Converting that delta-v into propellant mass would require assumptions about specific impulse,
                dry mass, payload mass and margins. <strong>This platform does not invent those assumptions</strong>,
                so it reports delta-v directly as the propulsion-requirement criterion.
              </p>
              <Equation note="Lower total delta-v is treated as better (cost criterion).">
                z<sub>Δv</sub> = (Δv<sub>max</sub> − Δv<sub>i</sub>) / (Δv<sub>max</sub> − Δv<sub>min</sub>)
              </Equation>
            </div>
          </Panel>

          <Panel>
            <PanelHeader title="B. Mission duration" subtitle="A cost criterion, not a universal objective" />
            <div className="p-5 text-[12px] leading-relaxed" style={{ color: "var(--muted)" }}>
              <p>
                Duration is the round-trip time recorded for the <strong>same</strong> minimum-delta-v opportunity.
                It is intentionally not taken from the separate minimum-duration opportunity, because combining a
                minimum delta-v with a minimum duration from different trajectories would describe a mission that
                does not exist in the NHATS output.
              </p>
              <p className="mt-2">
                Shorter missions reduce operational cost and exposure, but longer stays can be scientifically
                valuable (more time at the target, more observation geometry). The profile weights encode that
                trade-off rather than asserting a single answer.
              </p>
            </div>
          </Panel>

          <Panel>
            <PanelHeader title="C. Asteroid diameter" icon={<FlaskConical size={15} />} subtitle="Preference order: published → H + albedo → flagged NHATS interval midpoint" />
            <div className="p-5 text-[12px] leading-relaxed" style={{ color: "var(--muted)" }}>
              <Equation note="D in kilometres, H absolute magnitude, p_V geometric albedo">
                D = (1329 / √p<sub>V</sub>) · 10<sup>−H/5</sup>
              </Equation>
              {example ? (
                <div className="rounded-xl border p-3 text-[11px]" style={{ borderColor: "var(--border)" }}>
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone={example.candidate.diameter_source === "sbdb_published" ? "good" : "warn"}>
                      {example.candidate.diameter_source || "unavailable"}
                    </Badge>
                    <span className="metric">{example.candidate.des}</span>
                  </div>
                  <div className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-4">
                    <div><div className="label">H</div><div className="metric">{fmt(example.candidate.h_mag, 2)}</div></div>
                    <div><div className="label">albedo</div><div className="metric">{example.candidate.albedo ?? "missing"}</div></div>
                    <div><div className="label">diameter</div><div className="metric">{fmt(example.candidate.diameter_km, 5)} km</div></div>
                    <div><div className="label">σ</div><div className="metric">{example.candidate.diameter_sigma_km ? fmt(example.candidate.diameter_sigma_km, 5) : "n/a"}</div></div>
                  </div>
                  <p className="mt-2 leading-relaxed">{example.candidate.diameter_method}</p>
                </div>
              ) : <Spinner label="Computing live example…" />}
              <p className="mt-2">
                When input uncertainties exist, first-order propagation is applied:
                σ<sub>D</sub> ≈ √[(0.4605·D·σ<sub>H</sub>)² + (D·σ<sub>p</sub>/2p)²]. If a term is unknown it is
                reported as unavailable rather than replaced by an assumed value.
              </p>
            </div>
          </Panel>

          <Panel>
            <PanelHeader title="D. Normalisation" subtitle="Min–max and percentile, with cost inversion applied by the backend" />
            <div className="p-5 text-[12px] leading-relaxed" style={{ color: "var(--muted)" }}>
              <Equation note="Benefit criterion: larger raw values become larger normalised values">
                z<sub>i</sub> = (x<sub>i</sub> − x<sub>min</sub>) / (x<sub>max</sub> − x<sub>min</sub>)
              </Equation>
              <Equation note="Cost criterion: the transformation is inverted so higher z is always better">
                z<sub>i</sub> = (x<sub>max</sub> − x<sub>i</sub>) / (x<sub>max</sub> − x<sub>min</sub>)
              </Equation>
              <p>
                Percentile normalisation replaces the raw value by its average-rank percentile within the analysed
                population, then inverts cost criteria. A constant criterion maps to the neutral value 0.5 because
                it carries no discriminating information.
              </p>
              {example && (
                <div className="mt-3 overflow-x-auto scroll-thin">
                  <table className="data-table">
                    <thead><tr><th>Criterion</th><th>Raw</th><th>Population min</th><th>Population max</th><th>Substitution</th><th>z</th></tr></thead>
                    <tbody>
                      {example.steps.map((step: any) => (
                        <tr key={step.criterion}>
                          <td className="text-[11px]">{step.label} <span style={{ color: "var(--faint)" }}>({step.direction})</span></td>
                          <td className="metric">{fmt(step.raw, 4)}</td>
                          <td className="metric">{fmt(step.population_min, 4)}</td>
                          <td className="metric">{fmt(step.population_max, 4)}</td>
                          <td className="metric text-[10px]">{step.formula}</td>
                          <td className="metric font-semibold">{fmt(step.normalized, 4)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  <div className="mt-2 text-[10px]" style={{ color: "var(--faint)" }}>
                    Population of {example.population_size} ranked candidates · normalisation {example.normalization}.
                  </div>
                </div>
              )}
            </div>
          </Panel>

          <Panel>
            <PanelHeader title="E. Weighted-sum model" subtitle="Every contribution is exposed, not just the final score" />
            <div className="p-5 text-[12px] leading-relaxed" style={{ color: "var(--muted)" }}>
              <Equation note="Weights are non-negative and sum to exactly one over the active criteria">
                S<sub>i</sub> = Σ<sub>j</sub> w<sub>j</sub> · z<sub>ij</sub>
              </Equation>
              {example ? (
                <>
                  <div className="mb-2 flex flex-wrap items-center gap-2">
                    <span className="label">Selected candidate</span>
                    <select
                      className="input !w-auto !py-1 !text-xs"
                      value={example.candidate.id}
                      onChange={(event) => setSelectedId(Number(event.target.value))}
                    >
                      {(rankQuery.data?.candidates || []).slice(0, 100).map((candidate) => (
                        <option key={candidate.id} value={candidate.id}>{candidate.des} · rank {candidate.rank}</option>
                      ))}
                    </select>
                    <Badge tone="info">rank {example.candidate.rank}</Badge>
                  </div>
                  <ContributionBars breakdown={example.steps.map((step: any) => ({
                    criterion: step.criterion,
                    label: step.label,
                    direction: step.direction,
                    unit: step.unit,
                    source: step.source,
                    raw: step.raw,
                    normalized: step.normalized,
                    weight: step.weight,
                    contribution: step.contribution,
                    color: step.direction === "cost" ? "var(--accent)" : "var(--warning)",
                    exploratory: step.criterion === "occ",
                  }))} score={example.score} />
                  <div className="mt-2 rounded-lg px-3 py-2 text-[10.5px]" style={{ background: "var(--surface-3)" }}>
                    <span className="label mr-2">Live substitution</span>
                    <span className="metric">{example.score_equation}</span>
                  </div>
                </>
              ) : <Spinner label="Computing live example…" />}
            </div>
          </Panel>

          <Panel>
            <PanelHeader title="F. Monte Carlo sensitivity" subtitle="Dirichlet sampling of preference vectors" />
            <div className="p-5 text-[12px] leading-relaxed" style={{ color: "var(--muted)" }}>
              <Equation note="If X_j ~ Gamma(α_j, 1), then w = X / ΣX ~ Dirichlet(α)">
                w ~ Dirichlet(α<sub>1</sub>, …, α<sub>m</sub>),  Σ w<sub>j</sub> = 1
              </Equation>
              <p>
                For each sampled weight vector the backend recomputes every candidate score and rank. Reported
                quantities are observed frequencies and rank moments: Top-1 count / simulations, Top-k inclusion
                frequency, mean and median rank, rank standard deviation, best and worst observed rank, and a
                full rank histogram per candidate. Identical seed and dataset reproduce identical statistics.
              </p>
              <p className="mt-2">
                These are <strong>preference-sensitivity</strong> statistics. They are not probabilities of mission
                success or physical feasibility.
              </p>
            </div>
          </Panel>

          <Panel>
            <PanelHeader title="G. Pareto dominance" subtitle="Computed on direction-corrected normalised values" />
            <div className="p-5 text-[12px] leading-relaxed" style={{ color: "var(--muted)" }}>
              <Equation note="a dominates b if it is no worse on all active criteria and strictly better on at least one">
                a ≻ b ⇔ (∀j: a<sub>j</sub> ≥ b<sub>j</sub>) ∧ (∃j: a<sub>j</sub> &gt; b<sub>j</sub>)
              </Equation>
              <p>
                Frontier membership means the trade-off cannot be improved on every criterion simultaneously.
                It does not mean a candidate is mission-optimal. With the current profile,{" "}
                {example ? (
                  <>
                    <strong>{example.candidate.des}</strong> is dominated by{" "}
                    <span className="metric">{example.candidate.dominated_by_count ?? "—"}</span> candidates and
                    dominates <span className="metric">{example.candidate.dominates_count ?? "—"}</span>.
                  </>
                ) : "select a candidate to see its counts"}.
              </p>
              <Link to="/trade-offs" className="btn mt-3 !py-1.5 !text-[11px]">Open trade-off lab <ArrowRight size={13} /></Link>
            </div>
          </Panel>

          <Panel>
            <PanelHeader title="H. Limitations" subtitle="Stated explicitly rather than hidden" icon={<BookOpen size={15} />} />
            <div className="space-y-2 p-5">
              {limitations.map((limitation) => (
                <div key={limitation} className="flex items-start gap-2 text-[11.5px] leading-relaxed" style={{ color: "var(--muted)" }}>
                  <CheckCircle2 size={14} className="mt-0.5 shrink-0" style={{ color: "var(--accent)" }} />
                  {limitation}
                </div>
              ))}
              <Note tone="warn">{data?.missing_policy}</Note>
            </div>
          </Panel>
        </div>

        <div className="min-w-0 space-y-4">
          <Panel>
            <PanelHeader title="Current model configuration" subtitle="Exactly what the backend is evaluating" />
            <div className="space-y-2 p-4 text-[11px]">
              <div className="flex items-center justify-between border-b pb-1.5" style={{ borderColor: "var(--border)" }}>
                <span style={{ color: "var(--muted)" }}>Profile</span><span>{config.presetName}</span>
              </div>
              <div className="flex items-center justify-between border-b pb-1.5" style={{ borderColor: "var(--border)" }}>
                <span style={{ color: "var(--muted)" }}>Normalisation</span><span className="metric">{config.normalization}</span>
              </div>
              {config.criteria.map((criterion) => (
                <div key={criterion} className="flex items-center justify-between">
                  <span style={{ color: "var(--muted)" }}>{criterion}</span>
                  <span className="metric">{pct(config.weights[criterion], 1)}</span>
                </div>
              ))}
              <div className="mt-2 border-t pt-2 text-[10px]" style={{ borderColor: "var(--border)", color: "var(--faint)" }}>
                Software {data?.software_version} · model {data?.model_version}
              </div>
              <Link to="/mission-lab" className="btn w-full !py-1.5 !text-[11px]">Change configuration</Link>
            </div>
          </Panel>

          <Panel>
            <PanelHeader title="Criterion definitions" subtitle="Source field, direction and interpretation" />
            <div className="space-y-3 p-4">
              {(data?.criteria || []).map((criterion: any) => (
                <div key={criterion.key} className="border-b pb-2 last:border-0" style={{ borderColor: "var(--border)" }}>
                  <div className="flex items-center justify-between">
                    <span className="flex items-center gap-1.5 text-[11.5px] font-semibold">
                      <span className="inline-block h-2 w-2 rounded-full" style={{ background: criterion.color }} />
                      {criterion.label}
                    </span>
                    <Badge tone={criterion.exploratory ? "warn" : criterion.direction === "cost" ? "info" : "good"}>
                      {criterion.exploratory ? "exploratory" : criterion.direction}
                    </Badge>
                  </div>
                  <div className="mt-1 text-[10.5px] leading-relaxed" style={{ color: "var(--muted)" }}>{criterion.definition}</div>
                  <div className="metric mt-1 text-[9.5px]" style={{ color: "var(--faint)" }}>{criterion.source}</div>
                </div>
              ))}
            </div>
          </Panel>

          <Panel>
            <PanelHeader title="Sources" subtitle="Primary documentation used by the pipeline" />
            <div className="space-y-2 p-4 text-[10.5px]">
              {[
                ["NASA/JPL NHATS API", "https://ssd-api.jpl.nasa.gov/doc/nhats.html"],
                ["NHATS accessible NEAs", "https://cneos.jpl.nasa.gov/nhats/"],
                ["JPL Small-Body Database API", "https://ssd-api.jpl.nasa.gov/doc/sbdb.html"],
                ["JPL SBDB query API", "https://ssd-api.jpl.nasa.gov/doc/sbdb_query.html"],
              ].map(([label, href]) => (
                <a key={href} href={href} target="_blank" rel="noreferrer" className="flex items-center justify-between border-b pb-1.5 hover:underline" style={{ borderColor: "var(--border)" }}>
                  <span>{label}</span>
                  <ArrowRight size={12} style={{ color: "var(--faint)" }} />
                </a>
              ))}
              <p style={{ color: "var(--faint)" }}>
                NHATS provides trajectory data; this platform performs no trajectory propagation of its own.
              </p>
            </div>
          </Panel>
        </div>
      </div>
    </>
  );
}
