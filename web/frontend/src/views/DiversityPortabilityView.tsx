import { useMemo, useState } from "react";
import {
  Boxes,
  Check,
  Clipboard,
  Cloud,
  Code2,
  Copy,
  Database,
  GitBranch,
  Globe2,
  Network,
  PackageCheck,
  Rocket,
  ShieldCheck,
} from "lucide-react";
import { useApi, copyText, fmt } from "../lib/api";
import type { AdaptersResponse, DiversityResponse } from "../types";
import CodeBlock from "../components/CodeBlock";
import { StatusBadge } from "../components/StatusBadge";

const COMMANDS = [
  {
    title: "Local Harbor Run",
    icon: Rocket,
    description: "Run any certified package with the reference oracle agent.",
    command: "harbor run -p ./generated_tasks -a oracle",
  },
  {
    title: "Zero-Clone Remote GitHub Run",
    icon: GitBranch,
    description: "Consume the public dataset manifest directly from the repository.",
    command:
      "harbor run --repo sanelakshmidharreddy/innodata_AI -p ./generated_tasks -a oracle",
  },
  {
    title: "Harbor Hub Publish",
    icon: Globe2,
    description: "Publish the five-package dataset to the shared Harbor Hub.",
    command: "harbor publish ./generated_tasks --public",
  },
  {
    title: "Cloud Sandbox Scale-Out",
    icon: Cloud,
    description: "Fan out trials to Daytona / Modal / E2B through Harbor's environment flag.",
    command: "harbor run -p ./generated_tasks -a oracle -e daytona -k 5",
  },
];

export default function DiversityPortabilityView({ revision }: { revision: number }) {
  const diversity = useApi<DiversityResponse>("/api/evidence/diversity", [revision]);
  const adapters = useApi<AdaptersResponse>("/api/adapters", [revision]);
  const [copied, setCopied] = useState<string | null>(null);
  const [adapterTab, setAdapterTab] = useState<string>("python_click.py");
  const [hoveredTask, setHoveredTask] = useState<string | null>(null);

  const data = diversity.data;
  const adapterList = adapters.data?.adapters ?? [];
  const activeAdapter = adapterList.find((item) => item.filename === adapterTab) ?? adapterList[0];

  const guardRows = useMemo(() => {
    const rows: { name: string; kind: string; target: string; task: string; absent: boolean }[] = [];
    for (const task of data?.tasks ?? []) {
      for (const check of task.upstream_guard?.checks ?? []) {
        rows.push({
          name: check.name,
          kind: check.kind,
          target: check.target,
          task: task.task_id,
          absent: !check.exists_upstream,
        });
      }
    }
    return rows;
  }, [data]);

  const copy = async (label: string, value: string) => {
    if (await copyText(value)) {
      setCopied(label);
      window.setTimeout(() => setCopied(null), 1400);
    }
  };

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-4 gap-3">
        {[
          { label: "Disjoint subsystems", value: `${data?.unique_subsystems ?? "—"} / ${data?.total_tasks ?? "—"}`, icon: Boxes },
          { label: "Upstream guard", value: data?.all_upstream_absent ? "ALL ABSENT" : "CHECK", icon: ShieldCheck },
          { label: "AST modules mapped", value: `${data?.module_count ?? "—"}`, icon: Network },
          { label: "Pairwise overlap", value: `${data?.pairwise_diversity?.length ?? 0} pairs`, icon: PackageCheck },
        ].map((item) => {
          const Icon = item.icon;
          return (
            <div key={item.label} className="card flex items-center gap-2.5 p-3">
              <span className="rounded-md border border-line bg-code p-1.5 text-cyan">
                <Icon size={14} />
              </span>
              <div className="min-w-0">
                <div className="section-title truncate">{item.label}</div>
                <div className="mt-0.5 font-mono text-[13px] font-semibold text-ink tnum">{item.value}</div>
              </div>
            </div>
          );
        })}
      </div>

      <section className="card overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-3">
          <div>
            <h2 className="flex items-center gap-2 text-[13px] font-semibold text-ink">
              <Network size={14} className="text-cyan" /> AST Subsystem Coverage Map
            </h2>
            <p className="mt-0.5 text-[10.5px] text-faint">
              Every task targets a disjoint set of source modules — substantive behavioral variation, not renaming.
            </p>
          </div>
          <StatusBadge tone={data?.all_upstream_absent ? "emerald" : "amber"} icon={data?.all_upstream_absent}>
            zero subsystem overlap
          </StatusBadge>
        </div>
        <div className="grid grid-cols-1 gap-3 p-3 lg:grid-cols-[minmax(0,1fr)_360px]">
          <div>
            <div className="mb-1.5 flex items-center justify-between">
              <span className="section-title">src/click/ module ownership</span>
              <span className="font-mono text-[9px] text-faint">
                {data?.ast_available ? `${data.module_count} source files` : "checkout unavailable"}
              </span>
            </div>
            <div className="grid grid-cols-3 gap-1 sm:grid-cols-4 lg:grid-cols-3 xl:grid-cols-4">
              {(data?.ast_modules ?? []).map((module) => {
                const owned = module.tasks.length > 0;
                const highlighted = hoveredTask ? module.tasks.includes(hoveredTask) : owned;
                return (
                  <div
                    key={module.module}
                    title={`${module.module} · ${module.lines} lines ${module.tasks.length ? `· ${module.tasks.join(", ")}` : "· unattributed"}`}
                    className={`rounded-md border px-1.5 py-1 transition-colors ${
                      highlighted
                        ? "border-cyan/50 bg-cyan/[0.08]"
                        : owned
                          ? "border-brand/30 bg-brand/[0.04]"
                          : "border-line bg-code/50"
                    }`}
                  >
                    <div className={`truncate font-mono text-[9px] ${highlighted ? "text-cyan" : owned ? "text-ink" : "text-faint"}`}>
                      {module.name}.py
                    </div>
                    <div className="mt-0.5 truncate font-mono text-[8px] text-faint tnum">
                      {module.lines} loc {module.tasks.length > 0 ? `· ${module.tasks.length} task${module.tasks.length > 1 ? "s" : ""}` : ""}
                    </div>
                  </div>
                );
              })}
              {!data?.ast_available && (
                <div className="col-span-full rounded-md border border-line bg-code/50 p-2 text-[9.5px] text-faint">
                  .workspace/click checkout not present — run the factory once to materialize the AST map. Task-level
                  target files remain fully available below.
                </div>
              )}
            </div>
          </div>

          <div className="space-y-1.5">
            <div className="section-title">Task → target files</div>
            {(data?.tasks ?? []).map((task) => (
              <button
                key={task.task_id}
                onMouseEnter={() => setHoveredTask(task.task_id)}
                onMouseLeave={() => setHoveredTask(null)}
                className="w-full rounded-md border border-line bg-code/60 px-2 py-1.5 text-left transition-colors hover:border-cyan/40"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate font-mono text-[9.5px] text-ink">{task.task_id}</span>
                  <StatusBadge tone="muted">{task.target_files.length} files</StatusBadge>
                </div>
                <div className="mt-1 flex flex-wrap gap-1">
                  {task.target_files.map((file) => (
                    <span key={file} className="chip !text-[8.5px]">
                      {file.replace("src/click/", "")}
                    </span>
                  ))}
                </div>
                <div className="mt-1 truncate text-[8.5px] text-faint">{task.subsystem}</div>
              </button>
            ))}
          </div>
        </div>
      </section>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,1fr)_380px]">
        <section className="card overflow-hidden">
          <div className="flex items-center justify-between border-b border-line px-4 py-2.5">
            <h2 className="flex items-center gap-2 text-[12.5px] font-semibold text-ink">
              <ShieldCheck size={13} className="text-emerald" /> Upstream Existence Guard
            </h2>
            <StatusBadge tone="emerald" icon>
              absent at {fmt.sha(data?.base_commit, 7)}
            </StatusBadge>
          </div>
          <div className="max-h-[280px] overflow-auto">
            <table className="w-full border-collapse text-[10px]">
              <thead className="sticky top-0 bg-code">
                <tr className="border-b border-line">
                  {["New public symbol", "Kind", "Target", "Task", "Status"].map((head) => (
                    <th key={head} className="table-head px-2 py-1.5">
                      {head}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {guardRows.map((row) => (
                  <tr key={`${row.task}-${row.name}`} className="border-b border-line/50 last:border-0">
                    <td className="px-2 py-1.5 font-mono text-[9.5px] text-ink">{row.name}</td>
                    <td className="px-2 py-1.5 font-mono text-[9px] text-faint">{row.kind}</td>
                    <td className="px-2 py-1.5 font-mono text-[9px] text-cyan">{row.target}</td>
                    <td className="px-2 py-1.5 font-mono text-[9px] text-muted">{row.task}</td>
                    <td className="px-2 py-1.5">
                      <StatusBadge tone={row.absent ? "emerald" : "rose"} dot>
                        {row.absent ? "ABSENT" : "COLLISION"}
                      </StatusBadge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className="card overflow-hidden">
          <div className="flex items-center justify-between border-b border-line px-4 py-2.5">
            <h2 className="flex items-center gap-2 text-[12.5px] font-semibold text-ink">
              <Database size={13} className="text-brand" /> dataset.toml
            </h2>
            <StatusBadge tone="muted">{adapters.data?.dataset.parsed ? "parsed" : "missing"}</StatusBadge>
          </div>
          <div className="p-3">
            <CodeBlock code={adapters.data?.dataset.raw ?? ""} filename="generated_tasks/dataset.toml" maxHeight="232px" />
          </div>
        </section>
      </div>

      <section className="card p-4">
        <div className="mb-2.5 flex items-center gap-2">
          <Globe2 size={14} className="text-cyan" />
          <h2 className="text-[13px] font-semibold text-ink">Available Everywhere — Distribution & Portability</h2>
        </div>
        <div className="grid grid-cols-1 gap-2 md:grid-cols-2 xl:grid-cols-4">
          {COMMANDS.map((item) => {
            const Icon = item.icon;
            return (
              <div key={item.title} className="flex flex-col rounded-lg border border-line bg-code/60 p-2.5">
                <div className="flex items-center justify-between gap-1">
                  <span className="flex items-center gap-1.5 text-[10.5px] font-semibold text-ink">
                    <Icon size={12} className="text-brand" /> {item.title}
                  </span>
                  <button className="text-faint hover:text-ink" onClick={() => void copy(item.title, item.command)}>
                    {copied === item.title ? <Check size={11} className="text-emerald" /> : <Clipboard size={11} />}
                  </button>
                </div>
                <p className="mt-1 min-h-[28px] text-[9px] leading-snug text-faint">{item.description}</p>
                <code className="mt-1.5 block break-words rounded border border-line bg-canvas/60 px-1.5 py-1 font-mono text-[8.5px] text-cyan">
                  {item.command}
                </code>
              </div>
            );
          })}
        </div>
      </section>

      <section className="card overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-2.5">
          <h2 className="flex items-center gap-2 text-[12.5px] font-semibold text-ink">
            <Code2 size={13} className="text-brand" /> Pluggable RepoAdapter Showcase
          </h2>
          <div className="flex flex-wrap items-center gap-1">
            {adapterList.map((adapter) => (
              <button
                key={adapter.filename}
                onClick={() => setAdapterTab(adapter.filename)}
                className={`tab ${adapterTab === adapter.filename ? "tab-active" : ""}`}
              >
                {adapter.language ?? adapter.filename}
                <span className={`h-1.5 w-1.5 rounded-full ${adapter.live ? "bg-emerald" : "bg-faint"}`} />
              </button>
            ))}
          </div>
        </div>
        {activeAdapter && (
          <div className="grid grid-cols-1 gap-3 p-3 lg:grid-cols-[240px_minmax(0,1fr)]">
            <div className="space-y-2">
              <div className="rounded-lg border border-line bg-code/60 p-2.5">
                <div className="font-mono text-[10.5px] text-ink">{activeAdapter.class_name}</div>
                <div className="mt-0.5 text-[9px] text-faint">{activeAdapter.filename}</div>
                <div className="mt-2 space-y-1 text-[9px]">
                  {[
                    ["repo", activeAdapter.repo_slug],
                    ["language", activeAdapter.language],
                    ["runner", activeAdapter.test_runner],
                    ["license", activeAdapter.license_id],
                    ["source", fmt.bytes(activeAdapter.source_bytes)],
                  ].map(([label, value]) => (
                    <div key={label} className="flex justify-between gap-2">
                      <span className="text-faint">{label}</span>
                      <span className="font-mono text-muted">{value ?? "—"}</span>
                    </div>
                  ))}
                </div>
                <div className="mt-2">
                  <StatusBadge tone={activeAdapter.live ? "emerald" : "muted"} dot>
                    {activeAdapter.live ? "LIVE ADAPTER" : "PLUGGABLE SCAFFOLD"}
                  </StatusBadge>
                </div>
              </div>
              {hoveredTask && (
                <div className="rounded-md border border-cyan/30 bg-cyan/[0.05] px-2 py-1.5 text-[9px] text-cyan">
                  Highlighting module ownership for {hoveredTask}
                </div>
              )}
            </div>
            <div className="min-w-0">
              <CodeBlock code={activeAdapter.source} filename={activeAdapter.filename} maxHeight="320px" />
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
