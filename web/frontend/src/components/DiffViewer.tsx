import { useMemo, useState } from "react";
import { Columns2, Rows3 } from "lucide-react";
import type { DiffFileStat, DiffRow } from "../types";

interface DiffViewerProps {
  rows?: DiffRow[];
  patch?: string;
  files?: DiffFileStat[];
  maxHeight?: string;
}

export function parsePatch(patch: string): DiffRow[] {
  const rows: DiffRow[] = [];
  let oldNo = 0;
  let newNo = 0;
  for (const line of patch.replace(/\r\n/g, "\n").split("\n")) {
    if (line.startsWith("@@")) {
      const match = line.match(/@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@/);
      if (match) {
        oldNo = Number(match[1]);
        newNo = Number(match[2]);
      }
      rows.push({ type: "hunk", text: line, old: null, new: null });
    } else if (
      line.startsWith("diff --git") ||
      line.startsWith("index ") ||
      line.startsWith("--- ") ||
      line.startsWith("+++ ") ||
      line.startsWith("new file") ||
      line.startsWith("deleted file") ||
      line.startsWith("similarity index")
    ) {
      rows.push({ type: "meta", text: line, old: null, new: null });
    } else if (line.startsWith("+")) {
      rows.push({ type: "add", text: line.slice(1), old: null, new: newNo++ });
    } else if (line.startsWith("-")) {
      rows.push({ type: "del", text: line.slice(1), old: oldNo++, new: null });
    } else {
      rows.push({ type: "ctx", text: line.startsWith(" ") ? line.slice(1) : line, old: oldNo++, new: newNo++ });
    }
  }
  return rows;
}

const ROW_BG: Record<DiffRow["type"], string> = {
  add: "bg-emerald/[0.08]",
  del: "bg-rose/[0.08]",
  hunk: "bg-cyan/[0.06]",
  meta: "bg-elevated/60",
  ctx: "",
};

const ROW_FG: Record<DiffRow["type"], string> = {
  add: "text-emerald",
  del: "text-rose",
  hunk: "text-cyan",
  meta: "text-faint",
  ctx: "text-slate-300",
};

function gutter(value: number | null): string {
  return value === null ? "" : String(value);
}

function SplitHunk({ rows }: { rows: DiffRow[] }) {
  type Pair = { left: DiffRow | null; right: DiffRow | null };
  const pairs: Pair[] = [];
  let index = 0;
  while (index < rows.length) {
    const row = rows[index];
    if (row.type === "del") {
      const next = rows[index + 1];
      if (next && next.type === "add") {
        pairs.push({ left: row, right: next });
        index += 2;
        continue;
      }
      pairs.push({ left: row, right: null });
      index += 1;
      continue;
    }
    if (row.type === "add") {
      pairs.push({ left: null, right: row });
      index += 1;
      continue;
    }
    pairs.push({ left: row, right: row });
    index += 1;
  }
  return (
    <table className="w-full table-fixed border-collapse font-mono text-[11px] leading-[1.55]">
      <tbody>
        {pairs.map((pair, pairIndex) => (
          <tr key={pairIndex} className="align-top">
            <td className="w-[52%] border-r border-line/60">
              {pair.left ? <SplitCell row={pair.left} side="left" /> : <div className="h-[18px] bg-canvas/40" />}
            </td>
            <td className="w-[48%]">
              {pair.right ? <SplitCell row={pair.right} side="right" /> : <div className="h-[18px] bg-canvas/40" />}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function SplitCell({ row, side }: { row: DiffRow; side: "left" | "right" }) {
  const number = side === "left" ? row.old : row.new;
  return (
    <div className={`flex ${ROW_BG[row.type]}`}>
      <span className="w-9 shrink-0 select-none px-1.5 text-right text-[10px] text-faint/80 tnum">{gutter(number)}</span>
      <pre className={`min-w-0 flex-1 overflow-x-auto px-1.5 ${ROW_FG[row.type]}`}>{row.text || " "}</pre>
    </div>
  );
}

export default function DiffViewer({ rows, patch, files, maxHeight = "460px" }: DiffViewerProps) {
  const [mode, setMode] = useState<"unified" | "split">("unified");
  const parsed = useMemo(() => rows ?? parsePatch(patch ?? ""), [rows, patch]);

  const groups = useMemo(() => {
    const result: { header: DiffRow | null; rows: DiffRow[] }[] = [];
    let current: { header: DiffRow | null; rows: DiffRow[] } = { header: null, rows: [] };
    for (const row of parsed) {
      if (row.type === "meta") {
        if (current.rows.length || result.length === 0) {
          if (current.rows.length || current.header) result.push(current);
          current = { header: row, rows: [] };
        } else {
          current.header = row;
        }
      } else {
        current.rows.push(row);
      }
    }
    if (current.rows.length || current.header) result.push(current);
    return result.filter((group) => group.header || group.rows.length);
  }, [parsed]);

  const added = files?.reduce((sum, file) => sum + file.added, 0) ?? 0;
  const removed = files?.reduce((sum, file) => sum + file.removed, 0) ?? 0;

  return (
    <div className="overflow-hidden rounded-lg border border-line bg-code">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line/80 px-3 py-1.5">
        <div className="flex items-center gap-2 font-mono text-[11px] text-muted">
          <span>solution/fix.patch</span>
          {files && (
            <>
              <span className="chip !text-emerald">+{added}</span>
              <span className="chip !text-rose">−{removed}</span>
              <span className="chip">{files.length} file{files.length === 1 ? "" : "s"}</span>
            </>
          )}
        </div>
        <div className="flex rounded-md border border-line p-0.5">
          <button
            className={`rounded px-1.5 py-1 text-[10.5px] font-medium ${mode === "unified" ? "bg-elevated text-ink" : "text-faint"}`}
            onClick={() => setMode("unified")}
          >
            <Rows3 size={12} className="mr-1 inline" /> Unified
          </button>
          <button
            className={`rounded px-1.5 py-1 text-[10.5px] font-medium ${mode === "split" ? "bg-elevated text-ink" : "text-faint"}`}
            onClick={() => setMode("split")}
          >
            <Columns2 size={12} className="mr-1 inline" /> Split
          </button>
        </div>
      </div>
      <div className="overflow-auto" style={{ maxHeight }}>
        {mode === "split" ? (
          <SplitHunk rows={parsed.filter((row) => row.type !== "meta")} />
        ) : (
          <table className="w-full border-collapse font-mono text-[11px] leading-[1.55]">
            <tbody>
              {parsed.map((row, index) => (
                <tr key={index} className={`align-top ${ROW_BG[row.type]}`}>
                  <td className="w-9 select-none border-r border-line/50 px-1.5 text-right text-[10px] text-faint/80 tnum">
                    {gutter(row.old)}
                  </td>
                  <td className="w-9 select-none border-r border-line/50 px-1.5 text-right text-[10px] text-faint/80 tnum">
                    {gutter(row.new)}
                  </td>
                  <td className="w-4 select-none pl-1.5 text-faint">
                    {row.type === "add" ? "+" : row.type === "del" ? "−" : " "}
                  </td>
                  <td className={`px-2 ${ROW_FG[row.type]}`}>
                    <pre className="overflow-x-auto">{row.text || " "}</pre>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        {parsed.length === 0 && <div className="px-3 py-4 text-xs text-faint">No diff rows parsed.</div>}
      </div>
      {groups.length > 0 && (
        <div className="border-t border-line/70 px-3 py-1.5 font-mono text-[10px] text-faint">
          {groups.length} hunk group{groups.length === 1 ? "" : "s"} · {parsed.length} rendered lines
        </div>
      )}
    </div>
  );
}
