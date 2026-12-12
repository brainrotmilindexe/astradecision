import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ArrowDown, ArrowUp, Bookmark, Copy, RotateCcw, Save, Trash2, TriangleAlert } from "lucide-react";
import { useAnalysisConfig, useApp, type CriterionKey } from "../context/AppContext";
import { api } from "../lib/api";
import { fmt, pct, scoreColor, shortName } from "../lib/format";
import { useDebounced } from "../lib/useDebounced";
import { ContributionBars } from "../components/charts";
import { Badge, EmptyState, ErrorBox, Field, Modal, Note, Panel, PanelHeader, PageHeader, Segmented, Spinner } from "../components/ui";

const CRITERION_COLORS: Record<string, string> = {
  delta_v: "var(--accent)",
  duration: "var(--accent-2)",
  diameter: "var(--warning)",
  occ: "var(--accent-3)",
};

export default function MissionLab() {
  const { status, config, setWeight, setPreset, toggleCriterion, setNormalization, resetWeights, setWeightsDirect, notify } = useApp();
  const analysisConfig = useAnalysisConfig();
  const queryClient = useQueryClient();
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [saveOpen, setSaveOpen] = useState(false);
  const [profileName, setProfileName] = useState("");
  const [profileDescription, setProfileDescription] = useState("");

  const debounced = useDebounced(analysisConfig, 220);
  const rankQuery = useQuery({
    queryKey: ["rank", debounced, "lab"],
    queryFn: () => api.rank({ ...debounced, limit: 300, include_baseline: true }),
    enabled: Boolean(status?.has_data),
  });
  const profilesQuery = useQuery({ queryKey: ["profiles"], queryFn: api.profiles, enabled: Boolean(status?.has_data) });

  // Seeded weight draws for the leaderboard rows. This is a separate, slower
  // call than the ranking, so the table stays responsive while it fills in.
  const findingsQuery = useQuery({
    queryKey: ["findings", debounced, "lab"],
    queryFn: () => api.findings({ ...debounced, simulations: 500, top_n: 10 }),
    enabled: Boolean(status?.has_data),
    staleTime: 10 * 60_000,
  });
  const findingsById = useMemo(
    () => new Map((findingsQuery.data?.findings || []).map((finding) => [finding.id, finding])),
    [findingsQuery.data],
  );

  const criteriaCatalog = rankQuery.data?.criteria || status?.criteria || [];
  const active = config.criteria;
  const candidates = rankQuery.data?.candidates || [];
  const selected = candidates.find((c) => c.id === selectedId) || candidates[0];

  const saveProfile = useMutation({
    mutationFn: () => api.createProfile({
      name: profileName.trim(),
      description: profileDescription,
      weights: config.weights,
      criteria: config.criteria,
      normalization: config.normalization,
    }),
    onSuccess: (profile) => {
      setSaveOpen(false);
      setProfileName("");
      setProfileDescription("");
      queryClient.invalidateQueries({ queryKey: ["profiles"] });
      notify(`Saved profile "${profile.name}"`);
    },
    onError: (error: Error) => notify(error.message),
  });

  const deleteProfile = useMutation({
    mutationFn: (uid: string) => api.deleteProfile(uid),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["profiles"] });
      notify("Profile deleted");
    },
    onError: (error: Error) => notify(error.message),
  });

  const persistRun = useMutation({
    mutationFn: () => api.rank({ ...analysisConfig, limit: 300, include_baseline: true, persist: true }),
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ["runs"] });
      notify(`Analysis persisted as ${data.analysis_uid?.slice(0, 8)}…`);
    },
    onError: (error: Error) => notify(error.message),
  });

  const chartData = useMemo(
    () => (rankQuery.data?.candidates || []).slice(0, 12).map((candidate) => ({
      name: shortName(candidate),
      score: candidate.score,
      fill: scoreColor(candidate.score),
    })),
    [rankQuery.data],
  );

  if (!status?.has_data) {
    return (
      <Panel>
        <EmptyState title="No dataset" description="Acquire the NASA/JPL dataset before scoring candidates." action={<Link className="btn btn-primary" to="/pipeline">Pipeline control</Link>} />
      </Panel>
    );
  }

  return (
    <>
      <PageHeader
        eyebrow="Workspace 03 · Mission profile laboratory"
        title="Weights, scores and rank movement"
        description="Drag any weight. The browser sends the preference vector to the backend, which re-normalises the verified dataset, recalculates every composite score and regenerates the ranking. No scoring happens in the interface."
        actions={
          <>
            <button className="btn" onClick={() => setSaveOpen(true)}><Save size={15} /> Save profile</button>
            <button className="btn btn-primary" onClick={() => persistRun.mutate()} disabled={persistRun.isPending}>
              <Bookmark size={15} /> {persistRun.isPending ? "Persisting…" : "Persist analysis run"}
            </button>
          </>
        }
      />

      <div className="grid gap-4 xl:grid-cols-[380px_1fr] [&>*]:min-w-0">
        <div className="space-y-4">
          <Panel>
            <PanelHeader
              title="Preference vector"
              subtitle="Weights are non-negative and always sum to exactly one across active criteria."
              actions={
                <button className="btn !px-2 !py-1 !text-[10px]" onClick={resetWeights}>
                  <RotateCcw size={12} /> Equal
                </button>
              }
            />
            <div className="space-y-4 p-4">
              {criteriaCatalog.filter((criterion) => active.includes(criterion.key as CriterionKey)).map((criterion) => {
                const weight = config.weights[criterion.key] ?? 0;
                return (
                  <div key={criterion.key}>
                    <div className="mb-1.5 flex items-center justify-between gap-2">
                      <span className="flex items-center gap-1.5 text-xs font-medium">
                        <span className="inline-block h-2 w-2 rounded-full" style={{ background: criterion.color }} />
                        {criterion.label}
                      </span>
                      <span className="metric text-sm font-semibold" style={{ color: criterion.color }}>
                        {pct(weight, 0)}
                      </span>
                    </div>
                    <input
                      type="range"
                      min={0}
                      max={1}
                      step={0.01}
                      value={weight}
                      onChange={(event) => setWeight(criterion.key as CriterionKey, Number(event.target.value))}
                      className="w-full"
                      style={{ "--fill": `${weight * 100}%`, "--track-color": criterion.color } as React.CSSProperties}
                      aria-label={`${criterion.label} weight`}
                    />
                    <div className="mt-1 flex items-center justify-between text-[10px]" style={{ color: "var(--faint)" }}>
                      <span>{criterion.direction === "cost" ? "lower is better" : "higher is better"} · {criterion.unit}</span>
                      <span className="metric">{pct(weight, 2)}</span>
                    </div>
                  </div>
                );
              })}

              {!active.includes("occ") && (
                <button
                  onClick={() => toggleCriterion("occ")}
                  className="w-full rounded-xl border border-dashed px-3 py-2.5 text-left transition hover:opacity-90"
                  style={{ borderColor: "var(--border-strong)" }}
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-medium">Add orbit condition code</span>
                    <Badge tone="warn">exploratory</Badge>
                  </div>
                  <div className="mt-0.5 text-[10px] leading-snug" style={{ color: "var(--muted)" }}>
                    OCC measures orbit-fit quality, not navigation risk. Enabling it weights this proxy explicitly.
                  </div>
                </button>
              )}
              {active.includes("occ") && (
                <button className="btn w-full !text-[11px]" onClick={() => toggleCriterion("occ")}>
                  <TriangleAlert size={13} /> Remove exploratory OCC criterion
                </button>
              )}

              <div className="border-t pt-3" style={{ borderColor: "var(--border)" }}>
                <div className="label mb-1.5">Normalisation method</div>
                <Segmented
                  value={config.normalization}
                  onChange={(value) => setNormalization(value as "minmax" | "percentile")}
                  options={[
                    { value: "minmax", label: "Min–max" },
                    { value: "percentile", label: "Percentile" },
                  ]}
                />
                <div className="mt-2 text-[10px] leading-relaxed" style={{ color: "var(--faint)" }}>
                  Cost criteria are inverted by the backend so every normalised value is oriented
                  “higher is better”.
                </div>
              </div>
            </div>
          </Panel>

          <Panel>
            <PanelHeader title="Mission presets" subtitle="Decision postures, not objective truths" />
            <div className="grid gap-1.5 p-3">
              {status.presets.map((preset) => (
                <button
                  key={preset.key}
                  onClick={() => setPreset(preset)}
                  className="rounded-xl px-3 py-2 text-left text-[11.5px] transition"
                  style={{
                    background: config.presetKey === preset.key ? "var(--surface-3)" : "transparent",
                    boxShadow: config.presetKey === preset.key ? "inset 2px 0 0 var(--accent)" : "none",
                  }}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-medium">{preset.name}</span>
                    {config.presetKey === preset.key && <Badge tone="info">active</Badge>}
                  </div>
                  <div className="text-[10px] leading-snug" style={{ color: "var(--muted)" }}>{preset.description}</div>
                </button>
              ))}
            </div>
          </Panel>

          <Panel>
            <PanelHeader title="Saved profiles" subtitle="Stored in the database with weights and criteria" />
            <div className="space-y-2 p-3">
              {profilesQuery.isLoading && <Spinner label="Loading profiles…" />}
              {!(profilesQuery.data?.custom || []).length && !profilesQuery.isLoading && (
                <div className="rounded-xl border" style={{ borderColor: "var(--border)" }}>
                  <EmptyState
                    compact
                    icon={<Bookmark size={18} />}
                    title="No saved profiles yet"
                    description="Adjust the weight vector above and save it to keep a named decision profile."
                  />
                </div>
              )}
              {(profilesQuery.data?.custom || []).map((profile) => (
                <div key={profile.uid} className="rounded-xl border px-3 py-2" style={{ borderColor: "var(--border)" }}>
                  <div className="flex items-start justify-between gap-2">
                    <button
                      className="text-left"
                      onClick={() => {
                        setWeightsDirect(profile.weights, profile.name);
                        queryClient.invalidateQueries({ queryKey: ["rank"] });
                        notify(`Applied ${profile.name}`);
                      }}
                    >
                      <div className="text-[11.5px] font-medium">{profile.name}</div>
                      <div className="metric text-[9.5px]" style={{ color: "var(--faint)" }}>
                        {profile.criteria.map((c: string) => `${c} ${pct(profile.weights[c], 0)}`).join(" · ")}
                      </div>
                    </button>
                    <div className="flex gap-1">
                      <button
                        className="btn btn-ghost !px-1.5 !py-1"
                        title="Duplicate"
                        onClick={async () => {
                          try {
                            await api.createProfile({
                              name: `${profile.name} copy`,
                              description: profile.description,
                              weights: profile.weights,
                              criteria: profile.criteria,
                              normalization: profile.normalization,
                            });
                            queryClient.invalidateQueries({ queryKey: ["profiles"] });
                            notify("Profile duplicated");
                          } catch (error) {
                            notify(error instanceof Error ? error.message : "Could not duplicate");
                          }
                        }}
                      >
                        <Copy size={12} />
                      </button>
                      <button
                        className="btn btn-ghost !px-1.5 !py-1"
                        title="Delete"
                        onClick={() => deleteProfile.mutate(profile.uid)}
                      >
                        <Trash2 size={12} />
                      </button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </Panel>
        </div>

        <div className="space-y-4">
          <Panel className="overflow-hidden">
            <PanelHeader
              title="Live leaderboard"
              subtitle={
                rankQuery.data
                  ? `${rankQuery.data.population.ranked} ranked · ${rankQuery.data.population.excluded_missing_active_criteria} excluded · ${rankQuery.data.summary.pareto_count} Pareto-efficient · ${rankQuery.data.duration_ms} ms backend compute${findingsQuery.data ? ` · win shares from ${fmt(findingsQuery.data.simulation.simulations, 0)} seeded draws` : ""}`
                  : undefined
              }
              actions={<Badge tone="violet">{config.presetName}</Badge>}
            />
            {rankQuery.isError && <div className="p-4"><ErrorBox error={rankQuery.error} /></div>}
            {rankQuery.isLoading && <Spinner label="Recalculating ranking…" />}
            {rankQuery.data && (
              <>
                <div className="max-h-[430px] overflow-auto scroll-thin">
                  <table className="data-table">
                    <thead className="sticky top-0" style={{ background: "var(--surface)" }}>
                      <tr>
                        <th>#</th>
                        <th>Candidate</th>
                        <th>Score</th>
                        <th className="hidden sm:table-cell" title="Share of seeded weight draws in which the candidate ranked first. Computed for the top 10 candidates.">Win share</th>
                        <th className="hidden md:table-cell">Pareto</th>
                        <th className="hidden sm:table-cell">Δv</th>
                        <th className="hidden sm:table-cell">Duration</th>
                        <th className="hidden sm:table-cell">Diameter</th>
                        <th className="hidden sm:table-cell">Baseline</th>
                        <th className="hidden sm:table-cell">Move</th>
                      </tr>
                    </thead>
                    <tbody>
                      {candidates.slice(0, 40).map((candidate) => {
                        const delta = candidate.rank_delta ?? 0;
                        const finding = findingsById.get(candidate.id);
                        const pareto = candidate.pareto ?? finding?.pareto;
                        return (
                          <tr
                            key={candidate.id}
                            className="cursor-pointer"
                            onClick={() => setSelectedId(candidate.id)}
                            style={{ background: selected?.id === candidate.id ? "var(--surface-3)" : undefined }}
                          >
                            <td className="metric">{candidate.rank}</td>
                            <td>
                              <div className="text-[12px] font-medium">{shortName(candidate)}</div>
                              {shortName(candidate) !== candidate.des && (
                                <div className="metric text-[9.5px]" style={{ color: "var(--faint)" }}>{candidate.des}</div>
                              )}
                            </td>
                            <td className="metric font-semibold" style={{ color: scoreColor(candidate.score) }}>{fmt(candidate.score, 4)}</td>
                            <td className="metric hidden sm:table-cell" style={{ color: "var(--accent)" }} title="Share of seeded weight draws in which this candidate ranked first">
                              {finding && finding.top1_freq !== null
                                ? pct(finding.top1_freq, 1)
                                : findingsQuery.isLoading ? "…" : "—"}
                            </td>
                            <td className="hidden md:table-cell">
                              {pareto === undefined ? (
                                <span className="metric text-[10px]" style={{ color: "var(--faint)" }}>—</span>
                              ) : (
                                <Badge tone={pareto ? "good" : "neutral"}>{pareto ? "Efficient" : "Dominated"}</Badge>
                              )}
                            </td>
                            <td className="metric hidden sm:table-cell">{fmt(candidate.min_dv_km_s, 3)}</td>
                            <td className="metric hidden sm:table-cell">{fmt(candidate.min_dv_duration_days, 0)}</td>
                            <td className="metric hidden sm:table-cell">{fmt(candidate.diameter_km, 4)}</td>
                            <td className="metric hidden text-[10.5px] sm:table-cell" style={{ color: "var(--faint)" }}>{candidate.baseline_rank ?? "—"}</td>
                            <td className="hidden sm:table-cell">
                              {delta === 0 ? (
                                <span className="metric text-[10px]" style={{ color: "var(--faint)" }}>—</span>
                              ) : (
                                <span className="metric inline-flex items-center gap-0.5 text-[10.5px]" style={{ color: delta > 0 ? "var(--success)" : "var(--error)" }}>
                                  {delta > 0 ? <ArrowUp size={11} /> : <ArrowDown size={11} />}
                                  {Math.abs(delta)}
                                </span>
                              )}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
                <div className="border-t px-4 py-2 text-[10px] leading-snug" style={{ borderColor: "var(--border)", color: "var(--faint)" }}>
                  Baseline ranks use equal weights over the same active criteria and normalisation; movement is
                  computed by the backend, not inferred in the browser. Win share is the share of seeded weight
                  draws in which the candidate ranked first under this profile. The draws track the top 10
                  candidates, so deeper rows show a dash. A 0.0% value means the candidate never came first in
                  these draws and can still lead the active profile. Pareto status comes from the same ranking
                  engine. Win share describes preference sensitivity, not mission success.
                </div>
              </>
            )}
          </Panel>

          <div className="grid gap-4 lg:grid-cols-2 [&>*]:min-w-0">
            <Panel>
              <PanelHeader title="Selected candidate breakdown" subtitle={selected ? `${selected.des} · rank ${selected.rank}` : "Select a row"} />
              <div className="p-4">
                {selected?.breakdown?.length ? (
                  <>
                    <ContributionBars breakdown={selected.breakdown} score={selected.score} />
                    <div className="mt-3 flex gap-2">
                      <Link to={`/asteroids/${selected.id}`} className="btn !py-1.5 !text-[11px]">Open profile</Link>
                      <Link to="/compare" className="btn !py-1.5 !text-[11px]">Compare</Link>
                    </div>
                  </>
                ) : (
                  <Note tone="info">Select a candidate to inspect the weighted calculation.</Note>
                )}
              </div>
            </Panel>

            <Panel>
              <PanelHeader title="Top scores under this profile" subtitle="Composite score, backend-calculated" />
              {/* Horizontal bars keep the designation labels level and legible;
                  rotated labels collided with each other at this bar count. */}
              <div style={{ height: 300 }} className="px-2 py-2">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData} layout="vertical" margin={{ top: 4, right: 18, bottom: 4, left: 0 }} barCategoryGap="26%">
                    <CartesianGrid stroke="var(--grid)" strokeDasharray="3 3" horizontal={false} />
                    <XAxis type="number" domain={[0, 1]} tick={{ fill: "var(--faint)", fontSize: 9 }} stroke="var(--grid)" tickFormatter={(value) => Number(value).toFixed(2)} />
                    <YAxis type="category" dataKey="name" width={76} interval={0} tick={{ fill: "var(--muted)", fontSize: 9.5 }} stroke="var(--grid)" />
                    <Tooltip formatter={(value: any) => [fmt(Number(value), 4), "Score"]} contentStyle={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: 12, fontSize: 11 }} />
                    <Bar dataKey="score" radius={[0, 3, 3, 0]}>
                      {chartData.map((entry) => <Cell key={entry.name} fill={entry.fill} />)}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Panel>
          </div>

          <Note tone="info">
            The weighted-sum model S<sub>i</sub> = Σ w<sub>j</sub> z<sub>ij</sub> assumes additive preference
            independence. A high score means “best fit to this stated preference vector on this dataset”, not a
            universally superior mission target.
          </Note>
        </div>
      </div>

      <Modal open={saveOpen} onClose={() => setSaveOpen(false)} title="Save mission profile">
        <div className="space-y-3">
          <Field label="Profile name">
            <input className="input" value={profileName} onChange={(event) => setProfileName(event.target.value)} placeholder="e.g. Low-fuel short-duration" />
          </Field>
          <Field label="Description">
            <textarea className="input min-h-[80px]" value={profileDescription} onChange={(event) => setProfileDescription(event.target.value)} placeholder="Why this preference vector is scientifically interesting" />
          </Field>
          <div className="panel-flat p-3 text-[11px]" style={{ color: "var(--muted)" }}>
            <div className="metric">{config.criteria.map((criterion) => `${criterion}: ${pct(config.weights[criterion], 1)}`).join(" · ")}</div>
            <div className="mt-1">Normalisation: {config.normalization}</div>
          </div>
          <div className="flex justify-end gap-2">
            <button className="btn" onClick={() => setSaveOpen(false)}>Cancel</button>
            <button className="btn btn-primary" disabled={!profileName.trim() || saveProfile.isPending} onClick={() => saveProfile.mutate()}>
              {saveProfile.isPending ? "Saving…" : "Save profile"}
            </button>
          </div>
        </div>
      </Modal>
    </>
  );
}
