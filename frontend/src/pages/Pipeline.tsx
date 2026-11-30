import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  CheckCircle2,
  CircleDashed,
  Play,
  RefreshCw,
  RotateCcw,
  ScatterChart,
  SlidersHorizontal,
  TerminalSquare,
  Wifi,
  XCircle,
} from "lucide-react";
import { useAnalysisConfig, useApp } from "../context/AppContext";
import { api, type PipelineJob } from "../lib/api";
import { fmt, relativeTime, utcDate } from "../lib/format";
import { Badge, ErrorBox, Field, Note, Panel, PanelHeader, PageHeader, ProgressBar, Spinner } from "../components/ui";

const STAGE_ORDER: Record<string, string[]> = {
  acquire: ["connectivity", "nhats_retrieval", "sbdb_retrieval", "raw_snapshot", "matching", "cleaning", "validation", "persistence", "complete"],
  rank: ["prepare", "normalize", "score", "pareto", "persist", "complete"],
  pareto: ["prepare", "normalize", "dominance", "complete"],
  monte_carlo: ["prepare", "sample", "aggregate", "complete"],
  sensitivity: ["prepare", "sweeps", "complete"],
  connectivity: ["connectivity", "complete"],
};

const KIND_LABELS: Record<string, string> = {
  acquire: "Dataset acquisition",
  connectivity: "API connectivity probe",
  rank: "Composite ranking",
  pareto: "Pareto analysis",
  monte_carlo: "Monte Carlo simulation",
  sensitivity: "Sensitivity analysis",
};

export default function Pipeline() {
  const { status, config, notify } = useApp();
  const analysisConfig = useAnalysisConfig();
  const queryClient = useQueryClient();

  const [dv, setDv] = useState(6);
  const [dur, setDur] = useState(360);
  const [stay, setStay] = useState(8);
  const [launch, setLaunch] = useState("2020-2045");
  const [selectedJob, setSelectedJob] = useState<string | null>(null);
  const [connectivity, setConnectivity] = useState<Record<string, any> | null>(null);
  const [checking, setChecking] = useState(false);

  const jobsQuery = useQuery({
    queryKey: ["jobs"],
    queryFn: api.jobs,
    refetchInterval: (query) => {
      const jobs = (query.state.data as { jobs: PipelineJob[] } | undefined)?.jobs || [];
      return jobs.some((job) => job.status === "running" || job.status === "queued") ? 1500 : 8000;
    },
  });

  const startJob = useMutation({
    mutationFn: (variables: { kind: string; config: Record<string, unknown> }) => api.startJob(variables.kind, variables.config),
    onSuccess: (job) => {
      setSelectedJob(job.uid);
      queryClient.invalidateQueries({ queryKey: ["jobs"] });
      notify(`${KIND_LABELS[job.kind] || job.kind} queued`);
    },
    onError: (error: Error) => notify(error.message),
  });

  const retryJob = useMutation({
    mutationFn: (uid: string) => api.retryJob(uid),
    onSuccess: (job) => {
      setSelectedJob(String(job.uid));
      queryClient.invalidateQueries({ queryKey: ["jobs"] });
      notify("Job retried");
    },
    onError: (error: Error) => notify(error.message),
  });

  const checkConnectivity = async () => {
    setChecking(true);
    try {
      setConnectivity(await api.connectivity());
      notify("Connectivity check complete");
    } catch (error) {
      notify(error instanceof Error ? error.message : "Connectivity check failed");
    } finally {
      setChecking(false);
    }
  };

  const jobs = jobsQuery.data?.jobs || [];
  const active = jobs.filter((job) => job.status === "running" || job.status === "queued");
  const visibleJob = useMemo(
    () => jobs.find((job) => job.uid === selectedJob) || jobs[0],
    [jobs, selectedJob],
  );

  const runAnalysis = (kind: string, extra: Record<string, unknown> = {}) => {
    startJob.mutate({ kind, config: { ...analysisConfig, ...extra } });
  };

  return (
    <>
      <PageHeader
        eyebrow="Workspace 10 · API & pipeline control centre"
        title="Pipeline control"
        description="Trigger real acquisition and analysis jobs, watch actual stage progress, inspect logs and retry failures. Jobs are persisted server-side and duplicate concurrent runs of the same kind are rejected."
        actions={
          <button className="btn" onClick={() => { jobsQuery.refetch(); notify("Job list refreshed"); }}>
            <RefreshCw size={15} className={jobsQuery.isFetching ? "animate-spin" : ""} /> Refresh jobs
          </button>
        }
      />

      <div className="mb-4 grid gap-4 xl:grid-cols-[1fr_1fr]">
        <Panel>
          <PanelHeader
            title="Data acquisition"
            subtitle="Queries the official NHATS summary and the SBDB NEO table; raw payloads are written before processing."
            icon={<TerminalSquare size={15} />}
            actions={active.some((job) => job.kind === "acquire") ? <Badge tone="warn">acquisition running</Badge> : null}
          />
          <div className="grid gap-3 p-4 sm:grid-cols-2">
            <Field label="Maximum delta-v" hint="NHATS filter (km/s)">
              <select className="input" value={dv} onChange={(event) => setDv(Number(event.target.value))}>
                {[4, 5, 6, 7, 8, 9, 10, 11, 12].map((value) => <option key={value} value={value}>{value} km/s</option>)}
              </select>
            </Field>
            <Field label="Maximum duration" hint="NHATS filter (days)">
              <select className="input" value={dur} onChange={(event) => setDur(Number(event.target.value))}>
                {[60, 90, 120, 150, 180, 210, 240, 270, 300, 330, 360, 390, 420, 450].map((value) => <option key={value} value={value}>{value} days</option>)}
              </select>
            </Field>
            <Field label="Minimum stay" hint="Days at the asteroid">
              <select className="input" value={stay} onChange={(event) => setStay(Number(event.target.value))}>
                {[8, 16, 24, 32].map((value) => <option key={value} value={value}>{value} days</option>)}
              </select>
            </Field>
            <Field label="Launch window">
              <select className="input" value={launch} onChange={(event) => setLaunch(event.target.value)}>
                {["2020-2045", "2020-2025", "2025-2030", "2030-2035", "2035-2040", "2040-2045"].map((value) => <option key={value} value={value}>{value}</option>)}
              </select>
            </Field>
            <div className="sm:col-span-2">
              <button
                className="btn btn-primary w-full"
                onClick={() => startJob.mutate({ kind: "acquire", config: { dv, dur, stay, launch } })}
                disabled={startJob.isPending}
              >
                <Play size={15} /> Acquire new snapshot
              </button>
            </div>
            <div className="sm:col-span-2">
              <Note tone="warn">
                This performs outbound requests to ssd-api.jpl.nasa.gov. If the API is unavailable the job fails
                with the upstream error; the last verified snapshot remains active and is never replaced by
                fabricated data.
              </Note>
            </div>
          </div>
        </Panel>

        <div className="space-y-4">
          <Panel>
            <PanelHeader title="Connectivity probe" subtitle="Live checks against both documented endpoints" icon={<Wifi size={15} />} />
            <div className="p-4">
              <button className="btn w-full" onClick={checkConnectivity} disabled={checking}>
                <Activity size={15} /> {checking ? "Probing…" : "Check NHATS & SBDB connectivity"}
              </button>
              {connectivity && (
                <div className="mt-3 grid gap-2">
                  {Object.entries(connectivity.sources || {}).map(([source, info]: [string, any]) => (
                    <div key={source} className="flex items-center justify-between rounded-lg border px-3 py-2 text-[11px]" style={{ borderColor: "var(--border)" }}>
                      <span className="flex items-center gap-2">
                        {info.ok ? <CheckCircle2 size={14} style={{ color: "var(--success)" }} /> : <XCircle size={14} style={{ color: "var(--error)" }} />}
                        <span className="uppercase tracking-wide">{source}</span>
                      </span>
                      <span className="metric text-[10px]" style={{ color: "var(--muted)" }}>
                        {info.ok ? `v${info.version} · ${info.latency_ms} ms` : info.error?.slice(0, 60)}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </Panel>

          <Panel>
            <PanelHeader title="Analysis jobs" subtitle={`Uses the active profile: ${config.presetName}`} icon={<SlidersHorizontal size={15} />} />
            <div className="grid gap-2 p-4 sm:grid-cols-2">
              <button className="btn justify-start !py-2 !text-[11.5px]" onClick={() => runAnalysis("rank", { persist: true, limit: 10000 })} disabled={startJob.isPending || !status?.has_data}>
                <SlidersHorizontal size={13} /> Ranking run
              </button>
              <button className="btn justify-start !py-2 !text-[11.5px]" onClick={() => runAnalysis("pareto")} disabled={startJob.isPending || !status?.has_data}>
                <ScatterChart size={13} /> Pareto analysis
              </button>
              <button className="btn justify-start !py-2 !text-[11.5px]" onClick={() => runAnalysis("monte_carlo", { simulations: 10000, seed: 20261129, top_k: 10 })} disabled={startJob.isPending || !status?.has_data}>
                <Activity size={13} /> Monte Carlo (10k)
              </button>
              <button className="btn justify-start !py-2 !text-[11.5px]" onClick={() => runAnalysis("sensitivity", { top_k: 10, steps: 11 })} disabled={startJob.isPending || !status?.has_data}>
                <Activity size={13} /> Sensitivity analysis
              </button>
              {!status?.has_data && <div className="sm:col-span-2"><Note tone="warn">Analysis jobs require a completed dataset snapshot.</Note></div>}
            </div>
          </Panel>
        </div>
      </div>

      <div className="grid gap-4 xl:grid-cols-[1fr_1.1fr]">
        <Panel className="overflow-hidden">
          <PanelHeader title="Job history" subtitle="Persisted server-side · newest first" actions={<Badge tone={active.length ? "warn" : "good"}>{active.length ? `${active.length} active` : "idle"}</Badge>} />
          {jobsQuery.isError && <div className="p-4"><ErrorBox error={jobsQuery.error} /></div>}
          {jobsQuery.isLoading && <Spinner label="Loading jobs…" />}
          <div className="max-h-[560px] overflow-auto scroll-thin">
            {jobs.map((job) => (
              <button
                key={job.uid}
                onClick={() => setSelectedJob(job.uid)}
                className="block w-full border-b px-4 py-3 text-left transition hover:bg-[var(--surface-2)]"
                style={{ borderColor: "var(--border)", background: visibleJob?.uid === job.uid ? "var(--surface-3)" : undefined }}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="flex items-center gap-2 text-[12px] font-medium">
                    {job.status === "running" ? <CircleDashed size={13} className="animate-spin" style={{ color: "var(--accent)" }} /> :
                      job.status === "succeeded" ? <CheckCircle2 size={13} style={{ color: "var(--success)" }} /> :
                        job.status === "failed" ? <XCircle size={13} style={{ color: "var(--error)" }} /> :
                          <CircleDashed size={13} style={{ color: "var(--faint)" }} />}
                    {KIND_LABELS[job.kind] || job.kind}
                  </span>
                  <Badge tone={job.status === "succeeded" ? "good" : job.status === "failed" ? "bad" : job.status === "running" ? "info" : "neutral"}>
                    {job.status}
                  </Badge>
                </div>
                <div className="mt-1 text-[10.5px]" style={{ color: "var(--muted)" }}>{job.message}</div>
                <div className="mt-1.5"><ProgressBar value={job.progress} tone={job.status === "failed" ? "var(--error)" : job.status === "succeeded" ? "var(--success)" : "var(--accent)"} /></div>
                <div className="metric mt-1 flex justify-between text-[9px]" style={{ color: "var(--faint)" }}>
                  <span>{job.uid.slice(0, 8)}… · stage {job.stage}</span>
                  <span>{relativeTime(job.created_at)} · {fmt(job.progress, 0)}%</span>
                </div>
              </button>
            ))}
            {!jobs.length && !jobsQuery.isLoading && (
              <div className="p-6 text-center text-[11px]" style={{ color: "var(--muted)" }}>No jobs yet. Start an acquisition or analysis above.</div>
            )}
          </div>
        </Panel>

        <Panel className="overflow-hidden">
          <PanelHeader
            title="Job detail"
            subtitle={visibleJob ? `${visibleJob.uid}` : "Select a job"}
            actions={visibleJob && (
              <div className="flex gap-2">
                {visibleJob.status !== "running" && visibleJob.status !== "queued" && (
                  <button className="btn !py-1 !text-[10.5px]" onClick={() => retryJob.mutate(visibleJob.uid)} disabled={retryJob.isPending}>
                    <RotateCcw size={12} /> Retry
                  </button>
                )}
                <Badge tone={visibleJob.status === "failed" ? "bad" : visibleJob.status === "succeeded" ? "good" : "info"}>{visibleJob.status}</Badge>
              </div>
            )}
          />
          {!visibleJob && <div className="p-6 text-[11px]" style={{ color: "var(--muted)" }}>No job selected.</div>}
          {visibleJob && (
            <div className="space-y-4 p-4">
              <div className="grid grid-cols-2 gap-2 text-[11px] sm:grid-cols-4">
                <div><div className="label">Kind</div><div>{KIND_LABELS[visibleJob.kind] || visibleJob.kind}</div></div>
                <div><div className="label">Stage</div><div className="metric">{visibleJob.stage}</div></div>
                <div><div className="label">Started</div><div className="metric text-[10px]">{utcDate(visibleJob.started_at)}</div></div>
                <div><div className="label">Finished</div><div className="metric text-[10px]">{utcDate(visibleJob.finished_at)}</div></div>
              </div>

              <div>
                <div className="label mb-2">Stage timeline</div>
                <div className="flex flex-wrap items-center gap-1.5">
                  {(STAGE_ORDER[visibleJob.kind] || [visibleJob.stage]).map((stage) => {
                    const stages = STAGE_ORDER[visibleJob.kind] || [];
                    const currentIndex = stages.indexOf(visibleJob.stage);
                    const index = stages.indexOf(stage);
                    const done = visibleJob.status === "succeeded" || index < currentIndex;
                    const isCurrent = stage === visibleJob.stage && visibleJob.status === "running";
                    return (
                      <span
                        key={stage}
                        className="rounded-full border px-2 py-0.5 text-[9.5px]"
                        style={{
                          borderColor: done ? "color-mix(in srgb, var(--success) 40%, transparent)" : isCurrent ? "var(--border-strong)" : "var(--border)",
                          background: done ? "color-mix(in srgb, var(--success) 10%, transparent)" : isCurrent ? "color-mix(in srgb, var(--accent) 10%, transparent)" : "transparent",
                          color: done ? "var(--success)" : isCurrent ? "var(--accent)" : "var(--faint)",
                        }}
                      >
                        {stage}
                      </span>
                    );
                  })}
                </div>
              </div>

              {visibleJob.error && <ErrorBox error={new Error(visibleJob.error)} />}

              <div>
                <div className="label mb-1.5">Configuration</div>
                <pre className="max-h-32 overflow-auto scroll-thin rounded-lg p-2 text-[9.5px]" style={{ background: "var(--surface-3)" }}>
                  {JSON.stringify(visibleJob.config, null, 2)}
                </pre>
              </div>

              <div>
                <div className="label mb-1.5">Logs ({visibleJob.logs.length})</div>
                <div className="max-h-56 overflow-auto scroll-thin rounded-lg p-2" style={{ background: "var(--surface-3)" }}>
                  {visibleJob.logs.map((entry, index) => (
                    <div key={index} className="mb-1 flex gap-2 text-[9.5px] leading-relaxed">
                      <span className="metric shrink-0" style={{ color: "var(--faint)" }}>{entry.ts.slice(11, 19)}</span>
                      <span className="shrink-0" style={{ color: "var(--accent)" }}>[{entry.stage}]</span>
                      <span style={{ color: "var(--muted)" }}>{entry.message}</span>
                    </div>
                  ))}
                  {!visibleJob.logs.length && <div className="text-[10px]" style={{ color: "var(--faint)" }}>No log entries yet.</div>}
                </div>
              </div>

              {Object.keys(visibleJob.result || {}).length > 0 && (
                <div>
                  <div className="label mb-1.5">Result</div>
                  <pre className="max-h-40 overflow-auto scroll-thin rounded-lg p-2 text-[9.5px]" style={{ background: "var(--surface-3)" }}>
                    {JSON.stringify(visibleJob.result, null, 2)}
                  </pre>
                </div>
              )}
            </div>
          )}
        </Panel>
      </div>
    </>
  );
}
