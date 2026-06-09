import type { JobEvent } from "@/lib/api/types";

export function parseJobEvent(data: string): JobEvent {
  const parsed = JSON.parse(data) as JobEvent;

  if (!parsed.id || !parsed.job_id || !parsed.type || !parsed.phase || !parsed.created_at) {
    throw new Error("任务事件缺少必要字段");
  }

  return parsed;
}

export function isTerminalJobEvent(event: JobEvent) {
  return event.type === "done" || event.phase === "done" || event.phase === "failed" || event.phase === "cancelled";
}
