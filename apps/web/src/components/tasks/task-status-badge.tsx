import { Badge } from "@/components/common/badge";
import type { JobStatus } from "@/lib/api/types";
import { cn } from "@/lib/utils";

const labels: Record<JobStatus, string> = {
  queued: "排队中",
  running: "运行中",
  succeeded: "已完成",
  failed: "失败",
  cancelled: "已取消",
  retrying: "重试中"
};

const colors: Record<JobStatus, string> = {
  queued: "bg-muted text-muted-foreground",
  running: "bg-blue-50 text-blue-700",
  succeeded: "bg-emerald-50 text-emerald-700",
  failed: "bg-red-50 text-red-700",
  cancelled: "bg-zinc-100 text-zinc-600",
  retrying: "bg-amber-50 text-amber-700"
};

export function TaskStatusBadge({ status }: { status: JobStatus }) {
  return <Badge className={cn("border-transparent", colors[status])}>{labels[status]}</Badge>;
}
