/** Strict interfaces for every payload the Track 1 backend exposes. */

export type Reward = number | null;

export interface GradeSummary {
  task_id?: string;
  p2p_passed?: number;
  p2p_total?: number;
  p2p_failed?: number;
  f2p_passed?: number;
  f2p_total?: number;
  reward?: number;
  [key: string]: unknown;
}

export interface Grade {
  reward: Reward;
  reward_txt: string | null;
  summary: GradeSummary | null;
  source: string;
  log_dir: string | null;
}

export interface LintStatus {
  passed: boolean;
  exit_code: number | null;
  log_path: string | null;
  log: string;
  source: string;
}

export interface Audit {
  passed?: boolean;
  canary_present?: boolean;
  leaked_private_symbols?: string[];
  diff_artifacts_found?: string[];
  security_flags?: string[];
  test_count?: number;
  unmapped_tests?: string[];
  [key: string]: unknown;
}

export interface Mutant {
  mutant_id: string;
  file_path?: string;
  operator: string;
  description?: string;
  killed: boolean;
  exit_code: number | null;
  diff_text?: string;
  log_excerpt?: string;
}

export interface MutationBlock {
  total: number | null;
  killed: number | null;
  initial_kill_rate: string | null;
  final_kill_rate: string | null;
  hardening_rounds: number | null;
  added_killing_tests: string[] | null;
  mutants: Mutant[];
}

export interface DiffFileStat {
  path: string;
  added: number;
  removed: number;
}

export interface DiffStats {
  added: number;
  removed: number;
  files_changed: number;
  files: DiffFileStat[];
}

export interface TaskPath {
  path: string;
  size: number;
  kind: "text" | "binary";
}

export interface TaskSummary {
  task_id: string;
  name: string;
  version: string | null;
  description: string | null;
  title: string;
  subsystem: string | null;
  repository: string;
  base_commit: string;
  license: string | null;
  schema_version: string | null;
  canary_guid: string | null;
  lint: LintStatus;
  nop: Grade;
  oracle: Grade;
  f2p: { count: number; tests: string[] };
  p2p: { count: number; tests: string[] };
  p2p_total: number;
  retries_used: number | null;
  first_pass_success: boolean | null;
  duration_sec: number | null;
  audit: Audit | null;
  mutation: MutationBlock;
  diff: DiffStats;
  certified: boolean;
  target_files: string[];
  required_public_api: string[];
  upstream_guard: UpstreamGuard | null;
  file_count: number;
  paths: TaskPath[];
}

export interface UpstreamCheck {
  kind: string;
  target: string;
  name: string;
  method?: string | null;
  exists_upstream: boolean;
}

export interface UpstreamGuard {
  task_id: string;
  upstream_absent: boolean;
  collisions: string[];
  checks: UpstreamCheck[];
}

export interface DiffRow {
  type: "add" | "del" | "ctx" | "hunk" | "meta";
  text: string;
  old: number | null;
  new: number | null;
}

export interface LineEnding {
  present: boolean;
  bytes?: number;
  crlf?: number;
  lone_cr?: number;
  lf_only?: boolean;
  final_newline?: boolean;
  shebang?: boolean;
}

export interface DockerAnnotation {
  line: number;
  label: string;
  detail: string;
  severity: "info" | "ok" | "warn";
  text: string;
}

export interface TaskDetail extends TaskSummary {
  toml: { raw: string; parsed: Record<string, unknown>; rows: { key: string; value: string }[] };
  files: Record<string, string>;
  diff_lines: DiffRow[];
  dockerfile: { raw: string; annotations: DockerAnnotation[]; base_image: string | null };
  line_endings: Record<string, LineEnding>;
  evidence_logs: LogFile[];
  reward_rule: { p2p_fail_floor: number; full_pass: number; partial: string; reference: string };
}

export interface ScoreRow {
  task_id: string;
  subsystem: string | null;
  base_commit: string;
  base_commit_short: string;
  lint: boolean;
  lint_exit: number | null;
  nop: Reward;
  oracle: Reward;
  f2p: number;
  p2p: number;
  retries: number | null;
  mutation_killed: number | null;
  mutation_total: number | null;
  certified: boolean;
}

export interface Overview {
  generated_at: string | null;
  repository: string;
  ref: string;
  base_commit: string;
  baseline_p2p_count: number | null;
  llm: Record<string, unknown>;
  metrics: Record<string, unknown>;
  kpis: {
    tasks: { value: number; total: number; certified: number };
    lint: { passed: number; total: number };
    nop: { passed: number; total: number; value: number };
    oracle: { passed: number; total: number; value: number };
    f2p_total: number;
    p2p_per_task: number | null;
    mutants: { killed: number; total: number };
    leaks: number;
    canaries: number;
    avg_task_seconds: number | null;
  };
  scorecard: ScoreRow[];
  telemetry_summary: {
    first_pass_yield?: string;
    final_pass_rate?: string;
    total_repair_retries?: number;
    total_duration_sec?: number;
    mutation_kill_rate?: string;
    llm_calls?: number;
    active_provider?: string;
    active_model?: string;
    avg_task_seconds?: number | null;
  };
  diversity: {
    total_tasks?: number;
    unique_subsystems?: number;
    all_upstream_absent?: boolean;
    pairwise: PairwiseDiversity[];
  };
  mutation_totals: { killed: number; total: number; tasks: number };
}

export interface PairwiseDiversity {
  task_a?: string;
  task_b?: string;
  overlap?: number;
  [key: string]: unknown;
}

export interface Health {
  checked_at: string;
  overall: "ok" | "degraded" | "error";
  docker: { status: "ok" | "error"; version: string | null; detail: string; latency_ms?: number };
  harbor: { status: "ok" | "error"; version: string | null; path: string | null; compatible: boolean; detail: string };
  llm: {
    status: string;
    providers: string[];
    active_provider: string | null;
    active_model: string | null;
    mode: string;
    detail: string;
  };
  repo: { is_repo: boolean; head?: string | null; branch?: string | null; remote?: string | null; dirty?: boolean };
  target: {
    repository: string;
    ref: string;
    base_commit: string;
    click_checkout: { is_repo: boolean; head?: string | null; branch?: string | null; dirty?: boolean };
  };
  workspace: {
    generated_tasks: string;
    evidence: string;
    task_count: number;
    tasks: string[];
    evidence_present: boolean;
  };
}

export interface JobLine {
  seq: number;
  text: string;
  ts: string;
}

export type JobStatus = "queued" | "running" | "succeeded" | "failed" | "cancelled";

export interface JobResult {
  reward?: number | null;
  reward_txt?: string | null;
  summary?: GradeSummary | null;
  output_dir?: string | null;
  verifier_dir?: string | null;
  evidence_copy?: string | null;
  generated_tasks?: string[];
  count?: number;
  note?: string;
  [key: string]: unknown;
}

export interface Job {
  id: string;
  kind: string;
  title: string;
  command: string[];
  cwd: string;
  meta: Record<string, unknown>;
  status: JobStatus;
  created_at: string | null;
  started_at: string | null;
  ended_at: string | null;
  exit_code: number | null;
  duration_sec: number | null;
  line_count?: number;
  last_seq?: number;
  result: JobResult;
  error: string | null;
  lines?: JobLine[];
  offset?: number;
  next_offset?: number;
}

export interface AdapterBlueprint {
  task_id: string;
  subsystem: string;
  title: string;
  target_files: string[];
  primary_behavior: string;
  required_public_api: string[];
  edge_cases: string[];
  traceability_keywords: string[];
}

export interface AdapterEntry {
  filename: string;
  class_name: string;
  live: boolean;
  name: string | null;
  repo_slug: string | null;
  language: string | null;
  license_id: string | null;
  test_runner: string | null;
  source: string;
  source_bytes: number;
}

export interface AdaptersResponse {
  adapters: AdapterEntry[];
  contract: { filename: string; source: string };
  dataset: { raw: string; parsed: Record<string, unknown> };
  blueprints: AdapterBlueprint[];
  repositories: {
    slug: string;
    url: string;
    language: string;
    runner: string;
    ref: string;
    live: boolean;
  }[];
}

export interface DiversityTask {
  task_id: string;
  subsystem: string;
  title: string;
  target_files: string[];
  required_public_api: string[];
  upstream_guard: UpstreamGuard;
}

export interface AstModule {
  module: string;
  name: string;
  lines: number;
  tasks: string[];
}

export interface DiversityResponse {
  repository: string;
  base_commit: string;
  total_tasks: number;
  unique_subsystems: number;
  all_upstream_absent: boolean;
  tasks: DiversityTask[];
  pairwise_diversity: PairwiseDiversity[];
  ast_modules: AstModule[];
  ast_available: boolean;
  module_count: number;
}

export interface MutationTask {
  task_id: string;
  initial_kill_rate: string | null;
  final_kill_rate: string | null;
  total_mutants: number;
  killed_mutants: number;
  hardening_rounds: number | null;
  added_killing_tests: string[];
  mutants: Mutant[];
}

export interface MutationReport {
  repository: string;
  base_commit: string;
  tasks: MutationTask[];
}

export interface LogFile {
  path: string;
  task_id: string | null;
  pass: "nop" | "oracle" | null;
  size: number;
  modified: string;
  text: boolean;
}

export interface LogContent {
  path: string;
  kind: "text" | "binary" | "directory";
  size?: number;
  modified?: string;
  content?: string | null;
  truncated?: boolean;
  children?: { name: string; kind: "dir" | "file"; size: number }[];
}

export interface SpecAuditFinding {
  task_id: string;
  passed: boolean;
  canary_present: boolean;
  canary_guid: string | null;
  leaked_private_symbols: string[];
  diff_artifacts_found: string[];
  security_flags: string[];
  test_count: number;
  unmapped_tests: string[];
  lf_files: Record<string, LineEnding>;
  lf_compliant: boolean;
  oracle_warning_lines: number;
}

export interface SpecAudit {
  generated_at: string;
  tasks: SpecAuditFinding[];
  summary: {
    tasks_checked: number;
    passed: number;
    leaked_identifiers: number;
    diff_artifacts: number;
    security_flags: number;
    lf_compliant: number;
    oracle_warning_lines: number;
  };
  upstream: { pyproject_filterwarnings: string | null; note: string };
}

export type ViewKey =
  | "overview"
  | "pipeline"
  | "tasks"
  | "harbor"
  | "mutation"
  | "diversity";
