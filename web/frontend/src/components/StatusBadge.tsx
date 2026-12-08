import type { ReactNode } from "react";
import { AlertTriangle, CheckCircle2, CircleDashed, ShieldCheck, XCircle } from "lucide-react";

export type Tone = "emerald" | "rose" | "amber" | "sky" | "brand" | "cyan" | "muted";

const TONES: Record<Tone, string> = {
  emerald: "border-emerald/35 bg-emerald/10 text-emerald",
  rose: "border-rose/35 bg-rose/10 text-rose",
  amber: "border-amber/35 bg-amber/10 text-amber",
  sky: "border-sky/35 bg-sky/10 text-sky",
  brand: "border-brand/35 bg-brand/10 text-brand",
  cyan: "border-cyan/35 bg-cyan/10 text-cyan",
  muted: "border-line bg-elevated text-muted",
};

export function StatusBadge({
  tone,
  children,
  dot = false,
  icon = false,
  title,
}: {
  tone: Tone;
  children: ReactNode;
  dot?: boolean;
  icon?: boolean;
  title?: string;
}) {
  return (
    <span className={`pill ${TONES[tone]}`} title={title}>
      {dot && <span className="h-1.5 w-1.5 rounded-full bg-current" />}
      {icon && <CheckCircle2 size={11} strokeWidth={2.5} />}
      {children}
    </span>
  );
}

export function LintBadge({ passed, exitCode }: { passed: boolean; exitCode?: number | null }) {
  return (
    <StatusBadge
      tone={passed ? "emerald" : "rose"}
      icon
      title={`harbor lint exit code ${exitCode ?? (passed ? 0 : "unknown")}`}
    >
      {passed ? "PASS" : "FAIL"}
    </StatusBadge>
  );
}

export function RewardBadge({ kind, reward }: { kind: "nop" | "oracle"; reward: number | null }) {
  if (kind === "nop") {
    const ok = reward === 0;
    return (
      <StatusBadge tone={ok ? "sky" : "rose"} dot title="Baseline nop is expected to earn 0.0 with zero P2P regressions">
        {ok ? "0.0 (Expected Baseline)" : reward === null ? "—" : reward.toFixed(1)}
      </StatusBadge>
    );
  }
  const ok = reward === 1;
  return (
    <StatusBadge tone={ok ? "emerald" : reward === null ? "muted" : "rose"} dot title="Oracle solution must score exactly 1.0">
      {reward === null ? "—" : reward.toFixed(1)} {ok ? "PASS" : ""}
    </StatusBadge>
  );
}

export function MutationBadge({ killed, total }: { killed: number | null; total: number | null }) {
  if (!total) return <StatusBadge tone="muted">—</StatusBadge>;
  const complete = killed === total;
  return (
    <StatusBadge tone={complete ? "emerald" : "amber"} dot icon={complete}>
      {killed ?? 0}/{total} killed
    </StatusBadge>
  );
}

export function RunBadge({ status }: { status: string }) {
  if (status === "running" || status === "queued") {
    return (
      <StatusBadge tone="amber" dot title="Process is running">
        <span className="animate-pulseDot">RUNNING</span>
      </StatusBadge>
    );
  }
  if (status === "succeeded") {
    return (
      <StatusBadge tone="emerald" icon>
        PASSED
      </StatusBadge>
    );
  }
  if (status === "cancelled") {
    return (
      <StatusBadge tone="muted">
        <CircleDashed size={11} /> CANCELLED
      </StatusBadge>
    );
  }
  if (status === "failed") {
    return (
      <StatusBadge tone="rose" icon={false}>
        <XCircle size={11} /> FAILED
      </StatusBadge>
    );
  }
  return <StatusBadge tone="muted">IDLE</StatusBadge>;
}

export function HealthDot({ status }: { status: "ok" | "error" | "degraded" | "unknown" }) {
  const color =
    status === "ok" ? "bg-emerald" : status === "degraded" ? "bg-amber" : status === "error" ? "bg-rose" : "bg-faint";
  return <span className={`h-2 w-2 shrink-0 rounded-full ${color} ${status === "ok" ? "" : "animate-pulseDot"}`} />;
}

export const Shield = ShieldCheck;
export const Warn = AlertTriangle;
