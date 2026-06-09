import type { AgentEvent } from "@/lib/api/types";

export function parseAgentEvent(data: string): AgentEvent {
  const parsed = JSON.parse(data) as AgentEvent;

  if (!parsed.id || !parsed.run_id || !parsed.type || !parsed.created_at) {
    throw new Error("Agent 事件缺少必要字段");
  }

  return parsed;
}
