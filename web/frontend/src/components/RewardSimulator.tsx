import { useMemo, useState } from "react";
import { Calculator, RotateCcw } from "lucide-react";
import { StatusBadge } from "./StatusBadge";

export default function RewardSimulator({ f2pTotal, p2pTotal }: { f2pTotal: number; p2pTotal: number }) {
  const [p2pFailed, setP2pFailed] = useState(0);
  const [f2pPassed, setF2pPassed] = useState(f2pTotal);

  const reward = useMemo(() => {
    if (p2pFailed > 0) return 0;
    if (f2pTotal > 0 && f2pPassed >= f2pTotal) return 1;
    return f2pTotal > 0 ? f2pPassed / f2pTotal : 0;
  }, [p2pFailed, f2pPassed, f2pTotal]);

  const verdict =
    p2pFailed > 0
      ? { tone: "rose" as const, label: "Regression floor → 0.0" }
      : reward === 1
        ? { tone: "emerald" as const, label: "Full pass → 1.0" }
        : { tone: "amber" as const, label: "Partial credit" };

  const reset = () => {
    setP2pFailed(0);
    setF2pPassed(f2pTotal);
  };

  return (
    <div className="card p-3.5">
      <div className="mb-3 flex items-center justify-between">
        <div className="flex items-center gap-1.5">
          <Calculator size={14} className="text-brand" />
          <span className="text-xs font-semibold text-ink">Innodata Reward Simulator</span>
        </div>
        <button className="btn-ghost !px-1.5 !py-1" onClick={reset} title="Reset to oracle pass">
          <RotateCcw size={12} />
        </button>
      </div>

      <div className="mb-3 rounded-lg border border-line bg-code p-3">
        <div className="flex items-end justify-between">
          <div>
            <div className="section-title">Computed reward</div>
            <div
              className={`mt-0.5 font-mono text-3xl font-semibold leading-none tnum ${
                reward === 1 ? "text-emerald" : reward === 0 ? "text-sky" : "text-amber"
              }`}
            >
              {reward.toFixed(2)}
            </div>
          </div>
          <StatusBadge tone={verdict.tone} dot>
            {verdict.label}
          </StatusBadge>
        </div>
        <div className="mt-2 font-mono text-[10px] leading-relaxed text-faint">
          {p2pFailed > 0
            ? "any P2P failure → reward 0.0"
            : f2pPassed >= f2pTotal
              ? "all F2P + P2P pass → reward 1.0"
              : `passed_f2p / total_f2p = ${f2pPassed} / ${f2pTotal}`}
        </div>
      </div>

      <label className="mb-3 block">
        <div className="mb-1 flex items-center justify-between text-[11px]">
          <span className="text-muted">P2P failed (regressions)</span>
          <span className="font-mono text-ink tnum">
            {p2pFailed} / {p2pTotal || "—"}
          </span>
        </div>
        <input
          type="range"
          min={0}
          max={Math.max(1, Math.min(10, p2pTotal || 10))}
          value={p2pFailed}
          onChange={(event) => setP2pFailed(Number(event.target.value))}
          className="h-1.5 w-full cursor-pointer appearance-none rounded-full bg-line accent-brand"
        />
      </label>

      <label className="block">
        <div className="mb-1 flex items-center justify-between text-[11px]">
          <span className="text-muted">F2P passed</span>
          <span className="font-mono text-ink tnum">
            {f2pPassed} / {f2pTotal}
          </span>
        </div>
        <input
          type="range"
          min={0}
          max={Math.max(1, f2pTotal)}
          value={f2pPassed}
          onChange={(event) => setF2pPassed(Number(event.target.value))}
          className="h-1.5 w-full cursor-pointer appearance-none rounded-full bg-line accent-brand"
        />
      </label>
    </div>
  );
}
