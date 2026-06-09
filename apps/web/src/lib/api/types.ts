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

export interface PromptTemplateSummary {
  id: string;
  name: string;
  category: string;
  is_builtin: boolean;
  is_enabled: boolean;
}

export interface AiProviderSummary {
  id: string;
  name: string;
  provider_type: string;
  status: string;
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

export type AgentEventType = "message" | "thinking" | "tool_call" | "tool_result" | "warning" | "error" | "done";

export interface AgentRunSummary {
  id: string;
  title: string;
  mode: string;
  status: JobStatus;
  updated_at: string;
}

export interface AgentEvent {
  id: string;
  run_id: string;
  type: AgentEventType;
  payload: unknown;
  created_at: string;
}
