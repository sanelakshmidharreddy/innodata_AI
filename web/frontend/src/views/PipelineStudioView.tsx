import { useEffect, useMemo, useState } from "react";
import {
  ArrowRight,
  Boxes,
  Braces,
  Check,
  ChevronDown,
  ChevronRight,
  Code2,
  Cpu,
  FileCode2,
  Hammer,
  Loader2,
  Play,
  ScanSearch,
  ShieldCheck,
  Sparkles,
  Square,
  TerminalSquare,
  Workflow,
} from "lucide-react";
import { useApi } from "../lib/api";
import { useJobs } from "../lib/jobs";
import type { AdaptersResponse, Health, JobLine, TaskSummary } from "../types";
import { StatusBadge } from "../components/StatusBadge";
import CodeBlock from "../components/CodeBlock";

interface Stage {
  n: number;
  title: string;
  short: string;
  detail: string;
  icon: typeof Cpu;
  logHint: string;
}

const STAGES: Stage[] = [
  {
    n: 1,
    title: "AST Repo Analyzer",
    short: "Analyze",
    detail:
      "Git clone + 40-char SHA lock, AST module map, baseline P2P discovery, and adapter-normalized RepoIndex.",
    icon: ScanSearch,
    logHint: "Stage 1",
  },
  {
    n: 2,
    title: "Subsystem Planner + Upstream Guard",
    short: "Plan",
    detail:
      "Five disjoint subsystems with AST target-file separation and a verified-absent guard on every new public symbol.",
    icon: Boxes,
    logHint: "Stage 2",
  },
  {
    n: 3,
    title: "Decoupled Synthesizer + Blind-Spec Auditor",
    short: "Synthesize",
    detail:
      "Pass A writes spec + implementation patch in a worktree; Pass B writes blind tests. Canary GUID + zero-leakage scan.",
    icon: Sparkles,
    logHint: "Stage 3",
  },
  {
    n: 4,
    title: "Harbor Packager + Lint Gate",
    short: "Package",
    detail:
      "Emits task.toml, Dockerfile, solve.sh, grade.py, dataset.toml, then blocks on `harbor lint` exit 0.",
    icon: FileCode2,
    logHint: "Stage 4",
  },
  {
    n: 5,
    title: "Self-Healing Validator",
    short: "Validate",
    detail:
      "Docker nop must score 0.0 and oracle 1.0 with zero P2P regressions, bounded by the repair-retry cap.",
    icon: ShieldCheck,
    logHint: "Stage 5",
  },
  {
    n: 6,
    title: "Mutation Hardener",
    short: "Harden",
    detail:
      "Injects AST mutants into the implementation, verifies the feature suite kills each mutant, and synthesizes targeted tests if one survives.",
    icon: Hammer,
    logHint: "Stage 6",
  },
];

const RECENT_STAGE = /\[factory\] Stage (\d)/;

export default function PipelineStudioView({ health }: { health: Health | null }) {
  const adapters = useApi<AdaptersResponse>("/api/adapters");
  const tasks = useApi<{ tasks: TaskSummary[] }>("/api/tasks");
  const { launch, cancel, job, lines, status, busy, revision } = useJobs();

  const [repoUrl, setRepoUrl] = useState("https://github.com/pallets/click");
  const [selected, setSelected] = useState<string[]>([]);
  const [provider, setProvider] = useState("auto");
  const [includeMutation, setIncludeMutation] = useState(true);
  const [retries, setRetries] = useState(3);
  const [expanded, setExpanded] = useState<number | null>(1);
  const [showAdapter, setShowAdapter] = useState<string | null>(null);

  const taskList = tasks.data?.tasks ?? [];
  useEffect(() => {
    if (selected.length === 0 && taskList.length > 0) {
      setSelected(taskList.map((task) => task.task_id));
    }
  }, [taskList, selected.length]);

  const liveStage = useMemo(() => {
    if (job?.kind !== "factory") return 0;
    let stage = 0;
    for (const line of lines) {
      const match = line.text.match(RECENT_STAGE);
      if (match) stage = Math.max(stage, Number(match[1]));
    }
    if (status === "succeeded") return 6;
    return stage;
  }, [job?.kind, lines, status]);

  const running = job?.kind === "factory" && (status === "running" || status === "queued");
  const adapter = adapters.data?.adapters.find((entry) => repoUrl.includes(entry.repo_slug ?? "___"));
  const activeRepo = adapters.data?.repositories.find((repo) => repo.url === repoUrl);

  const toggleTask = (taskId: string) => {
    setSelected((current) =>
      current.includes(taskId) ? current.filter((item) => item !== taskId) : [...current, taskId],
    );
  };

  const launchPipeline = async () => {
    await launch(
      "/api/actions/factory/run",
      {
        tasks: selected,
        provider,
        include_mutation: includeMutation,
        max_retries: retries,
        repo: repoUrl,
      },
      "Factory pipeline run",
    );
  };

  const stageState = (n: number): "passed" | "running" | "idle" => {
    if (status === "succeeded" && job?.kind === "factory") return "passed";
    if (running) {
      if (n < liveStage) return "passed";
      if (n === liveStage) return "running";
    }
    return "idle";
  };

  const generatedFeed = (job?.result?.generated_tasks as string[] | undefined) ?? [];
  const tail = lines.slice(-140);

  return (
    <div className="space-y-4">
      <section className="card p-4">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="flex items-center gap-2 text-[13px] font-semibold text-ink">
              <Workflow size={14} className="text-brand" /> 6-Stage Orchestrator
            </h2>
            <p className="mt-0.5 text-[10.5px] text-faint">
              Click any stage to inspect its contract. The live run highlights the active stage from streamed factory output.
            </p>
          </div>
          <div className="flex items-center gap-1.5">
            <StatusBadge tone={running ? "amber" : status === "succeeded" ? "emerald" : "muted"} dot>
              {running ? `Stage ${liveStage || 1} running` : status === "succeeded" ? "Pipeline passed" : "Idle"}
            </StatusBadge>
            <StatusBadge tone="brand">factory.py</StatusBadge>
          </div>
        </div>

        <div className="grid grid-cols-6 gap-1.5">
          {STAGES.map((stage, index) => {
            const Icon = stage.icon;
            const state = stageState(stage.n);
            const isOpen = expanded === stage.n;
            return (
              <div key={stage.n} className="relative">
                {index < STAGES.length - 1 && (
                  <div
                    className={`absolute left-[calc(50%+18px)] right-[-8px] top-[17px] h-px ${
                      state === "passed" ? "bg-emerald/60" : "bg-line"
                    }`}
                  />
                )}
                <button
                  onClick={() => setExpanded(isOpen ? null : stage.n)}
                  className={`relative z-10 w-full rounded-lg border p-2 text-left transition-colors ${
                    isOpen
                      ? "border-brand/60 bg-brand/10"
                      : state === "passed"
                        ? "border-emerald/35 bg-emerald/[0.06] hover:bg-emerald/10"
                        : state === "running"
                          ? "border-amber/50 bg-amber/[0.08]"
                          : "border-line bg-code/70 hover:bg-elevated"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span
                      className={`flex h-5 w-5 items-center justify-center rounded-md font-mono text-[10px] font-semibold ${
                        state === "passed"
                          ? "bg-emerald/15 text-emerald"
                          : state === "running"
                            ? "bg-amber/15 text-amber"
                            : "bg-elevated text-faint"
                      }`}
                    >
                      {state === "passed" ? <Check size={11} /> : stage.n}
                    </span>
                    {state === "running" ? (
                      <Loader2 size={12} className="animate-spin text-amber" />
                    ) : (
                      <Icon size={12} className={state === "passed" ? "text-emerald" : "text-faint"} />
                    )}
                  </div>
                  <div className="mt-1.5 truncate text-[10.5px] font-semibold text-ink">{stage.short}</div>
                  <div className="mt-0.5 truncate text-[9px] text-faint">{stage.title}</div>
                </button>
              </div>
            );
          })}
        </div>

        {expanded !== null && (
          <div className="mt-2.5 flex items-start gap-2.5 rounded-lg border border-line bg-code/70 p-2.5">
            {(() => {
              const stage = STAGES.find((item) => item.n === expanded);
              if (!stage) return null;
              const Icon = stage.icon;
              return (
                <>
                  <span className="mt-0.5 rounded-md border border-line bg-card p-1.5 text-brand">
                    <Icon size={14} />
                  </span>
                  <div className="min-w-0">
                    <div className="text-[11.5px] font-semibold text-ink">
                      Stage {stage.n} — {stage.title}
                    </div>
                    <p className="mt-0.5 text-[10.5px] leading-relaxed text-muted">{stage.detail}</p>
                  </div>
                </>
              );
            })()}
          </div>
        )}
      </section>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[400px_minmax(0,1fr)]">
        <section className="card p-4">
          <h2 className="mb-2 text-[13px] font-semibold text-ink">Trigger Pipeline</h2>
          <div className="space-y-3">
            <div>
              <div className="section-title mb-1.5">Repository adapter</div>
              <div className="space-y-1.5">
                {(adapters.data?.repositories ?? [
                  { slug: "pallets/click", url: "https://github.com/pallets/click", language: "Python", runner: "pytest", ref: "8.5.1", live: true },
                ]).map((repo) => {
                  const isActive = repo.url === repoUrl;
                  return (
                    <div
                      key={repo.slug}
                      className={`rounded-lg border p-2 transition-colors ${
                        isActive ? "border-brand/60 bg-brand/[0.07]" : "border-line bg-code/60"
                      }`}
                    >
                      <button
                        className="flex w-full items-center justify-between gap-2 text-left"
                        onClick={() => {
                          setRepoUrl(repo.url);
                          setShowAdapter(null);
                        }}
                      >
                        <div className="min-w-0">
                          <div className="flex items-center gap-1.5">
                            <span className={`h-1.5 w-1.5 rounded-full ${repo.live ? "bg-emerald" : "bg-faint"}`} />
                            <span className="font-mono text-[11px] font-medium text-ink">{repo.slug}</span>
                          </div>
                          <div className="mt-0.5 text-[9.5px] text-faint">
                            {repo.language} / {repo.runner}
                            {repo.ref ? ` · ref ${repo.ref}` : ""}
                          </div>
                        </div>
                        <StatusBadge tone={repo.live ? "emerald" : "muted"}>
                          {repo.live ? "LIVE" : "SCAFFOLD"}
                        </StatusBadge>
                      </button>
                      {!repo.live && (
                        <button
                          className="mt-1 inline-flex items-center gap-1 text-[9.5px] text-brand hover:underline"
                          onClick={() =>
                            setShowAdapter(
                              showAdapter === repo.slug ? null : adapters.data?.adapters.find((item) => repo.url.includes(item.repo_slug ?? ""))?.filename ?? null,
                            )
                          }
                        >
                          <Code2 size={10} /> Inspect adapter source
                        </button>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>

            <div>
              <div className="mb-1 flex items-center justify-between">
                <span className="section-title">Task selection</span>
                <button
                  className="text-[9.5px] text-brand hover:underline"
                  onClick={() =>
                    setSelected(
                      selected.length === taskList.length ? [] : taskList.map((task) => task.task_id),
                    )
                  }
                >
                  {selected.length === taskList.length ? "Clear all" : "Select all 5"}
                </button>
              </div>
              <div className="grid grid-cols-1 gap-1">
                {taskList.map((task) => {
                  const checked = selected.includes(task.task_id);
                  return (
                    <button
                      key={task.task_id}
                      onClick={() => toggleTask(task.task_id)}
                      className={`flex items-center gap-2 rounded-md border px-2 py-1.5 text-left text-[10.5px] transition-colors ${
                        checked ? "border-brand/50 bg-brand/[0.07] text-ink" : "border-line bg-code/50 text-muted hover:bg-elevated"
                      }`}
                    >
                      <span
                        className={`flex h-3.5 w-3.5 items-center justify-center rounded border ${
                          checked ? "border-brand bg-brand text-white" : "border-line"
                        }`}
                      >
                        {checked && <Check size={9} />}
                      </span>
                      <span className="min-w-0 flex-1 truncate font-mono text-[10px]">{task.task_id}</span>
                      <span className="truncate text-[9px] text-faint">{task.subsystem}</span>
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="grid grid-cols-2 gap-2">
              <label>
                <span className="section-title mb-1 block">Provider</span>
                <select className="input" value={provider} onChange={(event) => setProvider(event.target.value)}>
                  {["auto", "gemini", "openai", "anthropic", "gemini-cli", "claude-cli", "codex-cli"].map((item) => (
                    <option key={item} value={item}>
                      {item}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                <span className="section-title mb-1 block">Repair retries</span>
                <div className="flex items-center gap-2">
                  <input
                    type="range"
                    min={1}
                    max={3}
                    value={retries}
                    onChange={(event) => setRetries(Number(event.target.value))}
                    className="h-1.5 w-full cursor-pointer appearance-none rounded-full bg-line accent-brand"
                  />
                  <span className="font-mono text-[11px] text-ink tnum">{retries}</span>
                </div>
              </label>
            </div>

            <label className="flex items-center justify-between rounded-lg border border-line bg-code/60 px-2.5 py-2">
              <span className="text-[10.5px] text-muted">Include mutation hardening (Stage 6)</span>
              <button
                onClick={() => setIncludeMutation((value) => !value)}
                className={`relative h-4 w-7 rounded-full transition-colors ${includeMutation ? "bg-brand" : "bg-line"}`}
                aria-label="Toggle mutation hardening"
              >
                <span
                  className={`absolute top-0.5 h-3 w-3 rounded-full bg-white transition-transform ${
                    includeMutation ? "translate-x-3.5" : "translate-x-0.5"
                  }`}
                />
              </button>
            </label>

            {!activeRepo?.live && (
              <div className="rounded-md border border-amber/35 bg-amber/[0.07] px-2.5 py-1.5 text-[9.5px] leading-snug text-amber">
                This adapter is a documented scaffold. Live synthesis is implemented for pallets/click — use the
                preview to inspect the pluggable contract.
              </div>
            )}

            <div className="flex items-center gap-2">
              <button className="btn-primary flex-1" onClick={launchPipeline} disabled={busy || selected.length === 0}>
                <Play size={12} /> Launch Factory Pipeline
              </button>
              {running && (
                <button className="btn !border-rose/40 !text-rose" onClick={cancel}>
                  <Square size={11} /> Stop
                </button>
              )}
            </div>
            <p className="text-[9px] leading-snug text-faint">
              Scratch output only: live runs write to web/runtime/factory/&lt;job_id&gt;. Certified packages in
              generated_tasks/ are never overwritten.
            </p>
          </div>
        </section>

        <div className="space-y-4">
          <section className="card overflow-hidden">
            <div className="flex items-center justify-between border-b border-line px-3 py-2">
              <div className="flex items-center gap-2">
                <TerminalSquare size={13} className="text-brand" />
                <span className="text-[12px] font-semibold text-ink">Pipeline Run Console</span>
                <StatusBadge tone="muted">{job?.id ?? "no job"}</StatusBadge>
              </div>
              <span className="font-mono text-[10px] text-faint tnum">{lines.length} lines</span>
            </div>
            <div className="h-[300px] overflow-auto bg-code px-3 py-2 font-mono text-[10.5px] leading-[1.55]">
              {tail.length === 0 ? (
                <div className="py-3 text-faint">
                  <div className="text-muted">$ python factory.py --repo {repoUrl} --ref {activeRepo?.ref ?? "8.5.1"}</div>
                  <div className="text-faint/70">Provider {provider} · mutation {includeMutation ? "on" : "off"} · retries {retries}</div>
                  <div className="mt-1 opacity-70">Launch the pipeline to stream real stage-by-stage output here.</div>
                </div>
              ) : (
                tail.map((line: JobLine) => (
                  <div key={line.seq} className="whitespace-pre-wrap break-words">
                    <span className="mr-2 text-[9px] text-faint/60 tnum">{line.seq}</span>
                    <span
                      className={
                        /error|failed|traceback/i.test(line.text)
                          ? "text-rose"
                          : /stage|passed|success/i.test(line.text)
                            ? "text-emerald"
                            : /warn|retry/i.test(line.text)
                              ? "text-amber"
                              : "text-slate-300"
                      }
                    >
                      {line.text}
                    </span>
                  </div>
                ))
              )}
            </div>
          </section>

          <div className="grid grid-cols-2 gap-4">
            <section className="card p-3.5">
              <h3 className="mb-2 flex items-center gap-1.5 text-[11.5px] font-semibold text-ink">
                <Cpu size={12} className="text-cyan" /> Environment
              </h3>
              <div className="space-y-1.5 text-[10px]">
                <div className="flex justify-between gap-2">
                  <span className="text-faint">LLM</span>
                  <span className="truncate font-mono text-[10px] text-ink">
                    {health?.llm.active_provider ?? "—"} / {health?.llm.active_model ?? "—"}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-faint">Docker</span>
                  <StatusBadge tone={health?.docker.status === "ok" ? "emerald" : "rose"} dot>
                    {health?.docker.status === "ok" ? `v${health.docker.version}` : "offline"}
                  </StatusBadge>
                </div>
                <div className="flex justify-between">
                  <span className="text-faint">Harbor CLI</span>
                  <StatusBadge tone={health?.harbor.compatible ? "emerald" : "amber"} dot>
                    {health?.harbor.version ? `v${health.harbor.version}` : "not found"}
                  </StatusBadge>
                </div>
              </div>
            </section>
            <section className="card p-3.5">
              <h3 className="mb-2 flex items-center gap-1.5 text-[11.5px] font-semibold text-ink">
                <Braces size={12} className="text-brand" /> Generated packages
              </h3>
              {generatedFeed.length === 0 ? (
                <div className="text-[10px] text-faint">
                  {job?.kind === "factory"
                    ? job.result?.note ?? "Awaiting first completed run…"
                    : "Run the pipeline to populate the scratch output feed."}
                </div>
              ) : (
                <div className="space-y-1">
                  {generatedFeed.map((name) => (
                    <div key={name} className="flex items-center gap-1.5 font-mono text-[10px] text-emerald">
                      <Check size={10} /> {name}
                    </div>
                  ))}
                </div>
              )}
            </section>
          </div>
        </div>
      </div>

      {showAdapter && (
        <section className="card overflow-hidden">
          <div className="flex items-center justify-between border-b border-line px-3 py-2">
            <span className="font-mono text-[11px] text-ink">{showAdapter}</span>
            <button className="btn-ghost !px-1.5 !py-1" onClick={() => setShowAdapter(null)}>
              close
            </button>
          </div>
          <div className="p-3">
            <CodeBlock
              code={adapters.data?.adapters.find((item) => item.filename === showAdapter)?.source ?? ""}
              filename={showAdapter}
              maxHeight="360px"
            />
          </div>
        </section>
      )}

      {adapter && (
        <div className="flex items-center gap-1.5 px-1 text-[9.5px] text-faint">
          <ArrowRight size={10} /> adapter contract: {adapter.class_name} · {adapter.language} · {adapter.test_runner} ·{" "}
          {adapter.license_id}
          <ChevronRight size={10} /> dataset digest generated after certification
          <ChevronDown size={10} />
        </div>
      )}
    </div>
  );
}
