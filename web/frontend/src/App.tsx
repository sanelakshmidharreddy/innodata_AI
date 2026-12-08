import { useCallback, useEffect, useState } from "react";
import Sidebar, { type NavCounts } from "./components/Sidebar";
import TopBar from "./components/TopBar";
import TerminalDrawer from "./components/TerminalDrawer";
import OverviewView from "./views/OverviewView";
import PipelineStudioView from "./views/PipelineStudioView";
import TaskInspectorView from "./views/TaskInspectorView";
import HarborVerifierView from "./views/HarborVerifierView";
import MutationLabView from "./views/MutationLabView";
import DiversityPortabilityView from "./views/DiversityPortabilityView";
import { useApi } from "./lib/api";
import { useJobs } from "./lib/jobs";
import type { DiversityResponse, Health, Overview, ViewKey } from "./types";

const VIEW_KEYS: ViewKey[] = ["overview", "pipeline", "tasks", "harbor", "mutation", "diversity"];

function readInitialView(): ViewKey {
  const hash = window.location.hash.replace("#", "") as ViewKey;
  return VIEW_KEYS.includes(hash) ? hash : "overview";
}

function readInitialTheme(): "dark" | "light" {
  const stored = window.localStorage.getItem("thrones-theme");
  return stored === "light" ? "light" : "dark";
}

export default function App() {
  const [view, setView] = useState<ViewKey>(readInitialView);
  const [collapsed, setCollapsed] = useState(false);
  const [theme, setTheme] = useState<"dark" | "light">(readInitialTheme);
  const [inspectorTask, setInspectorTask] = useState<string | null>(null);
  const [healthNonce, setHealthNonce] = useState(0);
  const { revision, busy, drawerOpen, setDrawerOpen, status, job } = useJobs();

  const health = useApi<Health>(`/api/health?refresh=true&_=${healthNonce}`, [healthNonce]);
  const overview = useApi<Overview>("/api/overview", [revision]);
  const diversity = useApi<DiversityResponse>("/api/evidence/diversity", [revision]);

  useEffect(() => {
    const root = document.documentElement;
    root.classList.remove("dark", "light");
    root.classList.add(theme);
    window.localStorage.setItem("thrones-theme", theme);
  }, [theme]);

  useEffect(() => {
    window.location.hash = view;
  }, [view]);

  useEffect(() => {
    const onHash = () => setView(readInitialView());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  const navigate = useCallback((next: ViewKey) => setView(next), []);
  const inspect = useCallback((taskId: string) => {
    setInspectorTask(taskId);
    setView("tasks");
  }, []);

  const counts: NavCounts = {
    tasks: overview.data?.kpis.tasks.total ?? 0,
    certified: overview.data?.kpis.tasks.certified ?? 0,
    mutants: overview.data?.kpis.mutants.total ?? 0,
    modules: diversity.data?.module_count ?? 0,
  };

  const running = status === "running" || status === "queued";

  return (
    <div className="min-h-screen bg-canvas text-ink">
      <Sidebar
        active={view}
        onNavigate={navigate}
        collapsed={collapsed}
        onToggle={() => setCollapsed((value) => !value)}
        counts={counts}
        health={health.data}
        healthLoading={health.loading}
        onRefreshHealth={() => setHealthNonce((value) => value + 1)}
      />
      <div
        className="flex min-h-screen min-w-0 flex-col transition-[margin] duration-200"
        style={{ marginLeft: collapsed ? 68 : 240 }}
      >
        <TopBar
          active={view}
          health={health.data}
          theme={theme}
          onToggleTheme={() => setTheme((value) => (value === "dark" ? "light" : "dark"))}
          drawerOpen={drawerOpen}
          onToggleDrawer={() => setDrawerOpen(!drawerOpen)}
          running={running}
          onRunVerification={() => setView("harbor")}
        />
        <main className={`min-w-0 flex-1 px-4 py-4 ${drawerOpen ? "pb-[248px]" : ""}`}>
          {health.error && view === "overview" && (
            <div className="mb-3 rounded-lg border border-rose/35 bg-rose/[0.06] px-3 py-2 text-[11px] text-rose">
              Health probe failed: {health.error}. Task inspection and evidence views remain available.
            </div>
          )}
          {view === "overview" && (
            <OverviewView health={health.data} revision={revision} onNavigate={navigate} onInspect={inspect} />
          )}
          {view === "pipeline" && <PipelineStudioView health={health.data} />}
          {view === "tasks" && (
            <TaskInspectorView
              revision={revision}
              taskId={inspectorTask}
              onTaskChange={(taskId) => setInspectorTask(taskId)}
            />
          )}
          {view === "harbor" && <HarborVerifierView revision={revision} />}
          {view === "mutation" && <MutationLabView revision={revision} />}
          {view === "diversity" && <DiversityPortabilityView revision={revision} />}
        </main>
        <footer className="mt-auto flex flex-wrap items-center justify-between gap-2 border-t border-line px-4 py-2 text-[9px] text-faint">
          <span>
            Innodata AI Hackathon 2026 · Track 1 Coding Task Factory · Team Thrones
          </span>
          <span className="flex items-center gap-2 font-mono">
            <span>pallets/click @ v8.5.1</span>
            <span className="h-1 w-1 rounded-full bg-faint" />
            <span>{job ? `${job.kind} · ${job.id}` : "no active job"}</span>
            <span className="h-1 w-1 rounded-full bg-faint" />
            <span className={busy ? "text-amber" : "text-emerald"}>{busy ? "busy" : "idle"}</span>
          </span>
        </footer>
      </div>
      <TerminalDrawer />
    </div>
  );
}
