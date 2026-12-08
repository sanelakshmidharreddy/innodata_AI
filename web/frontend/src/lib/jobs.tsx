import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { API_BASE, post } from "./api";
import type { Job, JobLine, JobStatus } from "../types";

interface LaunchResponse {
  job: Job;
  command?: string[];
}

interface JobsContextValue {
  job: Job | null;
  lines: JobLine[];
  status: JobStatus | "idle";
  busy: boolean;
  drawerOpen: boolean;
  setDrawerOpen: (open: boolean) => void;
  launch: (path: string, body: unknown, label?: string) => Promise<Job | null>;
  cancel: () => Promise<void>;
  clear: () => void;
  revision: number;
  lastError: string | null;
}

const JobsContext = createContext<JobsContextValue | null>(null);

function streamUrl(jobId: string): string {
  if (API_BASE) {
    const origin = new URL(API_BASE, window.location.origin);
    const protocol = origin.protocol === "https:" ? "wss:" : "ws:";
    return `${protocol}//${origin.host}/ws/jobs/${jobId}`;
  }
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${protocol}//${window.location.host}/ws/jobs/${jobId}`;
}

function sseUrl(jobId: string): string {
  return `${API_BASE}/api/jobs/${jobId}/stream`;
}

export function JobsProvider({ children }: { children: ReactNode }) {
  const [job, setJob] = useState<Job | null>(null);
  const [lines, setLines] = useState<JobLine[]>([]);
  const [busy, setBusy] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [revision, setRevision] = useState(0);
  const [lastError, setLastError] = useState<string | null>(null);
  const socketRef = useRef<WebSocket | null>(null);
  const sourceRef = useRef<EventSource | null>(null);
  const jobIdRef = useRef<string | null>(null);

  const detach = useCallback(() => {
    if (socketRef.current) {
      socketRef.current.onclose = null;
      socketRef.current.close();
      socketRef.current = null;
    }
    if (sourceRef.current) {
      sourceRef.current.close();
      sourceRef.current = null;
    }
  }, []);

  useEffect(() => () => detach(), [detach]);

  const finish = useCallback((status: JobStatus, payload?: Partial<Job>) => {
    setBusy(false);
    setJob((current) =>
      current
        ? {
            ...current,
            ...payload,
            status,
            result: (payload?.result as Job["result"]) ?? current.result,
          }
        : current,
    );
    setRevision((value) => value + 1);
    detach();
  }, [detach]);

  const attach = useCallback(
    (jobId: string) => {
      detach();
      jobIdRef.current = jobId;
      const handle = (raw: string) => {
        if (jobIdRef.current !== jobId) return;
        let message: Record<string, unknown>;
        try {
          message = JSON.parse(raw) as Record<string, unknown>;
        } catch {
          return;
        }
        if (message.type === "line" && message.line) {
          const line = message.line as JobLine;
          setLines((current) => (current.some((item) => item.seq === line.seq) ? current : [...current, line]));
        } else if (message.type === "snapshot") {
          setJob((current) =>
            current
              ? {
                  ...current,
                  status: (message.status as JobStatus) ?? current.status,
                  result: (message.result as Job["result"]) ?? current.result,
                }
              : current,
          );
        } else if (message.type === "end") {
          finish((message.status as JobStatus) ?? "succeeded", {
            exit_code: (message.exit_code as number | null) ?? null,
            duration_sec: (message.duration_sec as number | null) ?? null,
            result: (message.result as Job["result"]) ?? undefined,
          });
        }
      };

      try {
        const socket = new WebSocket(streamUrl(jobId));
        socketRef.current = socket;
        socket.onmessage = (event) => handle(String(event.data));
        socket.onerror = () => {
          socket.close();
          const source = new EventSource(sseUrl(jobId));
          sourceRef.current = source;
          source.onmessage = (event) => handle(String(event.data));
          source.onerror = () => source.close();
        };
        socket.onclose = () => {
          if (jobIdRef.current === jobId && socketRef.current === socket) {
            socketRef.current = null;
          }
        };
      } catch {
        const source = new EventSource(sseUrl(jobId));
        sourceRef.current = source;
        source.onmessage = (event) => handle(String(event.data));
      }
    },
    [detach, finish],
  );

  const launch = useCallback(
    async (path: string, body: unknown, label = "Live job"): Promise<Job | null> => {
      setLastError(null);
      setBusy(true);
      setDrawerOpen(true);
      try {
        const payload = await post<LaunchResponse>(path, body);
        const created = payload.job;
        setJob({ ...created, title: created.title || label });
        setLines([]);
        attach(created.id);
        return created;
      } catch (error) {
        setBusy(false);
        setLastError(error instanceof Error ? error.message : String(error));
        return null;
      }
    },
    [attach],
  );

  const cancel = useCallback(async () => {
    if (!job) return;
    try {
      const updated = await post<Job>(`/api/jobs/${job.id}/cancel`);
      finish("cancelled", updated);
    } catch (error) {
      setLastError(error instanceof Error ? error.message : String(error));
    }
  }, [finish, job]);

  const clear = useCallback(() => setLines([]), []);

  const value = useMemo<JobsContextValue>(
    () => ({
      job,
      lines,
      status: job?.status ?? "idle",
      busy,
      drawerOpen,
      setDrawerOpen,
      launch,
      cancel,
      clear,
      revision,
      lastError,
    }),
    [job, lines, busy, drawerOpen, launch, cancel, clear, revision, lastError],
  );

  return <JobsContext.Provider value={value}>{children}</JobsContext.Provider>;
}

export function useJobs(): JobsContextValue {
  const context = useContext(JobsContext);
  if (!context) throw new Error("useJobs must be used inside <JobsProvider>");
  return context;
}

export function useJobStream(jobId: string | null, onMessage: (message: Record<string, unknown>) => void) {
  const handler = useRef(onMessage);
  handler.current = onMessage;
  useEffect(() => {
    if (!jobId) return;
    let socket: WebSocket | null = null;
    let source: EventSource | null = null;
    const handle = (raw: string) => {
      try {
        handler.current(JSON.parse(raw) as Record<string, unknown>);
      } catch {
        /* ignore malformed frames */
      }
    };
    try {
      socket = new WebSocket(streamUrl(jobId));
      socket.onmessage = (event) => handle(String(event.data));
      socket.onerror = () => {
        socket?.close();
        source = new EventSource(sseUrl(jobId));
        source.onmessage = (event) => handle(String(event.data));
      };
    } catch {
      source = new EventSource(sseUrl(jobId));
      source.onmessage = (event) => handle(String(event.data));
    }
    return () => {
      socket?.close();
      source?.close();
    };
  }, [jobId]);
}
