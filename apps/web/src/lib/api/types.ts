export type HttpMethod = "GET" | "POST" | "PATCH" | "DELETE";

export type JobStatus = "queued" | "running" | "succeeded" | "failed" | "cancelled" | "retrying";

export type JobPhase =
  | "preparing"
  | "thinking"
  | "drafting"
  | "rewriting"
  | "validating"
  | "polishing"
  | "persisting"
  | "done"
  | "failed"
  | "cancelled";

export type JobEventType = "progress" | "chunk" | "thinking" | "tool_call" | "tool_result" | "warning" | "error" | "done";

export interface ApiErrorPayload {
  code: string;
  message: string;
  details?: unknown;
}

export interface User {
  id: string;
  email: string;
  display_name: string;
}

export interface ProjectSummary {
  id: string;
  name: string;
  description: string;
  updated_at: string;
}

export interface PromptVersion {
  id: string;
  template_id: string;
  version: string;
  content: string;
  payload_json: Record<string, unknown>;
  created_at: string;
}

export interface PromptTemplateSummary {
  id: string;
  slug: string;
  name: string;
  description?: string | null;
  category: string;
  category_slug: string;
  is_builtin: boolean;
  current_version?: string | null;
  created_at: string;
  updated_at: string;
}

export interface PromptTemplateDetail extends PromptTemplateSummary {
  current_version_content?: string | null;
  current_version_payload?: Record<string, unknown> | null;
  versions: PromptVersion[];
}

export interface PromptTestResult {
  id: string;
  run_id: string;
  output_text: string;
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  payload_json: Record<string, unknown>;
  created_at: string;
}

export interface PromptTestRun {
  id: string;
  template_id: string;
  version_id?: string | null;
  user_id: string;
  project_id?: string | null;
  provider_id?: string | null;
  model_id?: string | null;
  status: string;
  duration_ms?: number | null;
  input_json: Record<string, unknown>;
  error_message?: string | null;
  payload_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
  result?: PromptTestResult | null;
}

export interface AiProviderSummary {
  id: string;
  name: string;
  slug: string;
  provider_type: string;
  base_url?: string | null;
  status: string;
  is_enabled: boolean;
  payload_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface AiModelSummary {
  id: string;
  provider_id: string;
  model_name: string;
  display_name: string;
  context_window?: number | null;
  max_output_tokens?: number | null;
  supports_streaming: boolean;
  is_default: boolean;
  is_enabled: boolean;
  payload_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface UsageRecord {
  id: string;
  user_id: string;
  project_id?: string | null;
  provider_id?: string | null;
  model_id?: string | null;
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  duration_ms: number;
  status: string;
  purpose: string;
  payload_json: Record<string, unknown>;
  created_at: string;
}

export interface UsageSummary {
  total_prompt_tokens: number;
  total_completion_tokens: number;
  total_tokens: number;
  total_duration_ms: number;
  records: UsageRecord[];
}

export interface DesignEntity {
  id: string;
  project_id: string;
  name: string;
  description?: string | null;
  payload_json: Record<string, unknown>;
}

export interface GenerateTaskRequest {
  title?: string | null;
  prompt_template_id?: string | null;
  provider_id?: string | null;
  model_id?: string | null;
  input_json: Record<string, unknown>;
}

export interface GenerateArtifact {
  id: string;
  project_id: string;
  title: string;
  status: string;
  storage_key?: string | null;
  content_hash?: string | null;
  payload_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
  outline_id?: string | null;
  volume_id?: string | null;
  chapter_plan_id?: string | null;
  volume_index?: number;
  chapter_index?: number;
  blueprint_type?: string;
}

export interface ChapterSummary extends GenerateArtifact {
  chapter_plan_id?: string | null;
  chapter_index: number;
}

export interface ChapterGenerateRequest {
  title?: string | null;
  chapter_plan_id?: string | null;
  prompt_template_id?: string | null;
  provider_id?: string | null;
  model_id?: string | null;
  context_id?: string | null;
  auto_rewrite?: boolean;
  input_json?: Record<string, unknown>;
}

export interface ChapterRewriteRequest {
  source_version_id?: string | null;
  rewrite_type?: string;
  prompt_template_id?: string | null;
  provider_id?: string | null;
  model_id?: string | null;
  input_json?: Record<string, unknown>;
}

export interface ChapterVersion {
  id: string;
  chapter_id: string;
  version_number: number;
  storage_key?: string | null;
  content_hash?: string | null;
  payload_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface ChapterDetail extends ChapterSummary {
  versions: ChapterVersion[];
}

export interface ContextPackageRequest {
  scope_type?: string;
  target_id?: string | null;
  generation_type?: string;
  token_budget?: number | null;
  payload_json?: Record<string, unknown>;
}

export interface ContextPackage {
  id: string;
  context_id: string;
  project_id: string;
  scope_type: string;
  target_id?: string | null;
  generation_type: string;
  source_hash: string;
  storage_key?: string | null;
  content_hash?: string | null;
  token_estimate: number;
  status: string;
  payload_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface FactSnapshot {
  id: string;
  project_id: string;
  snapshot_version: number;
  source_hash: string;
  fact_count: number;
  storage_key?: string | null;
  content_hash?: string | null;
  payload_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface ValidationResult {
  id: string;
  project_id: string;
  target_type: string;
  target_id?: string | null;
  check_type: string;
  status: string;
  severity: string;
  message: string;
  payload_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface IndexItem {
  id: string;
  project_id: string;
  source_type: string;
  source_id?: string | null;
  title: string;
  storage_key?: string | null;
  content_hash?: string | null;
  payload_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface ChapterChunk {
  id: string;
  chapter_id: string;
  chunk_index: number;
  storage_key?: string | null;
  content_hash?: string | null;
  token_estimate: number;
  payload_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface TaskRead {
  id: string;
  project_id: string;
  batch_id?: string | null;
  celery_task_id?: string | null;
  job_type: string;
  title: string;
  status: JobStatus;
  phase: JobPhase;
  percent: number;
  input_json: Record<string, unknown>;
  result_json?: Record<string, unknown> | null;
  error_message?: string | null;
  payload_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface GenerationJobSummary {
  id: string;
  type: string;
  status: JobStatus;
  phase: JobPhase;
  percent: number;
  title: string;
  updated_at: string;
}

export interface GenerationJobDetail extends GenerationJobSummary {
  input?: unknown;
  result?: unknown;
  error?: string | null;
}

export interface JobEvent {
  id: string;
  job_id: string;
  type: JobEventType;
  phase: JobPhase;
  percent?: number;
  message?: string;
  payload?: unknown;
  created_at: string;
}

export type AgentStatus =
  | "queued"
  | "running"
  | "waiting_confirm"
  | "succeeded"
  | "failed"
  | "cancelled";

export type AgentPhase =
  | "preparing"
  | "reading"
  | "thinking"
  | "planning"
  | "waiting_confirm"
  | "applying"
  | "done"
  | "failed"
  | "cancelled";

export type ToolCallStatus = "previewed" | "waiting_confirm" | "confirmed" | "rejected" | "applied" | "failed";

export type AgentEventType = "message" | "thinking" | "tool_call" | "tool_result" | "warning" | "error" | "done";

export interface AgentRunCreate {
  project_id: string;
  title?: string;
  mode?: string;
  input_json?: Record<string, unknown>;
}

export interface AgentMessageCreate {
  role?: string;
  content: string;
  payload_json?: Record<string, unknown>;
}

export interface AgentMessageRead {
  id: string;
  run_id: string;
  role: string;
  content: string;
  payload_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface ToolDecisionRequest {
  comment?: string | null;
  payload_json?: Record<string, unknown>;
}

export interface ToolResultRead {
  id: string;
  tool_call_id: string;
  status: string;
  result_json: Record<string, unknown>;
  error_message?: string | null;
  payload_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface ToolCallRead {
  id: string;
  run_id: string;
  user_id: string;
  project_id: string;
  tool_name: string;
  tool_type: string;
  status: ToolCallStatus;
  arguments_json: Record<string, unknown>;
  preview_json: Record<string, unknown>;
  decision_json?: Record<string, unknown> | null;
  error_message?: string | null;
  payload_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
  results: ToolResultRead[];
}

export interface AgentRunSummary {
  id: string;
  user_id: string;
  project_id: string;
  title: string;
  mode: string;
  status: AgentStatus;
  phase: AgentPhase;
  percent: number;
  error_message?: string | null;
  created_at: string;
  updated_at: string;
}

export interface AgentEvent {
  id: string;
  run_id: string;
  type: AgentEventType;
  event_type: AgentEventType;
  phase: AgentPhase;
  percent?: number | null;
  message?: string | null;
  payload?: unknown;
  payload_json: Record<string, unknown>;
  created_at: string;
}

export interface AgentRunRead extends AgentRunSummary {
  input_json: Record<string, unknown>;
  result_json?: Record<string, unknown> | null;
  payload_json: Record<string, unknown>;
  messages: AgentMessageRead[];
  events: AgentEvent[];
  tool_calls: ToolCallRead[];
}
