import { useMemo, useState } from "react";
import { Check, Copy, WrapText } from "lucide-react";
import { copyText } from "../lib/api";

interface CodeBlockProps {
  code: string;
  language?: string;
  filename?: string;
  maxHeight?: string;
  showLineNumbers?: boolean;
  wrap?: boolean;
  emptyLabel?: string;
  tone?: "default" | "danger";
}

const MAX_RENDERED_LINES = 3000;

function lineClass(line: string): string {
  const trimmed = line.trim();
  if (/^(\+|diff --git)/.test(line)) return "text-emerald/90";
  if (/^-/.test(line)) return "text-rose/90";
  if (/^@@/.test(line)) return "text-cyan";
  if (/^(EXIT: 0|PASS|SUCCESS|.*reward.*1\.0)/i.test(trimmed)) return "text-emerald";
  if (/^(EXIT: [1-9]|FAIL|ERROR|Traceback)/i.test(trimmed)) return "text-rose";
  if (/^(WARN|WARNING)/i.test(trimmed)) return "text-amber";
  if (/^(\$|CMD:)/.test(trimmed)) return "text-brand";
  return "";
}

export default function CodeBlock({
  code,
  language,
  filename,
  maxHeight = "420px",
  showLineNumbers = true,
  wrap = false,
  emptyLabel = "No content",
  tone = "default",
}: CodeBlockProps) {
  const [copied, setCopied] = useState(false);
  const [wrapped, setWrapped] = useState(wrap);
  const lines = useMemo(() => (code ? code.replace(/\r\n/g, "\n").split("\n") : []), [code]);
  const clipped = lines.length > MAX_RENDERED_LINES;
  const visible = clipped ? lines.slice(0, MAX_RENDERED_LINES) : lines;

  const onCopy = async () => {
    if (await copyText(code)) {
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1400);
    }
  };

  return (
    <div className="overflow-hidden rounded-lg border border-line bg-code">
      <div className="flex items-center justify-between gap-2 border-b border-line/80 px-3 py-1.5">
        <div className="flex min-w-0 items-center gap-2">
          <span className="truncate font-mono text-[11px] text-muted">{filename ?? language ?? "output"}</span>
          {clipped && <span className="chip">showing first {MAX_RENDERED_LINES.toLocaleString()} lines</span>}
        </div>
        <div className="flex shrink-0 items-center gap-1">
          <button className="btn-ghost !px-1.5 !py-1" onClick={() => setWrapped((value) => !value)} title="Toggle line wrap">
            <WrapText size={13} />
          </button>
          <button className="btn-ghost !px-1.5 !py-1" onClick={onCopy} title="Copy to clipboard">
            {copied ? <Check size={13} className="text-emerald" /> : <Copy size={13} />}
          </button>
        </div>
      </div>
      <div className="overflow-auto" style={{ maxHeight }}>
        {visible.length === 0 ? (
          <div className="px-3 py-4 text-xs text-faint">{emptyLabel}</div>
        ) : (
          <table className="w-full border-collapse font-mono text-[11.5px] leading-[1.55]">
            <tbody>
              {visible.map((line, index) => (
                <tr key={index} className="align-top hover:bg-white/[0.03]">
                  {showLineNumbers && (
                    <td className="w-10 select-none border-r border-line/60 px-2 text-right text-[10.5px] text-faint/80 tnum">
                      {index + 1}
                    </td>
                  )}
                  <td
                    className={`px-3 py-0 ${
                      tone === "danger" ? "text-rose/90" : lineClass(line) || "text-slate-300 dark:text-slate-300"
                    } ${wrapped ? "whitespace-pre-wrap break-words" : "whitespace-pre"}`}
                  >
                    {line || " "}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
