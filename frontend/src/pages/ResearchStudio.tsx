import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Atom,
  CheckCircle2,
  Download,
  FileText,
  FlaskConical,
  Layers,
  Play,
  RefreshCw,
  ShieldCheck,
  TriangleAlert,
} from "lucide-react";
import {
  AsteroidProfile,
  BatchRow,
  Claim,
  Paper,
  ResearchSnapshot,
  researchApi,
} from "../lib/research";
import { Badge, EmptyState, ErrorBox, Field, Note, Panel, PanelHeader, PageHeader, Spinner } from "../components/ui";

type Tab = "compute" | "snapshots" | "paper" | "experiments";

const TABS: { key: Tab; label: string }[] = [
  { key: "compute", label: "Asteroid computation" },
  { key: "snapshots", label: "Research snapshots" },
  { key: "paper", label: "Manuscript & evidence" },
  { key: "experiments", label: "Experiments E1–E6" },
];

const STATUS_TONE: Record<string, "good" | "info" | "warn" | "bad" | "neutral" | "violet"> = {
  Verified: "good",
  Calculated: "info",
  Estimated: "warn",
  "Partially available": "warn",
  "Not calculable": "neutral",
  "Validation failed": "bad",
};

function fmt(value: unknown, digits = 4): string {
  if (value === null || value === undefined) return "—";
  if (typeof value === "boolean") return value ? "yes" : "no";
  if (typeof value === "number") {
    if (Number.isInteger(value)) return value.toLocaleString();
    return Math.abs(value) < 0.001 && value !== 0
      ? value.toExponential(3)
      : value.toFixed(digits).replace(/\.?0+$/, "");
  }
  return String(value);
}

function downloadCsv(rows: BatchRow[]) {
  if (!rows.length) return;
  const columns = Object.keys(rows[0]);
  const escape = (value: unknown) => {
    const text = value === null || value === undefined ? "" : String(value);
    return `"${text.replace(/"/g, '""')}"`;
  };
  const body = [columns.join(",")]
    .concat(rows.map((row) => columns.map((c) => escape((row as unknown as Record<string, unknown>)[c])).join(",")))
    .join("\n");
  const blob = new Blob([body], { type: "text/csv" });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = "astradecision-batch-computation.csv";
  anchor.click();
  URL.revokeObjectURL(url);
}

export default function ResearchStudio() {
  const [tab, setTab] = useState<Tab>("compute");
  const [identifier, setIdentifier] = useState("2010 JK1");
  const [albedo, setAlbedo] = useState("");
  const [profile, setProfile] = useState<AsteroidProfile | null>(null);
  const [batchText, setBatchText] = useState("433, 1943, 2010 JK1");
  const [batchRows, setBatchRows] = useState<BatchRow[]>([]);
  const [selected, setSelected] = useState<ResearchSnapshot | null>(null);
  const [paper, setPaper] = useState<Paper | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [experimentResult, setExperimentResult] = useState<Record<string, unknown> | null>(null);

  const queryClient = useQueryClient();
  const registryQuery = useQuery({ queryKey: ["compute-registry"], queryFn: researchApi.registry });
  const overviewQuery = useQuery({ queryKey: ["research-overview"], queryFn: researchApi.overview });

  const compute = useMutation({
    mutationFn: () => researchApi.compute(identifier.trim(), albedo ? Number(albedo) : undefined),
    onSuccess: (data) => {
      setProfile(data);
      setMessage(`Computed ${data.sections.reduce((sum, section) => sum + section.items.length, 0)} quantities for ${data.identity.designation}.`);
      queryClient.invalidateQueries({ queryKey: ["research-overview"] });
    },
    onError: (error: Error) => setMessage(error.message),
  });

  const batch = useMutation({
    mutationFn: () => researchApi.batch(batchText.split(",").map((item) => item.trim()).filter(Boolean)),
    onSuccess: (data) => {
      setBatchRows(data.rows);
      setMessage(`${data.count} objects computed in one batch${data.errors.length ? `; ${data.errors.length} failed` : ""}.`);
    },
    onError: (error: Error) => setMessage(error.message),
  });

  const [snapshotName, setSnapshotName] = useState("");
  const [criteria, setCriteria] = useState<string[]>(["delta_v", "duration", "diameter"]);
  const [normalization, setNormalization] = useState("minmax");
  const [simulations, setSimulations] = useState(500);
  const [seed, setSeed] = useState(20261129);

  const createSnapshot = useMutation({
    mutationFn: () =>
      researchApi.createSnapshot({
        name: snapshotName.trim() || `Snapshot ${new Date().toISOString().slice(0, 16)}`,
        criteria,
        normalization,
        simulations,
        seed,
      }),
    onSuccess: (data) => {
      setSelected(data);
      setPaper(null);
      setMessage(`Snapshot created: ${data.uid}. Checksum ${data.checksum.slice(0, 12)}…`);
      queryClient.invalidateQueries({ queryKey: ["research-overview"] });
    },
    onError: (error: Error) => setMessage(error.message),
  });

  const reproduce = useMutation({
    mutationFn: (uid: string) => researchApi.reproduce(uid),
    onSuccess: (data) => {
      setMessage(
        data.identical
          ? `Reproduced exactly: recomputed checksum equals the stored checksum (${data.duration_ms} ms).`
          : "Reproduction differs from the stored checksum. Investigate before publishing.",
      );
    },
    onError: (error: Error) => setMessage(error.message),
  });

  const generatePaper = useMutation({
    mutationFn: (uid: string) => researchApi.generatePaper(uid),
    onSuccess: (data) => {
      setPaper(data);
      setMessage(
        data.verification?.verified
          ? `Manuscript v${data.version} generated. ${data.claims} numerical claims verified against the snapshot.`
          : "Manuscript generated, but claim verification failed.",
      );
      queryClient.invalidateQueries({ queryKey: ["research-overview"] });
    },
    onError: (error: Error) => setMessage(error.message),
  });

  const approve = useMutation({
    mutationFn: (uid: string) => researchApi.approve(uid),
    onSuccess: (data) => {
      if (paper) setPaper({ ...paper, approved: data.approved });
      setMessage("Manuscript approved. Every claim still matches its snapshot.");
    },
    onError: (error: Error) => setMessage(error.message),
  });

  const runExperiment = useMutation({
    mutationFn: (key: string) => researchApi.runExperiment(key, selected?.uid),
    onSuccess: (data) => setExperimentResult(data),
    onError: (error: Error) => setMessage(error.message),
  });

  const openSnapshot = (snapshot: ResearchSnapshot) => {
    setSelected(snapshot);
    setPaper(null);
    setTab("paper");
  };

  const claims: Claim[] = paper?.claims_detail || [];

  return (
    <>
      <PageHeader
        eyebrow="Workspace 05 · Unified scientific engine"
        title="Research studio"
        description={
          <>
            One computation engine produces every derived value. An asteroid profile, a batch
            comparison, a research snapshot and the generated manuscript all read the same stored
            result, with the formula, inputs, units and provenance recorded beside each number.
          </>
        }
        actions={
          <span className="chip">
            {registryQuery.data?.calculations.length ?? 0} documented calculations ·{" "}
            {registryQuery.data?.calculation_version ?? "calc"}
          </span>
        }
      />

      <div className="mb-4 flex flex-wrap gap-1.5">
        {TABS.map((item) => (
          <button
            key={item.key}
            className="btn !py-1.5 !text-[11.5px]"
            style={tab === item.key ? { borderColor: "var(--accent)", color: "var(--accent)" } : undefined}
            onClick={() => setTab(item.key)}
          >
            {item.label}
          </button>
        ))}
      </div>

      {message && (
        <div className="mb-4">
          <Note tone={message.toLowerCase().includes("fail") || message.toLowerCase().includes("differs") ? "warn" : "info"}>
            {message}
          </Note>
        </div>
      )}

      {tab === "compute" && (
        <div className="grid gap-4">
          <Panel>
            <PanelHeader
              title="Computation profile"
              subtitle="Search by designation, SPK-ID or name. Every section reports its own validation status."
              icon={<Atom size={15} />}
            />
            <div className="grid gap-3 p-4 sm:grid-cols-[1fr_180px_auto]">
              <Field label="Asteroid identifier" hint="Examples: 433, 20000433, Eros, 2010 JK1 (NHATS population).">
                <input
                  className="input"
                  value={identifier}
                  onChange={(event) => setIdentifier(event.target.value)}
                  onKeyDown={(event) => event.key === "Enter" && compute.mutate()}
                  placeholder="433"
                />
              </Field>
              <Field label="Assumed albedo (optional)" hint="Only used when no albedo exists. The result is labelled Estimated.">
                <input
                  className="input"
                  type="number"
                  min={0.01}
                  max={1}
                  step={0.01}
                  value={albedo}
                  onChange={(event) => setAlbedo(event.target.value)}
                  placeholder="—"
                />
              </Field>
              <div className="flex items-end">
                <button className="btn btn-primary" disabled={!identifier.trim() || compute.isPending} onClick={() => compute.mutate()}>
                  <Play size={14} /> {compute.isPending ? "Computing…" : "Compute"}
                </button>
              </div>
            </div>
            {compute.isError && <div className="px-4 pb-4"><ErrorBox error={compute.error} /></div>}
          </Panel>

          {profile && (
            <>
              <Panel>
                <PanelHeader
                  title={profile.identity.full_name || profile.identity.designation}
                  subtitle={`${profile.identity.domains.join(" · ")} · calculation version ${profile.identity.calculation_version}`}
                  actions={
                    <div className="flex flex-wrap gap-1.5">
                      {Object.entries(profile.status_summary).map(([key, status]) => (
                        <Badge key={key} tone={STATUS_TONE[status] || "neutral"}>
                          {key}: {status}
                        </Badge>
                      ))}
                    </div>
                  }
                />
                <div className="grid gap-x-6 gap-y-2 p-4 text-[11.5px] sm:grid-cols-2 lg:grid-cols-4">
                  {[
                    ["Designation", profile.identity.designation],
                    ["Stable identifier", profile.identity.stable_id],
                    ["Published class", profile.identity.classification],
                    ["Derived group", profile.identity.group],
                    ["Potential hazard", fmt(profile.identity.pha)],
                    ["Provenance digest", `${profile.input_digest.slice(0, 16)}…`],
                    ["Stored records", profile.stored ? `${profile.stored.created} new, ${profile.stored.reused} reused` : "—"],
                    ["Assumed albedo", profile.assumed_albedo ?? "none"],
                  ].map(([label, value]) => (
                    <div key={label} className="flex items-baseline justify-between gap-2 border-b py-1" style={{ borderColor: "var(--border)" }}>
                      <span style={{ color: "var(--muted)" }}>{label}</span>
                      <span className="metric text-right">{value}</span>
                    </div>
                  ))}
                </div>
              </Panel>

              {profile.sections.map((section) => (
                <Panel key={section.key}>
                  <PanelHeader
                    title={section.title}
                    subtitle={section.note || undefined}
                    actions={<Badge tone={STATUS_TONE[section.status] || "neutral"}>{section.status}</Badge>}
                  />
                  {section.items.length === 0 ? (
                    <p className="px-4 py-4 text-[11.5px]" style={{ color: "var(--muted)" }}>
                      No calculation is available for this section. The reason is recorded above; no value is substituted.
                    </p>
                  ) : (
                    <div className="overflow-x-auto scroll-thin">
                      <table className="data-table">
                        <thead>
                          <tr>
                            <th>Quantity</th>
                            <th>Value</th>
                            <th>Unit</th>
                            <th>Status</th>
                            <th>Equation / reason</th>
                          </tr>
                        </thead>
                        <tbody>
                          {section.items.map((item, index) => (
                            <tr key={`${item.calculation_id}-${index}`}>
                              <td>
                                <div className="text-[11.5px]">{item.name || item.calculation_id}</div>
                                <div className="metric text-[9.5px]" style={{ color: "var(--faint)" }}>{item.calculation_id}</div>
                              </td>
                              <td className="metric">{fmt(item.value, 6)}</td>
                              <td className="text-[11px]" style={{ color: "var(--muted)" }}>{item.unit}</td>
                              <td><Badge tone={STATUS_TONE[item.status] || "neutral"}>{item.status}</Badge></td>
                              <td className="text-[10.5px]" style={{ color: "var(--muted)", maxWidth: 380 }}>
                                {item.equation ? <span className="metric">{item.equation}</span> : "—"}
                                {item.reason && <div style={{ color: "var(--warning)" }}>{item.reason}</div>}
                                {item.notes?.length ? <div style={{ color: "var(--faint)" }}>{item.notes.join(" · ")}</div> : null}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </Panel>
              ))}

              <Panel>
                <PanelHeader title="Data reliability" subtitle="Missing inputs, source conflicts and validation warnings." icon={<ShieldCheck size={15} />} />
                <div className="grid gap-3 p-4 text-[11.5px] sm:grid-cols-2">
                  <div>
                    <div className="label mb-1">Missing inputs</div>
                    {profile.reliability.missing_inputs.length ? (
                      <div className="flex flex-wrap gap-1">{profile.reliability.missing_inputs.slice(0, 24).map((item) => <Badge key={item} tone="warn">{item}</Badge>)}</div>
                    ) : <span style={{ color: "var(--muted)" }}>None recorded.</span>}
                  </div>
                  <div>
                    <div className="label mb-1">Validation warnings</div>
                    {profile.reliability.validation_warnings.length ? (
                      <ul className="list-disc pl-4" style={{ color: "var(--warning)" }}>{profile.reliability.validation_warnings.map((item) => <li key={item}>{item}</li>)}</ul>
                    ) : <span style={{ color: "var(--muted)" }}>None. Published and derived values agree within tolerance.</span>}
                  </div>
                </div>
              </Panel>
            </>
          )}

          <Panel>
            <PanelHeader
              title="Batch computation"
              subtitle="Compute the same quantities for several objects and export the comparison."
              icon={<Layers size={15} />}
              actions={
                <button className="btn !py-1 !text-[11px]" disabled={!batchRows.length} onClick={() => downloadCsv(batchRows)}>
                  <Download size={13} /> CSV
                </button>
              }
            />
            <div className="grid gap-3 p-4">
              <Field label="Identifiers (comma separated)">
                <input className="input" value={batchText} onChange={(event) => setBatchText(event.target.value)} />
              </Field>
              <button className="btn" disabled={batch.isPending} onClick={() => batch.mutate()}>
                <Play size={14} /> {batch.isPending ? "Computing…" : "Run batch"}
              </button>
              {batchRows.length > 0 && (
                <div className="overflow-x-auto scroll-thin">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Object</th><th>Class</th><th>a (AU)</th><th>e</th><th>i (°)</th>
                        <th>q (AU)</th><th>Q (AU)</th><th>Period (d)</th><th>Group</th><th>Diameter</th>
                      </tr>
                    </thead>
                    <tbody>
                      {batchRows.map((row) => (
                        <tr key={row.designation}>
                          <td>
                            <div className="text-[11.5px]">{row.full_name || row.designation}</div>
                            <div className="metric text-[9.5px]" style={{ color: "var(--faint)" }}>{row.stable_id}</div>
                          </td>
                          <td>{row.classification || "—"}</td>
                          <td className="metric">{fmt(row.semi_major_axis_au)}</td>
                          <td className="metric">{fmt(row.eccentricity)}</td>
                          <td className="metric">{fmt(row.inclination_deg)}</td>
                          <td className="metric">{fmt(row.perihelion_au)}</td>
                          <td className="metric">{fmt(row.aphelion_au)}</td>
                          <td className="metric">{fmt(row.period_days, 2)}</td>
                          <td>{row.derived_group || "—"}</td>
                          <td className="metric">{fmt(row.diameter_km)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </Panel>
        </div>
      )}

      {tab === "snapshots" && (
        <div className="grid gap-4 xl:grid-cols-[1fr_1.2fr]">
          <Panel>
            <PanelHeader title="New research snapshot" subtitle="Runs the real analysis engine and stores a checksummed bundle." icon={<FlaskConical size={15} />} />
            <div className="grid gap-3 p-4">
              <Field label="Name">
                <input className="input" value={snapshotName} onChange={(event) => setSnapshotName(event.target.value)} placeholder="e.g. Balanced screening, 500 simulations" />
              </Field>
              <div>
                <div className="label mb-1.5">Criteria</div>
                <div className="flex flex-wrap gap-1.5">
                  {(registryQuery.data ? ["delta_v", "duration", "diameter", "occ"] : ["delta_v", "duration", "diameter"]).map((key) => {
                    const active = criteria.includes(key);
                    return (
                      <button key={key} className="btn !py-1 !text-[11px]"
                              style={active ? { borderColor: "var(--accent)", color: "var(--accent)" } : undefined}
                              onClick={() => setCriteria((current) => current.includes(key)
                                ? (current.length === 1 ? current : current.filter((item) => item !== key))
                                : [...current, key])}>
                        {key}{key === "occ" ? " (exploratory)" : ""}
                      </button>
                    );
                  })}
                </div>
              </div>
              <div className="grid gap-2 sm:grid-cols-3">
                <Field label="Normalisation">
                  <select className="input" value={normalization} onChange={(event) => setNormalization(event.target.value)}>
                    <option value="minmax">min–max</option>
                    <option value="percentile">percentile</option>
                  </select>
                </Field>
                <Field label="Simulations">
                  <input className="input" type="number" min={100} max={20000} step={100} value={simulations}
                         onChange={(event) => setSimulations(Number(event.target.value))} />
                </Field>
                <Field label="Seed">
                  <input className="input" type="number" value={seed} onChange={(event) => setSeed(Number(event.target.value))} />
                </Field>
              </div>
              <Note tone="warn">
                Criteria share equal weight in this form. The snapshot records the weights, normalisation,
                seed and calculation version, so the same configuration reproduces the same checksum.
              </Note>
              <button className="btn btn-primary" disabled={createSnapshot.isPending} onClick={() => createSnapshot.mutate()}>
                <RefreshCw size={14} /> {createSnapshot.isPending ? "Computing evidence…" : "Create snapshot"}
              </button>
              {createSnapshot.isError && <ErrorBox error={createSnapshot.error} />}
            </div>
          </Panel>

          <Panel className="overflow-hidden">
            <PanelHeader title="Stored snapshots" subtitle="Immutable evidence bundles. Open one to generate its manuscript." />
            {overviewQuery.isLoading ? <Spinner label="Loading snapshots…" /> : (overviewQuery.data?.snapshots.length ?? 0) === 0 ? (
              <EmptyState title="No research snapshots yet" description="Create one on the left." compact />
            ) : (
              <ul className="divide-y" style={{ borderColor: "var(--border)" }}>
                {overviewQuery.data!.snapshots.map((snapshot) => (
                  <li key={snapshot.uid} className="px-4 py-3">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div className="min-w-0">
                        <div className="text-[12.5px] font-medium">{snapshot.name}</div>
                        <div className="metric text-[9.5px]" style={{ color: "var(--faint)" }}>{snapshot.uid}</div>
                        <div className="mt-1 flex flex-wrap gap-1.5">
                          <Badge tone="info">{snapshot.dataset_kind}</Badge>
                          <Badge tone="neutral">{snapshot.summary?.ranked ?? "—"} ranked</Badge>
                          <Badge tone="neutral">{snapshot.summary?.pareto_count ?? "—"} Pareto</Badge>
                          <Badge tone={STATUS_TONE[snapshot.dataset_kind === "nhats" ? "Calculated" : "Verified"]}>checksum {snapshot.checksum.slice(0, 10)}…</Badge>
                        </div>
                      </div>
                      <div className="flex shrink-0 flex-wrap gap-1.5">
                        <button className="btn !py-1 !text-[11px]" onClick={() => openSnapshot(snapshot)}>
                          <FileText size={13} /> Open
                        </button>
                        <button className="btn !py-1 !text-[11px]" disabled={reproduce.isPending} onClick={() => reproduce.mutate(snapshot.uid)}>
                          <RefreshCw size={13} /> Reproduce
                        </button>
                      </div>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Panel>
        </div>
      )}

      {tab === "paper" && (
        <div className="grid gap-4">
          {!selected ? (
            <Panel><EmptyState title="Select a research snapshot" description="Open a snapshot from the previous tab to generate its manuscript." action={<button className="btn" onClick={() => setTab("snapshots")}>Go to snapshots</button>} /></Panel>
          ) : (
            <>
              <Panel>
                <PanelHeader
                  title={`Manuscript for ${selected.name}`}
                  subtitle={`Snapshot ${selected.uid} · checksum ${selected.checksum.slice(0, 16)}… · dataset ${selected.dataset_uid}`}
                  icon={<FileText size={15} />}
                  actions={
                    <button className="btn btn-primary !py-1 !text-[11px]" disabled={generatePaper.isPending} onClick={() => generatePaper.mutate(selected.uid)}>
                      <Play size={13} /> {generatePaper.isPending ? "Generating…" : paper ? "Regenerate" : "Generate manuscript"}
                    </button>
                  }
                />
                <div className="flex flex-wrap gap-2 p-4">
                  <button className="btn !py-1 !text-[11px]" onClick={() => openSnapshot(selected)}>
                    <RefreshCw size={13} /> Reload snapshot
                  </button>
                  <button className="btn !py-1 !text-[11px]" disabled={reproduce.isPending} onClick={() => reproduce.mutate(selected.uid)}>
                    <ShieldCheck size={13} /> Reproduce checksum
                  </button>
                  {paper && (
                    <>
                      {(["md", "json", "docx", "pdf", "csv"] as const).map((fmt) => (
                        <a key={fmt} className="btn !py-1 !text-[11px]" href={researchApi.fileUrl(paper.uid, fmt)}>
                          <Download size={13} /> {fmt.toUpperCase()}
                        </a>
                      ))}
                      <button className="btn !py-1 !text-[11px]" disabled={paper.approved || approve.isPending} onClick={() => approve.mutate(paper.uid)}>
                        <CheckCircle2 size={13} /> {paper.approved ? "Approved" : "Approve"}
                      </button>
                    </>
                  )}
                </div>
                {paper?.verification && (
                  <div className="px-4 pb-4">
                    <Note tone={paper.verification.verified ? "good" : "warn"}>
                      {paper.verification.verified
                        ? `Claim–evidence check passed: ${paper.verification.claims} numerical statements match the snapshot exactly.`
                        : `Claim–evidence check failed for ${paper.verification.mismatches.length} statement(s).`}
                    </Note>
                  </div>
                )}
              </Panel>

              {paper && (
                <>
                  <div className="grid gap-4 md:grid-cols-3">
                    {["score_histogram", "score_vs_delta_v", "monte_carlo_winners"].map((name, index) => (
                      <Panel key={name} className="overflow-hidden">
                        <PanelHeader title={["Score distribution", "Score vs delta-v", "Monte Carlo winners"][index]} subtitle={`Figure ${index + 1} from the snapshot`} />
                        <img src={researchApi.figureUrl(selected.uid, name)} alt={name} className="w-full" />
                      </Panel>
                    ))}
                  </div>

                  <Panel className="overflow-hidden">
                    <PanelHeader title={`Claim-to-evidence map · ${claims.length} statements`} subtitle="Each row is a numerical statement in the manuscript and the exact snapshot path it came from." />
                    <div className="max-h-[420px] overflow-auto scroll-thin">
                      <table className="data-table">
                        <thead><tr><th>Claim</th><th>Section</th><th>Statement</th><th>Value</th><th>Unit</th><th>Evidence path</th></tr></thead>
                        <tbody>
                          {claims.map((claim) => (
                            <tr key={claim.id}>
                              <td className="metric">{claim.id}</td>
                              <td>{claim.section}</td>
                              <td>{claim.label}</td>
                              <td className="metric">{fmt(claim.value, 6)}</td>
                              <td>{claim.unit || "—"}</td>
                              <td className="metric text-[10px]" style={{ color: "var(--muted)" }}>{claim.path}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </Panel>

                  <Panel>
                    <PanelHeader title="Manuscript preview" subtitle="Markdown rendered from the same blocks exported to DOCX and PDF." />
                    <pre className="max-h-[520px] overflow-auto scroll-thin whitespace-pre-wrap px-4 py-4 text-[11px] leading-relaxed" style={{ color: "var(--muted)" }}>
                      {paper.markdown}
                    </pre>
                  </Panel>
                </>
              )}
            </>
          )}
        </div>
      )}

      {tab === "experiments" && (
        <div className="grid gap-4">
          <Note tone="info">
            E1 is served from the frozen recorded bundle so the original evidence is preserved.
            E5 needs two complete acquisitions and reports itself unavailable rather than inventing
            a comparison. E2, E3, E4 and E6 run on the selected snapshot or on a fresh computation.
          </Note>
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {(overviewQuery.data?.experiments || []).map((experiment) => (
              <Panel key={experiment.key}>
                <PanelHeader
                  title={`${experiment.key} · ${experiment.title}`}
                  subtitle={experiment.note}
                  actions={<Badge tone={experiment.status === "frozen" ? "violet" : experiment.status === "recomputable" ? "good" : "warn"}>{experiment.status}</Badge>}
                />
                <div className="p-4">
                  <button className="btn !py-1 !text-[11px]" disabled={runExperiment.isPending} onClick={() => runExperiment.mutate(experiment.key)}>
                    <Play size={13} /> Run
                  </button>
                  {selected && <span className="ml-2 text-[10px]" style={{ color: "var(--faint)" }}>on {selected.name}</span>}
                </div>
              </Panel>
            ))}
          </div>
          {experimentResult && (
            <Panel>
              <PanelHeader
                title={`Experiment ${String(experimentResult.key)} result`}
                subtitle={String(experimentResult.status || "")}
                icon={<FlaskConical size={15} />}
              />
              <div className="max-h-[420px] overflow-auto scroll-thin p-4">
                <pre className="whitespace-pre-wrap text-[10.5px]" style={{ color: "var(--muted)" }}>
                  {JSON.stringify(experimentResult, null, 2)}
                </pre>
              </div>
            </Panel>
          )}
          {!overviewQuery.data?.experiments.length && (
            <Panel><EmptyState title="Experiment registry unavailable" description="The API did not return the E1–E6 definitions." icon={<TriangleAlert size={18} />} /></Panel>
          )}
        </div>
      )}
    </>
  );
}
