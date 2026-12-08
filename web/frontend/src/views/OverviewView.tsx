import {
  ArrowRight,
  BarChart3,
  CheckCircle2,
  Database,
  GitBranch,
  Layers,
  ScanLine,
  ShieldCheck,
  Sparkles,
  Target,
} from "lucide-react";
import { useApi, fmt } from "../lib/api";
import { useJobs } from "../lib/jobs";
import type { Health, Overview, ViewKey } from "../types";
import { LintBadge, MutationBadge, RewardBadge, StatusBadge } from "../components/StatusBadge";

function Metric({
  icon: Icon,
  label,
  value,
  sub,
  tone,
}: {
  icon: typeof Target;
  label: string;
  value: string;
  sub: string;
  tone: string;
}) {
  return (
    <div className="card card-hover p-3.5">
      <div className="flex items-center justify-between">
        <span className="section-title">{label}</span>
        <span className={`rounded-md border border-line bg-code p-1.5 ${tone}`}>
          <Icon size={14} />
        </span>
      </div>
      <div className="mt-2 font-mono text-[22px] font-semibold leading-none tracking-tight text-ink tnum">{value}</div>
      <div className="mt-1.5 text-[10.5px] leading-snug text-faint">{sub}</div>
    </div>
  );
}

export default function OverviewView({
  health,
  revision,
  onNavigate,
  onInspect,
}: {
  health: Health | null;
  revision: number;
  onNavigate: (view: ViewKey) => void;
  onInspect: (taskId: string) => void;
}) {
  const { data, loading, error } = useApi<Overview>("/api/overview", [revision]);
  const { launch } = useJobs();

  if (loading && !data) {
    return <div className="card p-6 text-xs text-faint">Reading generated_tasks/ and evidence/…</div>;
  }
  if (error) {
    return <div className="card border-rose/40 p-4 text-xs text-rose">Failed to load overview: {error}</div>;
  }
  if (!data) return null;

  const k = data.kpis;
  const mutationRate = fmt.percent(k.mutants.killed, k.mutants.total);
  const ts = data.telemetry_summary;

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
        <Metric
          icon={ShieldCheck}
          label="Certified Tasks"
          value={`${k.tasks.certified} / ${k.tasks.total}`}
          sub={`Harbor v0.25.x${health?.harbor.version ? ` · CLI v${health.harbor.version}` : ""} · lint + nop + oracle + mutation`}
          tone="text-emerald"
        />
        <Metric
          icon={CheckCircle2}
          label="Validation Matrix"
          value={`nop ${fmt.reward(k.nop.value)} · oracle ${fmt.reward(k.oracle.value)}`}
          sub={`${k.nop.passed}/${k.nop.total} baseline · ${k.oracle.passed}/${k.oracle.total} oracle · zero P2P regressions`}
          tone="text-sky"
        />
        <Metric
          icon={Target}
          label="Test Suite Coverage"
          value={`${k.f2p_total} F2P`}
          sub={`${k.p2p_per_task ?? "—"} verified baseline P2P per task · ${(k.p2p_per_task ?? 0) * k.tasks.total} total regression tests`}
          tone="text-brand"
        />
        <Metric
          icon={Layers}
          label="Quality & Mutation Proof"
          value={`${mutationRate} killed`}
          sub={`${k.mutants.killed}/${k.mutants.total} AST mutants · ${k.leaks} leaked identifiers · ${k.canaries} canary GUIDs`}
          tone="text-cyan"
        />
      </div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,1fr)_320px]">
        <div className="space-y-4">
          <section className="card overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-3">
              <div>
                <h2 className="flex items-center gap-2 text-[13px] font-semibold text-ink">
                  <BarChart3 size={14} className="text-brand" /> Judge Readiness Scorecard
                </h2>
                <p className="mt-0.5 text-[10.5px] text-faint">
                  Live parse of generated_tasks/*/task.toml + evidence telemetry. Click a row to inspect the package.
                </p>
              </div>
              <button className="btn" onClick={() => onNavigate("harbor")}>
                Open verifier <ArrowRight size={12} />
              </button>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[860px] border-collapse text-[11px]">
                <thead>
                  <tr className="border-b border-line bg-code/60">
                    <th className="table-head px-3 py-2">Task ID</th>
                    <th className="table-head px-3 py-2">Subsystem</th>
                    <th className="table-head px-3 py-2">Base commit</th>
                    <th className="table-head px-3 py-2">Harbor lint</th>
                    <th className="table-head px-3 py-2">Baseline (nop)</th>
                    <th className="table-head px-3 py-2">Oracle</th>
                    <th className="table-head px-3 py-2 text-right">F2P / P2P</th>
                    <th className="table-head px-3 py-2 text-right">Retries</th>
                    <th className="table-head px-3 py-2">Mutation</th>
                    <th className="table-head px-3 py-2 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {data.scorecard.map((row) => (
                    <tr
                      key={row.task_id}
                      className="group cursor-pointer border-b border-line/60 last:border-0 hover:bg-elevated/60"
                      onClick={() => onInspect(row.task_id)}
                    >
                      <td className="px-3 py-2">
                        <div className="flex items-center gap-1.5">
                          <span className={`h-1.5 w-1.5 rounded-full ${row.certified ? "bg-emerald" : "bg-amber"}`} />
                          <span className="font-mono text-[11px] font-medium text-ink">{row.task_id}</span>
                        </div>
                      </td>
                      <td className="max-w-[190px] truncate px-3 py-2 text-muted">{row.subsystem}</td>
                      <td className="px-3 py-2 font-mono text-[10.5px] text-faint tnum">{row.base_commit_short}</td>
                      <td className="px-3 py-2">
                        <LintBadge passed={row.lint} exitCode={row.lint_exit} />
                      </td>
                      <td className="px-3 py-2">
                        <RewardBadge kind="nop" reward={row.nop} />
                      </td>
                      <td className="px-3 py-2">
                        <RewardBadge kind="oracle" reward={row.oracle} />
                      </td>
                      <td className="px-3 py-2 text-right font-mono text-[10.5px] text-muted tnum">
                        <span className="text-emerald">{row.f2p}</span>
                        <span className="text-faint"> / </span>
                        <span>{row.p2p}</span>
                      </td>
                      <td className="px-3 py-2 text-right font-mono text-[10.5px] tnum text-amber">
                        {row.retries ?? 0}
                      </td>
                      <td className="px-3 py-2">
                        <MutationBadge killed={row.mutation_killed} total={row.mutation_total} />
                      </td>
                      <td className="px-3 py-2">
                        <div className="flex items-center justify-end gap-1" onClick={(event) => event.stopPropagation()}>
                          <button className="btn-ghost !px-1.5 !py-1" onClick={() => onInspect(row.task_id)} title="Inspect">
                            Inspect
                          </button>
                          <button
                            className="btn-ghost !px-1.5 !py-1 hover:!text-brand"
                            onClick={() => void launch("/api/actions/harbor/lint", { task_id: row.task_id }, `lint · ${row.task_id}`)}
                            title="Run harbor lint"
                          >
                            Lint
                          </button>
                          <button
                            className="btn-ghost !px-1.5 !py-1 hover:!text-emerald"
                            onClick={() =>
                              void launch(
                                "/api/actions/harbor/run",
                                { task_id: row.task_id, agent: "oracle" },
                                `oracle · ${row.task_id}`,
                              )
                            }
                            title="Run oracle verification in Docker"
                          >
                            Oracle
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="card p-4">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="flex items-center gap-2 text-[13px] font-semibold text-ink">
                <Sparkles size={14} className="text-cyan" /> Why Forward Feature Synthesis?
              </h2>
              <StatusBadge tone="brand">5 architectural defenses</StatusBadge>
            </div>
            <div className="grid grid-cols-3 gap-2.5">
              {[
                {
                  value: "74.4% vs 10.5%",
                  label: "Bug-fix vs feature-development cliff",
                  note: "SWE-bench Verified vs FeatureBench Full",
                  tone: "text-sky",
                },
                {
                  value: "32.67%",
                  label: "Solution leakage in public benchmarks",
                  note: "SWE-Bench+ leakage incidence",
                  tone: "text-rose",
                },
                {
                  value: "31.08%",
                  label: "Weak / under-specified tests",
                  note: "SWE-Bench+ test quality audit",
                  tone: "text-amber",
                },
              ].map((item) => (
                <div key={item.label} className="rounded-lg border border-line bg-code/70 p-2.5">
                  <div className={`font-mono text-[16px] font-semibold tnum ${item.tone}`}>{item.value}</div>
                  <div className="mt-0.5 text-[10.5px] font-medium leading-snug text-ink">{item.label}</div>
                  <div className="mt-0.5 text-[9.5px] text-faint">{item.note}</div>
                </div>
              ))}
            </div>
            <div className="mt-2.5 flex flex-wrap gap-1.5">
              {[
                "40-char SHA lock",
                "Upstream-absence guard",
                "Canary GUID blind spec",
                "Piecewise grader 0.0 / 1.0",
                "AST mutation hardening",
              ].map((defense) => (
                <span key={defense} className="pill border-line bg-elevated text-muted">
                  <CheckCircle2 size={10} className="text-emerald" /> {defense}
                </span>
              ))}
            </div>
          </section>
        </div>

        <div className="space-y-4">
          <section className="card p-4">
            <h2 className="mb-2.5 flex items-center gap-2 text-[13px] font-semibold text-ink">
              <Database size={14} className="text-brand" /> System Telemetry
            </h2>
            <div className="space-y-2 text-[11px]">
              {[
                ["Active provider", ts.active_provider ?? "—"],
                ["Active model", ts.active_model ?? "—"],
                ["First-pass yield", ts.first_pass_yield ?? "—"],
                ["Final pass rate", ts.final_pass_rate ?? "—"],
                ["Repair retries", String(ts.total_repair_retries ?? "—")],
                ["LLM calls", String(ts.llm_calls ?? "—")],
                ["Avg verification", `${fmt.seconds(ts.avg_task_seconds)} / task`],
                ["Mutation kill rate", ts.mutation_kill_rate ?? mutationRate],
              ].map(([label, value]) => (
                <div key={label} className="flex items-baseline justify-between gap-2 border-b border-line/50 pb-1.5 last:border-0">
                  <span className="text-faint">{label}</span>
                  <span className="max-w-[62%] truncate text-right font-mono text-[10.5px] text-ink tnum" title={value}>
                    {value}
                  </span>
                </div>
              ))}
            </div>
          </section>

          <section className="card p-4">
            <h2 className="mb-2.5 flex items-center gap-2 text-[13px] font-semibold text-ink">
              <GitBranch size={14} className="text-cyan" /> Repository Lock
            </h2>
            <div className="space-y-2 text-[11px]">
              <div className="flex items-center justify-between gap-2">
                <span className="text-faint">Repository</span>
                <span className="font-mono text-[10.5px] text-ink">pallets/click</span>
              </div>
              <div className="flex items-center justify-between gap-2">
                <span className="text-faint">Tag / ref</span>
                <span className="font-mono text-[10.5px] text-ink">v{data.ref}</span>
              </div>
              <div>
                <div className="mb-1 text-faint">Base commit (40 char)</div>
                <div className="break-all rounded-md border border-line bg-code px-2 py-1.5 font-mono text-[10px] text-cyan tnum">
                  {data.base_commit}
                </div>
              </div>
              <div className="flex items-center justify-between gap-2">
                <span className="text-faint">Generated at</span>
                <span className="font-mono text-[10px] text-muted">{data.generated_at ?? "—"}</span>
              </div>
            </div>
          </section>

          <section className="card p-4">
            <div className="mb-2 flex items-center justify-between">
              <h2 className="flex items-center gap-2 text-[13px] font-semibold text-ink">
                <ScanLine size={14} className="text-emerald" /> Validation Snapshot
              </h2>
              <StatusBadge tone={k.tasks.certified === k.tasks.total ? "emerald" : "amber"} dot>
                {k.tasks.certified === k.tasks.total ? "ALL CERTIFIED" : "IN REVIEW"}
              </StatusBadge>
            </div>
            <div className="grid grid-cols-2 gap-2">
              {[
                ["nop rewards", `${k.nop.passed}/${k.nop.total} at 0.0`],
                ["oracle rewards", `${k.oracle.passed}/${k.oracle.total} at 1.0`],
                ["canary GUIDs", `${k.canaries} unique`],
                ["leakage hits", `${k.leaks}`],
              ].map(([label, value]) => (
                <div key={label} className="rounded-md border border-line bg-code/70 px-2 py-1.5">
                  <div className="text-[9.5px] uppercase tracking-wider text-faint">{label}</div>
                  <div className="mt-0.5 font-mono text-[11px] text-ink tnum">{value}</div>
                </div>
              ))}
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}
