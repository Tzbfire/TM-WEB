import { Activity, RefreshCcw, XCircle } from "lucide-react";
import { Button } from "@/components/common/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/common/card";
import { PageHeader } from "@/components/layout/page-header";
import { TaskEventList } from "@/components/tasks/task-event-list";
import { TaskPhaseProgress } from "@/components/tasks/task-phase-progress";
import { TaskStatusBadge } from "@/components/tasks/task-status-badge";
import type { GenerationJobSummary, JobEvent } from "@/lib/api/types";

const jobs: GenerationJobSummary[] = [
  {
    id: "job-demo-outline",
    type: "outline_generation",
    status: "running",
    phase: "drafting",
    percent: 46,
    title: "长篇大纲生成",
    updated_at: "2026-06-09T10:10:00.000Z"
  },
  {
    id: "job-demo-validation",
    type: "project_validation",
    status: "queued",
    phase: "preparing",
    percent: 0,
    title: "项目一致性校验",
    updated_at: "2026-06-09T09:40:00.000Z"
  }
];

const events: JobEvent[] = [
  {
    id: "evt-1",
    job_id: "job-demo-outline",
    type: "progress",
    phase: "thinking",
    percent: 15,
    message: "已加载 ContentGuide 与 FactSnapshot。",
    created_at: "2026-06-09T10:01:00.000Z"
  },
  {
    id: "evt-2",
    job_id: "job-demo-outline",
    type: "thinking",
    phase: "drafting",
    percent: 32,
    payload: "正在拆分主线、角色动机与卷级冲突。",
    created_at: "2026-06-09T10:04:00.000Z"
  },
  {
    id: "evt-3",
    job_id: "job-demo-outline",
    type: "chunk",
    phase: "drafting",
    percent: 46,
    payload: "第一卷：命运触发\n第二卷：势力博弈\n第三卷：真相反转",
    created_at: "2026-06-09T10:08:00.000Z"
  }
];

export default function TasksPage() {
  const activeJob = jobs[0];

  return (
    <>
      <PageHeader
        title="任务中心"
        description="统一查看 Celery 后台长任务状态、阶段进度、事件流、取消与重试入口。"
        actions={
          <>
            <Button variant="secondary" size="sm">
              <RefreshCcw className="mr-2 h-4 w-4" />
              重试
            </Button>
            <Button variant="danger" size="sm">
              <XCircle className="mr-2 h-4 w-4" />
              取消
            </Button>
          </>
        }
      />
      <div className="grid gap-4 xl:grid-cols-[360px_1fr]">
        <div className="space-y-3">
          {jobs.map((job) => (
            <Card key={job.id} className="bg-white/86">
              <CardHeader>
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <CardTitle className="flex items-center gap-2 text-base">
                      <Activity className="h-4 w-4 text-primary" />
                      {job.title}
                    </CardTitle>
                    <CardDescription>{job.type}</CardDescription>
                  </div>
                  <TaskStatusBadge status={job.status} />
                </div>
              </CardHeader>
              <CardContent>
                <TaskPhaseProgress phase={job.phase} percent={job.percent} />
                <p className="mt-3 text-xs text-muted-foreground">更新时间：{new Date(job.updated_at).toLocaleString("zh-CN")}</p>
              </CardContent>
            </Card>
          ))}
        </div>
        <Card>
          <CardHeader>
            <CardTitle>{activeJob.title}事件流</CardTitle>
            <CardDescription>后续接入 `{`GET /api/tasks/${activeJob.id}/events`}` 的 SSE 增量事件。</CardDescription>
          </CardHeader>
          <CardContent>
            <TaskEventList events={events} />
          </CardContent>
        </Card>
      </div>
    </>
  );
}
