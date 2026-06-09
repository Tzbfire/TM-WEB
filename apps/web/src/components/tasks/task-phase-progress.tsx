import type { JobPhase } from "@/lib/api/types";

const phaseLabels: Record<JobPhase, string> = {
  preparing: "准备",
  thinking: "思考",
  drafting: "起草",
  rewriting: "重写",
  validating: "校验",
  polishing: "润色",
  persisting: "保存",
  done: "完成",
  failed: "失败",
  cancelled: "取消"
};

export function TaskPhaseProgress({ phase, percent }: { phase: JobPhase; percent: number }) {
  const safePercent = Math.max(0, Math.min(100, percent));

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between text-sm">
        <span className="font-medium">{phaseLabels[phase]}</span>
        <span className="text-muted-foreground">{safePercent}%</span>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-muted">
        <div className="h-full rounded-full bg-primary transition-all" style={{ width: `${safePercent}%` }} />
      </div>
    </div>
  );
}
