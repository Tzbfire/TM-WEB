import type { JobEvent } from "@/lib/api/types";
import { cn } from "@/lib/utils";

const typeLabels: Record<JobEvent["type"], string> = {
  progress: "进度",
  chunk: "正文",
  thinking: "思考",
  tool_call: "工具调用",
  tool_result: "工具结果",
  warning: "警告",
  error: "错误",
  done: "完成"
};

export function TaskEventList({ events }: { events: JobEvent[] }) {
  if (events.length === 0) {
    return <div className="rounded-md border border-dashed border-border p-6 text-sm text-muted-foreground">暂无任务事件。</div>;
  }

  return (
    <div className="space-y-3">
      {events.map((event) => (
        <div key={event.id} className="rounded-md border border-border bg-white/80 p-3">
          <div className="flex items-center justify-between gap-3 text-xs text-muted-foreground">
            <span
              className={cn(
                "rounded-full px-2 py-0.5",
                event.type === "error" && "bg-red-50 text-red-700",
                event.type === "warning" && "bg-amber-50 text-amber-700",
                event.type === "done" && "bg-emerald-50 text-emerald-700",
                event.type !== "error" && event.type !== "warning" && event.type !== "done" && "bg-muted"
              )}
            >
              {typeLabels[event.type]}
            </span>
            <time>{new Date(event.created_at).toLocaleString("zh-CN")}</time>
          </div>
          {event.message ? <p className="mt-2 text-sm">{event.message}</p> : null}
          {event.type === "chunk" || event.type === "thinking" ? (
            <pre className="mt-2 whitespace-pre-wrap rounded-md bg-muted p-3 text-xs text-muted-foreground">
              {typeof event.payload === "string" ? event.payload : JSON.stringify(event.payload, null, 2)}
            </pre>
          ) : null}
        </div>
      ))}
    </div>
  );
}
