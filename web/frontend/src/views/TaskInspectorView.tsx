import { useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Copy,
  Download,
  FileCode2,
  FileText,
  FlaskConical,
  PackageSearch,
  Search,
  ShieldCheck,
  Terminal,
} from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { API_BASE, useApi, copyText } from "../lib/api";
import { useJobs } from "../lib/jobs";
import type { TaskDetail, TaskSummary } from "../types";
import CodeBlock from "../components/CodeBlock";
import DiffViewer from "../components/DiffViewer";
import RewardSimulator from "../components/RewardSimulator";
import { LintBadge, MutationBadge, RewardBadge, StatusBadge } from "../components/StatusBadge";

type Tab = "instruction" | "solution" | "tests" | "environment";

const TABS: { key: Tab; label: string; icon: typeof FileText }[] = [
  { key: "instruction", label: "instruction.md", icon: FileText },
  { key: "solution", label: "solution/", icon: FileCode2 },
  { key: "tests", label: "tests/", icon: FlaskConical },
  { key: "environment", label: "environment/ + task.toml", icon: PackageSearch },
];

function Dot({ ok, label }: { ok: boolean; label: string }) {
  return (
    <span className="flex items-center gap-1 text-[9px] text-faint" title={`${label}: ${ok ? "pass" : "check"}`}>
      <span className={`h-1.5 w-1.5 rounded-full ${ok ? "bg-emerald" : "bg-rose"}`} />
      {label}
    </span>
  );
}

export default function TaskInspectorView({
  taskId,
  onTaskChange,
  revision,
}: {
  taskId: string | null;
  onTaskChange: (taskId: string) => void;
  revision: number;
}) {
  const list = useApi<{ tasks: TaskSummary[] }>("/api/tasks", [revision]);
  const [tab, setTab] = useState<Tab>("instruction");
  const [query, setQuery] = useState("");
  const [raw, setRaw] = useState(false);
  const [solutionTab, setSolutionTab] = useState<"diff" | "solve">("diff");
  const [testFile, setTestFile] = useState<"feature" | "test.sh" | "grade.py">("feature");
  const [testQuery, setTestQuery] = useState("");
  const { launch, busy } = useJobs();

  const tasks = list.data?.tasks ?? [];
  const selectedId = taskId ?? tasks[0]?.task_id ?? null;
  const detail = useApi<TaskDetail>(selectedId ? `/api/tasks/${selectedId}` : null, [revision, selectedId]);

  useEffect(() => {
    if (!taskId && tasks.length > 0) onTaskChange(tasks[0].task_id);
  }, [taskId, tasks, onTaskChange]);

  const filtered = useMemo(
    () =>
      tasks.filter(
        (task) =>
          !query.trim() ||
          `${task.task_id} ${task.title} ${task.subsystem ?? ""}`.toLowerCase().includes(query.toLowerCase()),
      ),
    [tasks, query],
  );

  const data = detail.data;
  const f2p = data?.f2p.tests ?? [];
  const p2p = data?.p2p.tests ?? [];
  const filteredF2p = f2p.filter((name) => name.toLowerCase().includes(testQuery.toLowerCase()));
  const filteredP2p = p2p.filter((name) => name.toLowerCase().includes(testQuery.toLowerCase()));

  const audit = data?.audit;
  const leaked = (audit?.leaked_private_symbols?.length ?? 0) + (audit?.diff_artifacts_found?.length ?? 0);

  const copySha = () => data && void copyText(data.base_commit);

  return (
    <div className="grid grid-cols-1 gap-4 xl:grid-cols-[252px_minmax(0,1fr)]">
      <aside className="card flex h-fit flex-col p-2">
        <div className="relative mb-2 px-1">
          <Search size={12} className="absolute left-3 top-1/2 -translate-y-1/2 text-faint" />
          <input
            className="input !pl-7"
            placeholder="Search 5 Harbor packages…"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
          />
        </div>
        <div className="space-y-1">
          {filtered.map((task) => {
            const active = task.task_id === selectedId;
            return (
              <button
                key={task.task_id}
                onClick={() => {
                  onTaskChange(task.task_id);
                  setTab("instruction");
                }}
                className={`w-full rounded-lg border p-2 text-left transition-colors ${
                  active ? "border-brand/60 bg-brand/[0.08]" : "border-transparent hover:border-line hover:bg-elevated"
                }`}
              >
                <div className="flex items-center justify-between gap-1">
                  <span className="truncate font-mono text-[10.5px] font-medium text-ink">{task.task_id}</span>
                  {task.certified && <CheckCircle2 size={11} className="shrink-0 text-emerald" />}
                </div>
                <div className="mt-0.5 truncate text-[9px] text-faint">{task.subsystem}</div>
                <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
                  <Dot ok={task.lint.passed} label="lint" />
                  <Dot ok={task.nop.reward === 0} label="nop" />
                  <Dot ok={task.oracle.reward === 1} label="oracle" />
                  <span
                    className={`ml-auto font-mono text-[9px] tnum ${
                      task.mutation.killed === task.mutation.total ? "text-emerald" : "text-amber"
                    }`}
                  >
                    {task.mutation.killed ?? 0}/{task.mutation.total ?? 0}
                  </span>
                </div>
              </button>
            );
          })}
          {filtered.length === 0 && <div className="px-2 py-4 text-[10.5px] text-faint">No task matches “{query}”.</div>}
        </div>
      </aside>

      <section className="min-w-0 space-y-3">
        {!data && (
          <div className="card p-6 text-xs text-faint">
            {detail.error ? `Failed to load task: ${detail.error}` : "Loading Harbor package…"}
          </div>
        )}

        {data && (
          <>
            <header className="card p-3.5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                  <div className="flex items-center gap-1.5">
                    <span className="font-mono text-[10px] text-faint">{data.name}</span>
                    <StatusBadge tone="brand">v{data.version ?? "1.0"}</StatusBadge>
                    <StatusBadge tone="muted">schema {data.schema_version ?? "1.4"}</StatusBadge>
                  </div>
                  <h2 className="mt-1 text-[16px] font-semibold tracking-tight text-ink">{data.title}</h2>
                  <div className="mt-1 flex flex-wrap items-center gap-1.5">
                    <StatusBadge tone="cyan">{data.subsystem}</StatusBadge>
                    <button
                      className="chip hover:text-ink"
                      onClick={copySha}
                      title="Copy full 40-char base commit"
                    >
                      <Copy size={9} /> {data.base_commit}
                    </button>
                    {data.canary_guid && (
                      <span className="chip !text-brand" title="Unique blind-spec canary GUID">
                        <ShieldCheck size={9} /> {data.canary_guid}
                      </span>
                    )}
                  </div>
                </div>
                <div className="flex flex-wrap items-center gap-1.5">
                  <button
                    className="btn"
                    disabled={busy}
                    onClick={() => void launch("/api/actions/harbor/lint", { task_id: data.task_id }, `lint · ${data.task_id}`)}
                  >
                    Run Lint
                  </button>
                  <button
                    className="btn"
                    disabled={busy}
                    onClick={() =>
                      void launch("/api/actions/harbor/run", { task_id: data.task_id, agent: "nop" }, `nop · ${data.task_id}`)
                    }
                  >
                    Run nop
                  </button>
                  <button
                    className="btn !border-emerald/40 !text-emerald"
                    disabled={busy}
                    onClick={() =>
                      void launch("/api/actions/harbor/run", { task_id: data.task_id, agent: "oracle" }, `oracle · ${data.task_id}`)
                    }
                  >
                    Run oracle
                  </button>
                  <a className="btn" href={`${API_BASE}/api/tasks/${data.task_id}/download`} download>
                    <Download size={12} /> Zip
                  </a>
                </div>
              </div>
              <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
                <LintBadge passed={data.lint.passed} exitCode={data.lint.exit_code} />
                <RewardBadge kind="nop" reward={data.nop.reward} />
                <RewardBadge kind="oracle" reward={data.oracle.reward} />
                <MutationBadge killed={data.mutation.killed} total={data.mutation.total} />
                <StatusBadge tone={data.certified ? "emerald" : "amber"} dot>
                  {data.certified ? "CERTIFIED" : "NEEDS REVIEW"}
                </StatusBadge>
                <span className="ml-auto font-mono text-[9.5px] text-faint tnum">
                  +{data.diff.added} / −{data.diff.removed} · {data.diff.files_changed} files · {data.file_count} package files
                </span>
              </div>
            </header>

            <div className="card overflow-hidden">
              <div className="flex flex-wrap items-center gap-1 border-b border-line px-2 py-1.5">
                {TABS.map((item) => {
                  const Icon = item.icon;
                  return (
                    <button
                      key={item.key}
                      onClick={() => setTab(item.key)}
                      className={`tab ${tab === item.key ? "tab-active" : ""}`}
                    >
                      <Icon size={12} /> {item.label}
                    </button>
                  );
                })}
              </div>

              <div className="p-3">
                {tab === "instruction" && (
                  <div className="space-y-2.5">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <StatusBadge tone="amber" dot>
                        ONLY FILE VISIBLE TO EVALUATED AGENT
                      </StatusBadge>
                      <StatusBadge tone={leaked === 0 ? "emerald" : "rose"} icon={leaked === 0}>
                        {leaked === 0 ? "Blind-spec zero leakage" : `${leaked} leaked identifiers`}
                      </StatusBadge>
                      {data.canary_guid && <span className="chip !text-cyan">{data.canary_guid}</span>}
                      <div className="ml-auto flex rounded-md border border-line p-0.5">
                        <button
                          className={`rounded px-2 py-0.5 text-[10px] ${!raw ? "bg-elevated text-ink" : "text-faint"}`}
                          onClick={() => setRaw(false)}
                        >
                          Rendered
                        </button>
                        <button
                          className={`rounded px-2 py-0.5 text-[10px] ${raw ? "bg-elevated text-ink" : "text-faint"}`}
                          onClick={() => setRaw(true)}
                        >
                          Raw
                        </button>
                      </div>
                    </div>
                    {raw ? (
                      <CodeBlock code={data.files["instruction.md"]} filename="instruction.md" maxHeight="500px" />
                    ) : (
                      <div className="max-h-[520px] overflow-auto rounded-lg border border-line bg-card p-4">
                        <div className="prose-invert-custom">
                          <ReactMarkdown remarkPlugins={[remarkGfm]}>{data.files["instruction.md"]}</ReactMarkdown>
                        </div>
                      </div>
                    )}
                  </div>
                )}

                {tab === "solution" && (
                  <div className="space-y-2.5">
                    <div className="flex items-center gap-1">
                      <button
                        className={`tab ${solutionTab === "diff" ? "tab-active" : ""}`}
                        onClick={() => setSolutionTab("diff")}
                      >
                        fix.patch
                      </button>
                      <button
                        className={`tab ${solutionTab === "solve" ? "tab-active" : ""}`}
                        onClick={() => setSolutionTab("solve")}
                      >
                        solve.sh
                      </button>
                      <span className="ml-auto flex items-center gap-1.5">
                        {[
                          ["solve.sh", data.line_endings["solution/solve.sh"]],
                          ["fix.patch", data.line_endings["solution/fix.patch"]],
                        ].map(([name, info]) => {
                          const meta = info as { lf_only?: boolean; present?: boolean };
                          return (
                            <StatusBadge key={String(name)} tone={meta?.lf_only ? "emerald" : "rose"} icon={Boolean(meta?.lf_only)}>
                              {String(name)} LF
                            </StatusBadge>
                          );
                        })}
                      </span>
                    </div>
                    {solutionTab === "diff" ? (
                      <DiffViewer rows={data.diff_lines} files={data.diff.files} maxHeight="520px" />
                    ) : (
                      <CodeBlock code={data.files["solution/solve.sh"]} filename="solution/solve.sh" maxHeight="520px" />
                    )}
                  </div>
                )}

                {tab === "tests" && (
                  <div className="space-y-3">
                    <div className="grid grid-cols-1 gap-3 lg:grid-cols-[minmax(0,1fr)_300px]">
                      <div className="space-y-2">
                        <div className="flex items-center gap-2">
                          <div className="relative flex-1">
                            <Search size={12} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-faint" />
                            <input
                              className="input !pl-7"
                              placeholder="Filter fail_to_pass / pass_to_pass tests…"
                              value={testQuery}
                              onChange={(event) => setTestQuery(event.target.value)}
                            />
                          </div>
                          <span className="chip !text-emerald">{filteredF2p.length} F2P</span>
                          <span className="chip">{filteredP2p.length} P2P</span>
                        </div>
                        <div className="grid grid-cols-1 gap-2 md:grid-cols-2">
                          <div className="rounded-lg border border-emerald/25 bg-emerald/[0.04]">
                            <div className="border-b border-emerald/20 px-2 py-1 text-[10px] font-semibold text-emerald">
                              fail_to_pass.json · {f2p.length} feature tests
                            </div>
                            <div className="max-h-[150px] overflow-auto px-2 py-1">
                              {filteredF2p.map((name) => (
                                <div key={name} className="truncate font-mono text-[9.5px] text-muted" title={name}>
                                  + {name}
                                </div>
                              ))}
                            </div>
                          </div>
                          <div className="rounded-lg border border-line bg-code/60">
                            <div className="border-b border-line px-2 py-1 text-[10px] font-semibold text-muted">
                              pass_to_pass.json · {data.p2p_total} baseline tests
                            </div>
                            <div className="max-h-[150px] overflow-auto px-2 py-1">
                              {filteredP2p.map((name) => (
                                <div key={name} className="truncate font-mono text-[9.5px] text-faint" title={name}>
                                  {name}
                                </div>
                              ))}
                            </div>
                          </div>
                        </div>
                        <div className="flex items-center gap-1">
                          {(
                            [
                              ["feature", "test_feature_*.py"],
                              ["test.sh", "test.sh"],
                              ["grade.py", "grade.py"],
                            ] as const
                          ).map(([key, label]) => (
                            <button
                              key={key}
                              className={`tab ${testFile === key ? "tab-active" : ""}`}
                              onClick={() => setTestFile(key)}
                            >
                              {label}
                            </button>
                          ))}
                        </div>
                        <CodeBlock
                          code={
                            testFile === "feature"
                              ? data.files["tests/test_feature.py"]
                              : testFile === "test.sh"
                                ? data.files["tests/test.sh"]
                                : data.files["tests/grade.py"]
                          }
                          filename={
                            testFile === "feature" ? `tests/test_feature_${data.task_id}.py` : `tests/${testFile}`
                          }
                          maxHeight="230px"
                        />
                      </div>
                      <div className="space-y-2">
                        <RewardSimulator f2pTotal={data.f2p.count} p2pTotal={data.p2p_total} />
                        <div className="rounded-lg border border-line bg-code/60 p-2.5">
                          <div className="section-title mb-1.5">Piecewise grader</div>
                          <div className="space-y-1 font-mono text-[9.5px] leading-relaxed text-muted">
                            <div>p2p_failed &gt; 0 → 0.0</div>
                            <div>all f2p + p2p pass → 1.0</div>
                            <div>else → passed_f2p / total_f2p</div>
                          </div>
                          <div className="mt-2 flex items-center gap-1.5">
                            <Check size={10} className="text-emerald" />
                            <span className="text-[9.5px] text-faint">{data.reward_rule.reference}</span>
                          </div>
                        </div>
                      </div>
                    </div>
                  </div>
                )}

                {tab === "environment" && (
                  <div className="space-y-3">
                    <div className="grid grid-cols-1 gap-3 lg:grid-cols-[minmax(0,1fr)_300px]">
                      <div className="space-y-2">
                        <div className="flex items-center gap-1.5">
                          <StatusBadge tone="brand">{data.dockerfile.base_image ?? "Dockerfile"}</StatusBadge>
                          <StatusBadge tone="emerald" icon>
                            base commit pinned
                          </StatusBadge>
                          <StatusBadge tone="emerald">pytest pinned</StatusBadge>
                        </div>
                        <CodeBlock code={data.files["environment/Dockerfile"]} filename="environment/Dockerfile" maxHeight="330px" />
                      </div>
                      <div className="space-y-1.5 rounded-lg border border-line bg-code/60 p-2.5">
                        <div className="section-title">Dockerfile callouts</div>
                        {data.dockerfile.annotations.map((annotation, index) => (
                          <div key={index} className="flex gap-1.5 text-[9.5px] leading-snug">
                            <span className="mt-0.5 shrink-0 font-mono text-faint tnum">L{annotation.line}</span>
                            <span className={annotation.severity === "ok" ? "text-emerald" : "text-muted"}>
                              <span className="font-medium text-ink">{annotation.label}:</span> {annotation.detail}
                            </span>
                          </div>
                        ))}
                      </div>
                    </div>

                    <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
                      <div>
                        <div className="mb-1.5 flex items-center gap-1.5">
                          <span className="section-title">Parsed task.toml</span>
                          <StatusBadge tone="cyan">
                            environment_mode = {String((data.toml.parsed.verifier as Record<string, unknown> | undefined)?.environment_mode ?? "shared")}
                          </StatusBadge>
                        </div>
                        <div className="max-h-[240px] overflow-auto rounded-lg border border-line bg-code">
                          <table className="w-full border-collapse">
                            <tbody>
                              {data.toml.rows.map((row) => (
                                <tr key={row.key} className="border-b border-line/50 last:border-0">
                                  <td className="w-[46%] truncate px-2 py-1 font-mono text-[9.5px] text-cyan" title={row.key}>
                                    {row.key}
                                  </td>
                                  <td className="truncate px-2 py-1 font-mono text-[9.5px] text-muted" title={row.value}>
                                    {row.value}
                                  </td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      </div>
                      <div>
                        <div className="mb-1.5 flex items-center justify-between">
                          <span className="section-title">Raw task.toml</span>
                          <StatusBadge tone="emerald">
                            lint ignore = ["shared-verifier"]
                          </StatusBadge>
                        </div>
                        <CodeBlock code={data.files["task.toml"]} filename="task.toml" maxHeight="240px" />
                      </div>
                    </div>

                    <div className="rounded-lg border border-line bg-code/60 p-2.5">
                      <div className="section-title mb-1.5">LF line-ending compliance</div>
                      <div className="flex flex-wrap gap-1.5">
                        {Object.entries(data.line_endings).map(([name, info]) => (
                          <StatusBadge key={name} tone={info.lf_only ? "emerald" : "rose"} icon={info.lf_only === true}>
                            {name}
                          </StatusBadge>
                        ))}
                      </div>
                    </div>
                  </div>
                )}
              </div>
            </div>
          </>
        )}
      </section>
    </div>
  );
}
