import { useEffect, useMemo, useState } from "react";
import {
  Bug,
  CheckCircle2,
  Dna,
  FileWarning,
  Fingerprint,
  Hammer,
  Play,
  ScanSearch,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  XCircle,
} from "lucide-react";
import { useApi, post, fmt } from "../lib/api";
import { useJobs } from "../lib/jobs";
import type { Mutant, MutationReport, SpecAudit, TaskSummary } from "../types";
import CodeBlock from "../components/CodeBlock";
import DiffViewer, { parsePatch } from "../components/DiffViewer";
import { StatusBadge } from "../components/StatusBadge";

function KillGauge({ killed, total }: { killed: number; total: number }) {
  const pct = total ? killed / total : 0;
  const radius = 34;
  const circumference = 2 * Math.PI * radius;
  return (
    <div className="relative flex h-[92px] w-[92px] shrink-0 items-center justify-center">
      <svg viewBox="0 0 84 84" className="h-full w-full -rotate-90">
        <circle cx="42" cy="42" r={radius} fill="none" stroke="var(--line)" strokeWidth="7" />
        <circle
          cx="42"
          cy="42"
          r={radius}
          fill="none"
          stroke="#10B981"
          strokeWidth="7"
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={circumference * (1 - pct)}
        />
      </svg>
      <div className="absolute text-center">
        <div className="font-mono text-[19px] font-semibold leading-none text-emerald tnum">{Math.round(pct * 100)}%</div>
        <div className="mt-0.5 text-[8.5px] uppercase tracking-wider text-faint">killed</div>
      </div>
    </div>
  );
}

function failingTests(excerpt: string | undefined): string[] {
  if (!excerpt) return [];
  const names = new Set<string>();
  for (const match of excerpt.matchAll(/(?:FAILED|ERROR)\s+([^\s:]+(?:::[^\s]+)?)/g)) {
    names.add(match[1]);
  }
  return [...names].slice(0, 6);
}

export default function MutationLabView({ revision }: { revision: number }) {
  const report = useApi<MutationReport>("/api/evidence/mutations", [revision]);
  const tasks = useApi<{ tasks: TaskSummary[] }>("/api/tasks", [revision]);
  const { launch, busy, job, status } = useJobs();

  const [taskId, setTaskId] = useState<string>("");
  const [mutantId, setMutantId] = useState<string>("");
  const [audit, setAudit] = useState<SpecAudit | null>(null);
  const [auditError, setAuditError] = useState<string | null>(null);
  const [auditing, setAuditing] = useState(false);

  const entries = report.data?.tasks ?? [];
  const activeTask = entries.find((entry) => entry.task_id === taskId) ?? entries[0];
  const mutants = activeTask?.mutants ?? [];
  const activeMutant = mutants.find((mutant) => mutant.mutant_id === mutantId) ?? mutants[0];

  useEffect(() => {
    if (!taskId && entries.length > 0) setTaskId(entries[0].task_id);
  }, [entries, taskId]);

  useEffect(() => {
    if (mutants.length > 0) setMutantId(mutants[0].mutant_id);
  }, [activeTask?.task_id, mutants]);

  const totals = useMemo(() => {
    const killed = entries.reduce((sum, entry) => sum + (entry.killed_mutants ?? 0), 0);
    const total = entries.reduce((sum, entry) => sum + (entry.total_mutants ?? 0), 0);
    return { killed, total };
  }, [entries]);

  const runAudit = async () => {
    setAuditing(true);
    setAuditError(null);
    try {
      const payload = await post<SpecAudit>("/api/actions/spec-audit", {});
      setAudit(payload);
    } catch (error) {
      setAuditError(error instanceof Error ? error.message : String(error));
    } finally {
      setAuditing(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,1fr)_340px]">
        <section className="card overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-3">
            <div>
              <h2 className="flex items-center gap-2 text-[13px] font-semibold text-ink">
                <Dna size={14} className="text-cyan" /> AST Mutation Testing Proof
              </h2>
              <p className="mt-0.5 text-[10.5px] text-faint">
                Reads evidence/mutation_report.json — every injected defect must be killed by the feature suite.
              </p>
            </div>
            <div className="flex items-center gap-2">
              <StatusBadge tone={totals.killed === totals.total ? "emerald" : "amber"} icon>
                {totals.killed}/{totals.total} killed
              </StatusBadge>
              <button
                className="btn"
                disabled={busy}
                onClick={() =>
                  activeTask && void launch("/api/actions/mutation/run", { task_id: activeTask.task_id }, `mutation · ${activeTask.task_id}`)
                }
              >
                <Play size={11} /> Live mutation audit
              </button>
            </div>
          </div>
          <div className="flex items-center gap-4 p-4">
            <KillGauge killed={totals.killed} total={totals.total} />
            <div className="min-w-0 flex-1 space-y-1.5">
              {entries.map((entry) => {
                const pct = entry.total_mutants ? (entry.killed_mutants / entry.total_mutants) * 100 : 0;
                const active = entry.task_id === activeTask?.task_id;
                return (
                  <button
                    key={entry.task_id}
                    onClick={() => setTaskId(entry.task_id)}
                    className={`w-full rounded-md border px-2 py-1 text-left transition-colors ${
                      active ? "border-cyan/50 bg-cyan/[0.06]" : "border-transparent hover:border-line hover:bg-elevated"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="truncate font-mono text-[10px] text-ink">{entry.task_id}</span>
                      <span className="shrink-0 font-mono text-[9.5px] text-faint tnum">
                        {entry.killed_mutants}/{entry.total_mutants} · {entry.final_kill_rate ?? `${Math.round(pct)}%`}
                      </span>
                    </div>
                    <div className="mt-1 h-1 overflow-hidden rounded-full bg-line">
                      <div
                        className={`h-full rounded-full ${pct === 100 ? "bg-emerald" : "bg-amber"}`}
                        style={{ width: `${Math.min(100, pct)}%` }}
                      />
                    </div>
                  </button>
                );
              })}
            </div>
          </div>
          {job?.kind === "mutation" && (
            <div className="flex flex-wrap items-center gap-2 border-t border-line bg-code/60 px-4 py-2 text-[10px]">
              <Bug size={12} className="text-amber" />
              <span className="text-muted">{job.title}</span>
              <span className="font-mono text-[9px] text-faint">{status}</span>
              {(job.result?.summary as { killed?: number; total?: number } | undefined)?.total !== undefined && (
                <span className="ml-auto font-mono text-[9.5px] text-emerald">
                  live: {(job.result?.summary as { killed?: number }).killed}/
                  {(job.result?.summary as { total?: number }).total} killed
                </span>
              )}
            </div>
          )}
        </section>

        <section className="card p-4">
          <h2 className="mb-2 flex items-center gap-2 text-[13px] font-semibold text-ink">
            <Fingerprint size={14} className="text-brand" /> Mutant Explorer
          </h2>
          {!activeTask ? (
            <div className="text-[10.5px] text-faint">No mutation evidence found.</div>
          ) : (
            <>
              <div className="mb-2 grid grid-cols-2 gap-1.5">
                {[
                  ["Initial kill rate", activeTask.initial_kill_rate ?? "—"],
                  ["Final kill rate", activeTask.final_kill_rate ?? "—"],
                  ["Hardening rounds", String(activeTask.hardening_rounds ?? 0)],
                  ["Added tests", String(activeTask.added_killing_tests?.length ?? 0)],
                ].map(([label, value]) => (
                  <div key={label} className="rounded-md border border-line bg-code/70 px-2 py-1">
                    <div className="text-[8.5px] uppercase tracking-wide text-faint">{label}</div>
                    <div className="font-mono text-[10.5px] text-ink tnum">{value}</div>
                  </div>
                ))}
              </div>
              <div className="max-h-[244px] space-y-1 overflow-auto">
                {mutants.map((mutant: Mutant) => (
                  <button
                    key={mutant.mutant_id}
                    onClick={() => setMutantId(mutant.mutant_id)}
                    className={`w-full rounded-md border px-2 py-1.5 text-left transition-colors ${
                      mutant.mutant_id === activeMutant?.mutant_id
                        ? "border-brand/50 bg-brand/[0.07]"
                        : "border-line bg-code/50 hover:bg-elevated"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-1">
                      <span className="truncate font-mono text-[9.5px] text-ink">{mutant.mutant_id}</span>
                      <StatusBadge tone={mutant.killed ? "emerald" : "rose"} dot>
                        {mutant.killed ? "KILLED" : "SURVIVED"}
                      </StatusBadge>
                    </div>
                    <div className="mt-0.5 truncate text-[8.5px] text-faint">
                      {mutant.operator} · {mutant.file_path}
                    </div>
                  </button>
                ))}
              </div>
              {activeTask.added_killing_tests?.length > 0 && (
                <div className="mt-2 rounded-md border border-emerald/25 bg-emerald/[0.05] p-2">
                  <div className="mb-1 flex items-center gap-1 text-[9px] font-semibold text-emerald">
                    <Hammer size={10} /> Closed-loop hardening added
                  </div>
                  {activeTask.added_killing_tests.map((name) => (
                    <div key={name} className="truncate font-mono text-[8.5px] text-muted">
                      + {name}
                    </div>
                  ))}
                </div>
              )}
            </>
          )}
        </section>
      </div>

      {activeMutant && (
        <div className="grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,1fr)_340px]">
          <section className="card overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-3 py-2">
              <div className="flex items-center gap-2">
                <Bug size={13} className="text-rose" />
                <span className="font-mono text-[11px] text-ink">{activeMutant.mutant_id}</span>
                <span className="chip">{activeMutant.operator}</span>
                <span className="chip !text-cyan">{activeMutant.file_path}</span>
              </div>
              <StatusBadge tone={activeMutant.killed ? "emerald" : "rose"} dot>
                {activeMutant.killed ? "KILLED" : "SURVIVED"}
              </StatusBadge>
            </div>
            <p className="px-3 pt-2 text-[10.5px] text-muted">{activeMutant.description}</p>
            <div className="p-3">
              <DiffViewer rows={parsePatch(activeMutant.diff_text ?? "")} maxHeight="250px" />
            </div>
          </section>

          <section className="card p-3.5">
            <h3 className="mb-1.5 flex items-center gap-1.5 text-[11.5px] font-semibold text-ink">
              <FileWarning size={12} className="text-amber" /> Killing Test Evidence
            </h3>
            {activeMutant.killed ? (
              <>
                <div className="mb-2 flex flex-wrap gap-1">
                  {failingTests(activeMutant.log_excerpt).map((name) => (
                    <span key={name} className="chip !text-emerald">
                      <CheckCircle2 size={9} /> {name}
                    </span>
                  ))}
                  {failingTests(activeMutant.log_excerpt).length === 0 && (
                    <StatusBadge tone="emerald" icon>
                      feature suite failed as expected
                    </StatusBadge>
                  )}
                </div>
                <CodeBlock code={activeMutant.log_excerpt ?? ""} filename="mutant test output" maxHeight="200px" />
              </>
            ) : (
              <div className="rounded-md border border-rose/35 bg-rose/[0.06] p-3 text-[10.5px] leading-relaxed text-rose">
                <XCircle size={13} className="mb-1" />
                Mutant survived — the feature suite did not detect this defect. Closed-loop hardening triggers targeted
                test synthesis.
              </div>
            )}
          </section>
        </div>
      )}

      <section className="card overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-3">
          <div>
            <h2 className="flex items-center gap-2 text-[13px] font-semibold text-ink">
              <ShieldAlert size={14} className="text-emerald" /> Blind-Spec Anti-Leakage & Traceability Audit
            </h2>
            <p className="mt-0.5 text-[10.5px] text-faint">
              Re-runs factory.spec_auditor against every package: leaked identifiers, canary GUIDs, LF compliance, and
              Click's filterwarnings=error gate.
            </p>
          </div>
          <button className="btn" onClick={runAudit} disabled={auditing}>
            {auditing ? <ScanSearch size={12} className="animate-pulse" /> : <Sparkles size={12} />} Run spec audit
          </button>
        </div>
        {auditError && <div className="border-b border-rose/30 bg-rose/[0.06] px-4 py-2 text-[10.5px] text-rose">{auditError}</div>}
        {!audit && !auditing && (
          <div className="px-4 py-5 text-[10.5px] text-faint">
            Run the audit to execute the real zero-leakage scanner. Recorded evidence already shows 0 leaked symbols
            across all 5 tasks.
          </div>
        )}
        {auditing && <div className="px-4 py-5 text-[10.5px] text-amber">Scanning 5 packages with spec_auditor…</div>}
        {audit && (
          <div className="space-y-3 p-3">
            <div className="grid grid-cols-2 gap-2 md:grid-cols-4 xl:grid-cols-7">
              {[
                ["Tasks", `${audit.summary.tasks_checked}`],
                ["Passed", `${audit.summary.passed}`],
                ["Leaked ids", `${audit.summary.leaked_identifiers}`],
                ["Diff artifacts", `${audit.summary.diff_artifacts}`],
                ["Security flags", `${audit.summary.security_flags}`],
                ["LF compliant", `${audit.summary.lf_compliant}/${audit.summary.tasks_checked}`],
                ["Warning lines", `${audit.summary.oracle_warning_lines}`],
              ].map(([label, value]) => (
                <div key={label} className="rounded-md border border-line bg-code/70 px-2 py-1.5">
                  <div className="text-[8.5px] uppercase tracking-wide text-faint">{label}</div>
                  <div
                    className={`font-mono text-[12px] tnum ${
                      ["Leaked ids", "Diff artifacts", "Security flags", "Warning lines"].includes(label)
                        ? value === "0"
                          ? "text-emerald"
                          : "text-rose"
                        : "text-ink"
                    }`}
                  >
                    {value}
                  </div>
                </div>
              ))}
            </div>
            <div className="overflow-x-auto rounded-lg border border-line">
              <table className="w-full min-w-[720px] border-collapse text-[10px]">
                <thead>
                  <tr className="border-b border-line bg-code/60">
                    {["Task", "Audit", "Canary GUID", "Leaks", "LF", "Unmapped tests", "Warnings"].map((head) => (
                      <th key={head} className="table-head px-2 py-1.5">
                        {head}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {audit.tasks.map((finding) => (
                    <tr key={finding.task_id} className="border-b border-line/50 last:border-0">
                      <td className="px-2 py-1.5 font-mono text-[9.5px] text-ink">{finding.task_id}</td>
                      <td className="px-2 py-1.5">
                        <StatusBadge tone={finding.passed ? "emerald" : "rose"} icon={finding.passed}>
                          {finding.passed ? "PASS" : "FAIL"}
                        </StatusBadge>
                      </td>
                      <td className="max-w-[190px] truncate px-2 py-1.5 font-mono text-[9px] text-cyan" title={finding.canary_guid ?? ""}>
                        {finding.canary_guid ?? "—"}
                      </td>
                      <td className={`px-2 py-1.5 font-mono tnum ${finding.leaked_private_symbols.length ? "text-rose" : "text-emerald"}`}>
                        {finding.leaked_private_symbols.length}
                      </td>
                      <td className="px-2 py-1.5">
                        <StatusBadge tone={finding.lf_compliant ? "emerald" : "rose"} dot>
                          {finding.lf_compliant ? "LF" : "CRLF"}
                        </StatusBadge>
                      </td>
                      <td className="px-2 py-1.5 font-mono text-[9.5px] text-muted tnum">{finding.unmapped_tests.length}</td>
                      <td className="px-2 py-1.5 font-mono text-[9.5px] text-muted tnum">{finding.oracle_warning_lines}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="flex flex-wrap items-center gap-2 rounded-md border border-emerald/25 bg-emerald/[0.05] px-2.5 py-1.5 text-[9.5px] text-emerald">
              <ShieldCheck size={11} />
              {audit.upstream.pyproject_filterwarnings
                ? `Click enforces ${audit.upstream.pyproject_filterwarnings}`
                : audit.upstream.note}
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
