import { useState } from "react";
import {
  Check,
  ChevronRight,
  Copy,
  Moon,
  Play,
  Sun,
  TerminalSquare,
} from "lucide-react";
import type { Health, ViewKey } from "../types";
import { copyText } from "../lib/api";
import { StatusBadge } from "./StatusBadge";

const LABELS: Record<ViewKey, string> = {
  overview: "Mission Control",
  pipeline: "Pipeline Studio",
  tasks: "Task Inspector",
  harbor: "Harbor Verifier",
  mutation: "Quality & Mutation Lab",
  diversity: "Diversity & Portability",
};

export default function TopBar({
  active,
  health,
  theme,
  onToggleTheme,
  drawerOpen,
  onToggleDrawer,
  running,
  onRunVerification,
}: {
  active: ViewKey;
  health: Health | null;
  theme: "dark" | "light";
  onToggleTheme: () => void;
  drawerOpen: boolean;
  onToggleDrawer: () => void;
  running: boolean;
  onRunVerification: () => void;
}) {
  const [copied, setCopied] = useState(false);
  const sha = health?.target.base_commit ?? "";

  const copySha = async () => {
    if (sha && (await copyText(sha))) {
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    }
  };

  return (
    <header className="sticky top-0 z-30 flex h-14 shrink-0 items-center justify-between gap-3 border-b border-line bg-card/85 px-4 backdrop-blur-md">
      <div className="flex min-w-0 items-center gap-2.5">
        <span className="hidden text-[11px] font-medium text-faint sm:inline">Task Factory</span>
        <ChevronRight size={12} className="hidden shrink-0 text-faint sm:inline" />
        <h1 className="truncate text-[13px] font-semibold tracking-tight text-ink">{LABELS[active]}</h1>
        <button
          onClick={copySha}
          title={sha ? `Copy full 40-char base commit (${sha})` : "Base commit"}
          className="ml-1 hidden items-center gap-1.5 rounded-full border border-line bg-code px-2.5 py-1 font-mono text-[10px] text-muted transition-colors hover:border-brand/50 hover:text-ink md:flex"
        >
          <span className="h-1.5 w-1.5 rounded-full bg-brand" />
          pallets/click @ v8.5.1
          <span className="text-faint">·</span>
          <span className="text-cyan tnum">{sha ? sha.slice(0, 7) : "cf19179"}</span>
          {copied ? <Check size={10} className="text-emerald" /> : <Copy size={10} className="text-faint" />}
        </button>
      </div>

      <div className="flex shrink-0 items-center gap-1.5">
        {health && (
          <div className="mr-1 hidden items-center gap-1.5 xl:flex">
            <StatusBadge tone={health.docker.status === "ok" ? "emerald" : "rose"} dot>
              Docker
            </StatusBadge>
            <StatusBadge tone={health.harbor.compatible ? "emerald" : health.harbor.status === "ok" ? "amber" : "rose"} dot>
              Harbor
            </StatusBadge>
            <StatusBadge tone={health.llm.status === "missing" ? "amber" : "emerald"} dot>
              {health.llm.active_provider ? `LLM · ${health.llm.active_provider}` : "LLM"}
            </StatusBadge>
          </div>
        )}
        <button className="btn" onClick={onRunVerification} title="Jump to the live Harbor verification console">
          <Play size={12} className="text-emerald" />
          <span className="hidden sm:inline">Run Verification</span>
        </button>
        <button
          onClick={onToggleDrawer}
          className={`btn ${drawerOpen ? "!border-brand/60 !text-brand" : ""}`}
          title="Toggle live terminal drawer"
        >
          <span className="relative flex items-center">
            <TerminalSquare size={13} />
            {running && (
              <span className="absolute -right-1 -top-1 h-1.5 w-1.5 animate-pulseDot rounded-full bg-amber" />
            )}
          </span>
          <span className="hidden lg:inline">Terminal</span>
          {running && <span className="font-mono text-[9px] text-amber">live</span>}
        </button>
        <button onClick={onToggleTheme} className="btn !px-2" title="Toggle dark / light theme">
          {theme === "dark" ? <Sun size={14} /> : <Moon size={14} />}
        </button>
      </div>
    </header>
  );
}
