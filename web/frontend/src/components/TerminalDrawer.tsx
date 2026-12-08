import { useEffect, useMemo, useRef, useState } from "react";
import {
  Check,
  ChevronDown,
  ChevronUp,
  Copy,
  Eraser,
  Square,
  TerminalSquare,
  WrapText,
} from "lucide-react";
import { useJobs } from "../lib/jobs";
import { copyText, fmt } from "../lib/api";
import { RunBadge } from "./StatusBadge";

function classify(text: string): string {
  const trimmed = text.trim();
  if (/^(\[web\] process exited with code [1-9]|traceback|error|failed|exception)/i.test(trimmed)) return "text-rose";
  if (/^(\[web\] process exited with code 0|passed|success|oracle=1\.0|killed)/i.test(trimmed)) return "text-emerald";
  if (/^(warn|warning|retry|retrying)/i.test(trimmed)) return "text-amber";
  if (trimmed.startsWith("$") || trimmed.startsWith("CMD:")) return "text-brand";
  if (/^\[(factory|harbor|mutation|diff|web)\]/.test(trimmed)) return "text-cyan";
  return "text-slate-300";
}

export default function TerminalDrawer() {
  const { job, lines, status, drawerOpen, setDrawerOpen, cancel, clear } = useJobs();
  const [autoScroll, setAutoScroll] = useState(true);
  const [wrap, setWrap] = useState(false);
  const [copied, setCopied] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const [now, setNow] = useState(Date.now());
  const scrollRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (status !== "running" && status !== "queued") return;
    const timer = window.setInterval(() => setNow(Date.now()), 500);
    return () => window.clearInterval(timer);
  }, [status]);

  useEffect(() => {
    if (!autoScroll || !scrollRef.current) return;
    scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
  }, [lines, autoScroll, drawerOpen, collapsed]);

  const elapsed = useMemo(() => {
    if (!job?.started_at) return 0;
    const start = new Date(job.started_at).getTime();
    if (Number.isNaN(start)) return job.duration_sec ?? 0;
    const end = job.ended_at ? new Date(job.ended_at).getTime() : now;
    return Math.max(0, (end - start) / 1000);
  }, [job, now]);

  if (!drawerOpen) return null;

  const copyAll = async () => {
    if (await copyText(lines.map((line) => line.text).join("\n"))) {
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1400);
    }
  };

  return (
    <section
      className="fixed inset-x-0 bottom-0 z-50 border-t border-line bg-code shadow-[0_-18px_40px_rgba(0,0,0,0.35)]"
      aria-label="Global live terminal"
    >
      <div className="flex h-9 items-center justify-between gap-2 border-b border-line/80 bg-card px-3">
        <div className="flex min-w-0 items-center gap-2">
          <TerminalSquare size={13} className="shrink-0 text-brand" />
          <span className="text-[11px] font-semibold text-ink">Live Terminal</span>
          {job ? (
            <>
              <span className="hidden truncate text-[10.5px] text-muted sm:inline">{job.title}</span>
              <span className="chip hidden sm:inline-flex">{job.id}</span>
              <RunBadge status={status} />
            </>
          ) : (
            <span className="text-[10.5px] text-faint">No job yet — launch any action to stream real stdout/stderr.</span>
          )}
        </div>
        <div className="flex shrink-0 items-center gap-1">
          {job && (
            <span className="mr-1 font-mono text-[10px] text-faint tnum">
              {fmt.clock(job.started_at)} · {elapsed.toFixed(1)}s · {lines.length.toLocaleString()} lines
            </span>
          )}
          <button className="btn-ghost !px-1.5 !py-1" onClick={() => setAutoScroll((value) => !value)} title="Toggle auto-scroll">
            <span className={`font-mono text-[9px] ${autoScroll ? "text-emerald" : "text-faint"}`}>AUTO</span>
          </button>
          <button className="btn-ghost !px-1.5 !py-1" onClick={() => setWrap((value) => !value)} title="Toggle wrap">
            <WrapText size={12} className={wrap ? "text-brand" : ""} />
          </button>
          <button className="btn-ghost !px-1.5 !py-1" onClick={clear} title="Clear buffered output">
            <Eraser size={12} />
          </button>
          <button className="btn-ghost !px-1.5 !py-1" onClick={copyAll} title="Copy all output">
            {copied ? <Check size={12} className="text-emerald" /> : <Copy size={12} />}
          </button>
          {job && (status === "running" || status === "queued") && (
            <button className="btn !border-rose/40 !py-1 !text-rose hover:!border-rose" onClick={cancel}>
              <Square size={11} /> Stop
            </button>
          )}
          <button className="btn-ghost !px-1.5 !py-1" onClick={() => setCollapsed((value) => !value)} title="Collapse drawer">
            {collapsed ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
          </button>
          <button className="btn-ghost !px-1.5 !py-1" onClick={() => setDrawerOpen(false)} title="Close drawer">
            ×
          </button>
        </div>
      </div>

      {!collapsed && (
        <>
          <div
            ref={scrollRef}
            className="h-[210px] overflow-auto px-3 py-2 font-mono text-[11px] leading-[1.55]"
            style={{ backdropFilter: "blur(2px)" }}
          >
            {lines.length === 0 ? (
              <div className="space-y-1 px-1 py-2 text-faint">
                <div className="text-muted">$ harbor lint generated_tasks/click_bytesize_type</div>
                <div className="text-faint/70">$ harbor run -p generated_tasks/&lt;task&gt; -a nop -k 1 -y</div>
                <div className="text-faint/70">$ harbor run -p generated_tasks/&lt;task&gt; -a oracle -k 1 -y</div>
                <div className="opacity-70">Select any action in the app; output streams here over WebSocket/SSE.</div>
              </div>
            ) : (
              lines.map((line) => (
                <div key={line.seq} className="flex gap-2 whitespace-pre-wrap break-words">
                  <span className="w-8 shrink-0 select-none text-right text-[9.5px] text-faint/60 tnum">{line.seq}</span>
                  <span className={classify(line.text)}>{line.text || " "}</span>
                </div>
              ))
            )}
          </div>
          {job && (
            <div className="flex flex-wrap items-center gap-2 border-t border-line/70 bg-card/80 px-3 py-1.5 font-mono text-[10px] text-faint">
              <span className="text-muted">$</span>
              <span className="min-w-0 flex-1 truncate">{job.command.join(" ")}</span>
              {job.exit_code !== null && (
                <span className={job.exit_code === 0 ? "text-emerald" : "text-rose"}>exit={job.exit_code}</span>
              )}
              {job.result?.reward !== undefined && job.result.reward !== null && (
                <span className="text-emerald">reward={job.result.reward}</span>
              )}
              {job.result?.summary && (
                <span>
                  f2p {job.result.summary.f2p_passed ?? "?"}/{job.result.summary.f2p_total ?? "?"} · p2p{" "}
                  {job.result.summary.p2p_passed ?? "?"}/{job.result.summary.p2p_total ?? "?"}
                </span>
              )}
            </div>
          )}
        </>
      )}
    </section>
  );
}
