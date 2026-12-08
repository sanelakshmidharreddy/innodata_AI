import { useMemo, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clipboard,
  FileTerminal,
  FlaskConical,
  FolderSearch,
  Play,
  Search,
  ShieldCheck,
  Terminal,
} from "lucide-react";
import { useApi, fmt, copyText } from "../lib/api";
import { useJobs } from "../lib/jobs";
import type { LogContent, LogFile, TaskSummary } from "../types";
import CodeBlock from "../components/CodeBlock";
import { RewardBadge, RunBadge, StatusBadge } from "../components/StatusBadge";

const AGENTS = [
  {
    key: "lint",
    label: "Gate 0 — Static Lint",
    agent: null,
    tone: "brand" as const,
    description: "Instant pre-flight. No Docker image build required.",
    command: (task: string) => `harbor lint generated_tasks/${task}`,
    expected: "exit code 0",
  },
  {
    key: "nop",
    label: "Pass 1 — Baseline (nop)",
    agent: "nop",
    tone: "sky" as const,
    description: "Expected reward 0.0: F2P fail cleanly, zero P2P regressions.",
    command: (task: string) =>
      `harbor run -p generated_tasks/${task} -a nop -k 1 -o web/runtime/harbor/<job_id> --no-delete -y`,
    expected: "reward.txt = 0.0",
  },
  {
    key: "oracle",
    label: "Pass 2 — Oracle",
    agent: "oracle",
    tone: "emerald" as const,
    description: "Expected reward 1.0: 100% F2P + P2P under the same verifier.",
    command: (task: string) =>
      `harbor run -p generated_tasks/${task} -a oracle -k 1 -o web/runtime/harbor/<job_id> --no-delete -y`,
    expected: "reward.txt = 1.0",
  },
];

export default function HarborVerifierView({ revision }: { revision: number }) {
  const tasks = useApi<{ tasks: TaskSummary[] }>("/api/tasks", [revision]);
  const { launch, job, lines, status, busy, setDrawerOpen } = useJobs();
  const [selected, setSelected] = useState<string>("");
  const [logTask, setLogTask] = useState<string>("all");
  const [logKind, setLogKind] = useState<string>("all");
  const [logQuery, setLogQuery] = useState("");
  const [activeLog, setActiveLog] = useState<string | null>(null);
  const [copied, setCopied] = useState<string | null>(null);

  const taskList = tasks.data?.tasks ?? [];
  const taskId = selected || taskList[0]?.task_id || "";
  const current = taskList.find((task) => task.task_id === taskId);

  const logParams = new URLSearchParams();
  if (logTask !== "all") logParams.set("task_id", logTask);
  if (logKind !== "all") logParams.set("kind", logKind);
  if (logQuery.trim()) logParams.set("q", logQuery.trim());
  logParams.set("limit", "120");
  const logs = useApi<{ files: LogFile[]; count: number }>(`/api/evidence/logs?${logParams.toString()}`, [
    revision,
    logTask,
    logKind,
    logQuery,
  ]);
  const logContent = useApi<LogContent>(activeLog ? `/api/evidence/logs/${activeLog}` : null, [activeLog]);

  const canRun = (agent: string | null) => {
    if (!agent) return true;
    if (!current) return false;
    return true;
  };

  const run = async (entry: (typeof AGENTS)[number]) => {
    if (!taskId) return;
    if (!entry.agent) {
      await launch("/api/actions/harbor/lint", { task_id: taskId }, `harbor lint · ${taskId}`);
    } else {
      await launch("/api/actions/harbor/run", { task_id: taskId, agent: entry.agent }, `harbor ${entry.agent} · ${taskId}`);
    }
  };

  const runBatchLint = async () => {
    await launch(
      "/api/actions/harbor/lint-batch",
      { task_ids: taskList.map((task) => task.task_id) },
      "harbor lint · all 5 tasks",
    );
  };

  const copy = async (label: string, value: string) => {
    if (await copyText(value)) {
      setCopied(label);
      window.setTimeout(() => setCopied(null), 1400);
    }
  };

  const verdict = useMemo(() => {
    if (!job) return null;
    const summary = job.result?.summary ?? null;
    const reward = job.result?.reward ?? null;
    const expected = job.meta?.agent === "nop" ? 0 : job.meta?.agent === "oracle" ? 1 : null;
    const matched = expected !== null && reward !== null ? reward === expected : status === "succeeded";
    return { summary, reward, expected, matched };
  }, [job, status]);

  return (
    <div className="space-y-4">
      <section className="card p-3.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="flex items-center gap-2 text-[13px] font-semibold text-ink">
              <FlaskConical size={14} className="text-emerald" /> Live Harbor Verification Console
            </h2>
            <p className="mt-0.5 text-[10.5px] text-faint">
              Real `harbor` v0.25.x subprocesses. Pick a package, run a gate, and watch Docker output stream into the
              terminal drawer.
            </p>
          </div>
          <div className="flex items-center gap-1.5">
            <select className="input !w-auto" value={taskId} onChange={(event) => setSelected(event.target.value)}>
              {taskList.map((task) => (
                <option key={task.task_id} value={task.task_id}>
                  {task.task_id}
                </option>
              ))}
              <option value="__all__">All 5 tasks batch</option>
            </select>
            <button
              className="btn"
              disabled={busy}
              onClick={() => {
                if (taskId === "__all__") void runBatchLint();
              }}
            >
              <Play size={12} /> Lint all
            </button>
            <button className="btn" onClick={() => setDrawerOpen(true)}>
              <Terminal size={12} /> Terminal
            </button>
          </div>
        </div>
      </section>

      <div className="grid grid-cols-3 gap-3">
        {AGENTS.map((entry) => {
          const canonical = entry.command(taskId === "__all__" ? "<task>" : taskId || "<task>");
          return (
            <div key={entry.key} className="card flex flex-col p-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="text-[11.5px] font-semibold text-ink">{entry.label}</div>
                  <p className="mt-0.5 min-h-[28px] text-[9.5px] leading-snug text-faint">{entry.description}</p>
                </div>
                <StatusBadge tone={entry.tone} dot>
                  {entry.expected}
                </StatusBadge>
              </div>
              <div className="mt-2 flex items-center gap-1 rounded-md border border-line bg-code px-2 py-1.5">
                <code className="min-w-0 flex-1 truncate font-mono text-[9px] text-muted" title={canonical}>
                  {canonical}
                </code>
                <button className="shrink-0 text-faint hover:text-ink" onClick={() => void copy(entry.key, canonical)}>
                  {copied === entry.key ? <CheckCircle2 size={11} className="text-emerald" /> : <Clipboard size={11} />}
                </button>
              </div>
              <button
                className={`mt-2 w-full ${entry.key === "oracle" ? "btn-primary" : "btn"}`}
                disabled={busy || !canRun(entry.agent) || taskId === "__all__"}
                onClick={() => void run(entry)}
              >
                <Play size={11} /> Run {entry.key}
              </button>
              {taskId === "__all__" && entry.key !== "lint" && (
                <div className="mt-1 text-[9px] text-amber">Batch mode runs static lint only.</div>
              )}
            </div>
          );
        })}
      </div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,1fr)_330px]">
        <section className="card overflow-hidden">
          <div className="flex items-center justify-between border-b border-line px-3 py-2">
            <div className="flex items-center gap-2">
              <Terminal size={13} className="text-brand" />
              <span className="text-[12px] font-semibold text-ink">Streaming Verifier Output</span>
              {job && <RunBadge status={status} />}
            </div>
            <span className="font-mono text-[10px] text-faint tnum">
              {job?.command.slice(0, 3).join(" ")} · {lines.length} lines
            </span>
          </div>
          <div className="h-[300px] overflow-auto bg-code px-3 py-2 font-mono text-[10.5px] leading-[1.55]">
            {lines.length === 0 ? (
              <div className="py-2 text-faint">
                <div className="text-muted">$ {AGENTS[0].command(taskId || "<task>")}</div>
                <div className="opacity-70">No verifier output yet. Run a gate above.</div>
              </div>
            ) : (
              lines.slice(-400).map((line) => (
                <div key={line.seq} className="whitespace-pre-wrap break-words">
                  <span className="mr-2 text-[9px] text-faint/60 tnum">{line.seq}</span>
                  <span
                    className={
                      /error|failed|traceback|exit code [1-9]/i.test(line.text)
                        ? "text-rose"
                        : /passed|success|reward.*1\.0|exit code 0/i.test(line.text)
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

        <section className="card p-3.5">
          <h3 className="mb-2 flex items-center gap-1.5 text-[12px] font-semibold text-ink">
            <ShieldCheck size={13} className="text-emerald" /> Result Verdict
          </h3>
          {!job ? (
            <div className="rounded-lg border border-line bg-code/60 p-3 text-[10.5px] leading-relaxed text-faint">
              Run any gate to parse `reward.txt`, the grader SUMMARY, container exit code, and duration.
            </div>
          ) : (
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-[10.5px] text-faint">Job</span>
                <span className="font-mono text-[9.5px] text-muted">{job.id}</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-[10.5px] text-faint">Status</span>
                <RunBadge status={status} />
              </div>
              <div className="flex items-center justify-between">
                <span className="text-[10.5px] text-faint">Reward</span>
                {job.meta?.agent === "nop" ? (
                  <RewardBadge kind="nop" reward={verdict?.reward ?? null} />
                ) : (
                  <RewardBadge kind="oracle" reward={verdict?.reward ?? null} />
                )}
              </div>
              <div className="flex items-center justify-between">
                <span className="text-[10.5px] text-faint">Exit code</span>
                <span
                  className={`font-mono text-[11px] tnum ${
                    job.exit_code === null ? "text-faint" : job.exit_code === 0 ? "text-emerald" : "text-rose"
                  }`}
                >
                  {job.exit_code ?? "—"}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-[10.5px] text-faint">Duration</span>
                <span className="font-mono text-[11px] text-ink tnum">{fmt.seconds(job.duration_sec)}</span>
              </div>
              {verdict?.summary && (
                <div className="grid grid-cols-2 gap-1.5 pt-1">
                  {[
                    ["P2P", `${verdict.summary.p2p_passed ?? "?"}/${verdict.summary.p2p_total ?? "?"}`],
                    ["F2P", `${verdict.summary.f2p_passed ?? "?"}/${verdict.summary.f2p_total ?? "?"}`],
                    ["P2P failed", String(verdict.summary.p2p_failed ?? 0)],
                    ["verifier dir", verdict.summary ? "captured" : "n/a"],
                  ].map(([label, value]) => (
                    <div key={label} className="rounded border border-line bg-code/70 px-2 py-1">
                      <div className="text-[8.5px] uppercase tracking-wide text-faint">{label}</div>
                      <div className="font-mono text-[10px] text-ink tnum">{value}</div>
                    </div>
                  ))}
                </div>
              )}
              {job.result?.evidence_copy && (
                <div className="rounded border border-emerald/30 bg-emerald/[0.06] px-2 py-1 text-[9px] text-emerald">
                  evidence synced → {String(job.result.evidence_copy)}
                </div>
              )}
              {verdict && verdict.expected !== null && verdict.reward !== null && !verdict.matched && (
                <div className="flex items-start gap-1.5 rounded border border-amber/35 bg-amber/[0.07] px-2 py-1.5 text-[9px] text-amber">
                  <AlertTriangle size={11} className="mt-0.5 shrink-0" />
                  Reward {verdict.reward} differs from expected {verdict.expected}. Check the verifier log before
                  certifying.
                </div>
              )}
            </div>
          )}
        </section>
      </div>

      <section className="card overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-3 py-2">
          <div className="flex items-center gap-2">
            <FolderSearch size={13} className="text-cyan" />
            <span className="text-[12px] font-semibold text-ink">Historical Evidence Logs</span>
            <StatusBadge tone="muted">{logs.data?.count ?? 0} files</StatusBadge>
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            <div className="relative">
              <Search size={11} className="absolute left-2 top-1/2 -translate-y-1/2 text-faint" />
              <input
                className="input !w-44 !py-1 !pl-6"
                placeholder="Filter log paths…"
                value={logQuery}
                onChange={(event) => setLogQuery(event.target.value)}
              />
            </div>
            <select className="input !w-auto !py-1" value={logTask} onChange={(event) => setLogTask(event.target.value)}>
              <option value="all">All tasks</option>
              {taskList.map((task) => (
                <option key={task.task_id} value={task.task_id}>
                  {task.task_id}
                </option>
              ))}
            </select>
            <select className="input !w-auto !py-1" value={logKind} onChange={(event) => setLogKind(event.target.value)}>
              <option value="all">nop + oracle</option>
              <option value="nop">nop</option>
              <option value="oracle">oracle</option>
            </select>
          </div>
        </div>
        <div className="grid grid-cols-1 gap-3 p-3 lg:grid-cols-[320px_minmax(0,1fr)]">
          <div className="max-h-[280px] overflow-auto rounded-lg border border-line bg-code">
            {(logs.data?.files ?? []).map((file) => (
              <button
                key={file.path}
                onClick={() => setActiveLog(file.path)}
                className={`flex w-full items-center gap-1.5 border-b border-line/50 px-2 py-1.5 text-left last:border-0 hover:bg-elevated ${
                  activeLog === file.path ? "bg-brand/10" : ""
                }`}
              >
                <FileTerminal size={11} className="shrink-0 text-faint" />
                <span className="min-w-0 flex-1 truncate font-mono text-[9px] text-muted" title={file.path}>
                  {file.path}
                </span>
                <span className="shrink-0 font-mono text-[8.5px] text-faint tnum">{fmt.bytes(file.size)}</span>
              </button>
            ))}
            {(logs.data?.files ?? []).length === 0 && (
              <div className="px-2 py-4 text-[10px] text-faint">No logs match this filter.</div>
            )}
          </div>
          <div>
            {activeLog ? (
              <CodeBlock
                code={logContent.data?.content ?? ""}
                filename={activeLog}
                maxHeight="280px"
                emptyLabel="Binary or oversized log — open the file under evidence/logs to inspect."
              />
            ) : (
              <div className="flex h-[280px] items-center justify-center rounded-lg border border-line bg-code/50 text-[10.5px] text-faint">
                Select a historical verifier log to inspect raw Harbor output.
              </div>
            )}
          </div>
        </div>
      </section>
    </div>
  );
}
