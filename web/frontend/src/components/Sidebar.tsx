import {
  Activity,
  ChevronsLeft,
  ChevronsRight,
  FlaskConical,
  Gauge,
  Layers,
  Network,
  PackageSearch,
  RefreshCw,
  Workflow,
} from "lucide-react";
import type { Health, ViewKey } from "../types";
import { HealthDot } from "./StatusBadge";

export interface NavCounts {
  tasks: number;
  mutants: number;
  modules: number;
  certified: number;
}

const NAV: { key: ViewKey; label: string; icon: typeof Gauge; hint: string }[] = [
  { key: "overview", label: "Overview", icon: Gauge, hint: "Mission control & judge scorecard" },
  { key: "pipeline", label: "Pipeline Studio", icon: Workflow, hint: "6-stage orchestrator" },
  { key: "tasks", label: "Task Inspector", icon: PackageSearch, hint: "Harbor package explorer" },
  { key: "harbor", label: "Harbor Verifier", icon: FlaskConical, hint: "Lint / nop / oracle console" },
  { key: "mutation", label: "Quality & Mutation Lab", icon: Layers, hint: "Mutation + leakage audit" },
  { key: "diversity", label: "Diversity & Portability", icon: Network, hint: "AST map & run everywhere" },
];

export default function Sidebar({
  active,
  onNavigate,
  collapsed,
  onToggle,
  counts,
  health,
  healthLoading,
  onRefreshHealth,
}: {
  active: ViewKey;
  onNavigate: (view: ViewKey) => void;
  collapsed: boolean;
  onToggle: () => void;
  counts: NavCounts;
  health: Health | null;
  healthLoading: boolean;
  onRefreshHealth: () => void;
}) {
  const badges: Record<ViewKey, string | null> = {
    overview: counts.certified ? `${counts.certified}/${counts.tasks}` : null,
    pipeline: "6",
    tasks: String(counts.tasks),
    harbor: "3",
    mutation: counts.mutants ? `${counts.mutants}` : null,
    diversity: counts.modules ? `${counts.modules}` : null,
  };

  const healthItems = health
    ? [
        { label: "Docker Engine", state: health.docker.status },
        { label: `Harbor ${health.harbor.version ? `v${health.harbor.version}` : "v0.25.x"}`, state: health.harbor.status },
        { label: "LLM Provider", state: health.llm.status === "missing" ? "error" : "ok" },
      ]
    : [
        { label: "Docker Engine", state: "unknown" },
        { label: "Harbor v0.25.x", state: "unknown" },
        { label: "LLM Provider", state: "unknown" },
      ];

  return (
    <aside
      className={`fixed inset-y-0 left-0 z-40 flex flex-col border-r border-line bg-card transition-[width] duration-200 ${
        collapsed ? "w-[68px]" : "w-[240px]"
      }`}
    >
      <div className={`flex h-14 shrink-0 items-center border-b border-line ${collapsed ? "justify-center px-2" : "px-4"}`}>
        {collapsed ? (
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand/15 font-mono text-[13px] font-bold text-brand">
            T
          </div>
        ) : (
          <div className="min-w-0">
            <div className="flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-sm bg-brand" />
              <span className="truncate text-[12.5px] font-bold tracking-tight text-ink">THRONES //</span>
              <span className="text-[12.5px] font-medium text-muted">Task Factory</span>
            </div>
            <div className="mt-0.5 flex items-center gap-1.5">
              <span className="rounded border border-cyan/30 bg-cyan/10 px-1 py-px font-mono text-[9px] font-semibold text-cyan">
                TRACK 1
              </span>
              <span className="font-mono text-[9.5px] text-faint">Harbor v0.25.x</span>
            </div>
          </div>
        )}
      </div>

      <nav className="flex-1 space-y-0.5 overflow-y-auto px-2 py-3">
        {!collapsed && <div className="section-title px-2 pb-1.5">Command Views</div>}
        {NAV.map((item) => {
          const Icon = item.icon;
          const isActive = item.key === active;
          const badge = badges[item.key];
          return (
            <button
              key={item.key}
              onClick={() => onNavigate(item.key)}
              title={collapsed ? item.label : item.hint}
              className={`group flex w-full items-center gap-2.5 rounded-lg px-2 py-2 text-left transition-colors ${
                isActive ? "bg-brand/12 text-ink shadow-[inset_2px_0_0_#3B82F6]" : "text-muted hover:bg-elevated hover:text-ink"
              } ${collapsed ? "justify-center" : ""}`}
            >
              <Icon size={16} className={isActive ? "shrink-0 text-brand" : "shrink-0 text-faint group-hover:text-muted"} />
              {!collapsed && (
                <>
                  <span className="min-w-0 flex-1 truncate text-[12px] font-medium">{item.label}</span>
                  {badge && (
                    <span
                      className={`shrink-0 rounded px-1 py-px font-mono text-[9.5px] tnum ${
                        isActive ? "bg-brand/20 text-brand" : "bg-elevated text-faint"
                      }`}
                    >
                      {badge}
                    </span>
                  )}
                </>
              )}
            </button>
          );
        })}
      </nav>

      <div className="shrink-0 border-t border-line p-2">
        {!collapsed && (
          <div className="mb-1.5 flex items-center justify-between px-1">
            <span className="section-title">System Health</span>
            <button
              onClick={onRefreshHealth}
              className="rounded p-1 text-faint transition-colors hover:text-ink"
              title="Refresh health probes"
            >
              <RefreshCw size={11} className={healthLoading ? "animate-spin" : ""} />
            </button>
          </div>
        )}
        <div className={`space-y-1 ${collapsed ? "flex flex-col items-center" : ""}`}>
          {healthItems.map((item) => (
            <div
              key={item.label}
              className={`flex items-center gap-2 rounded-md px-1.5 py-1 ${collapsed ? "" : "bg-code/60"}`}
              title={`${item.label}: ${item.state}`}
            >
              <HealthDot status={item.state as "ok" | "error" | "unknown"} />
              {!collapsed && (
                <>
                  <span className="min-w-0 flex-1 truncate text-[10.5px] text-muted">{item.label}</span>
                  <span
                    className={`font-mono text-[9px] uppercase ${
                      item.state === "ok" ? "text-emerald" : item.state === "error" ? "text-rose" : "text-faint"
                    }`}
                  >
                    {item.state === "ok" ? "live" : item.state}
                  </span>
                </>
              )}
            </div>
          ))}
        </div>
        <button
          onClick={onToggle}
          className={`mt-2 flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-[10.5px] text-faint transition-colors hover:bg-elevated hover:text-ink ${
            collapsed ? "justify-center" : ""
          }`}
          title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
        >
          {collapsed ? <ChevronsRight size={14} /> : <ChevronsLeft size={14} />}
          {!collapsed && <span>Collapse</span>}
        </button>
        {!collapsed && (
          <div className="mt-1 flex items-center gap-1.5 px-2 font-mono text-[9px] text-faint/80">
            <Activity size={10} /> {health?.checked_at ? "probed just now" : "probing…"}
          </div>
        )}
      </div>
    </aside>
  );
}
