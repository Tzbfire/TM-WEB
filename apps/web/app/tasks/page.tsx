"use client";

import * as React from "react";
import { Activity, PlayCircle, RefreshCcw, XCircle } from "lucide-react";
import { Button } from "@/components/common/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/common/card";
import { PageHeader } from "@/components/layout/page-header";
import { TaskEventList } from "@/components/tasks/task-event-list";
import { TaskPhaseProgress } from "@/components/tasks/task-phase-progress";
import { TaskStatusBadge } from "@/components/tasks/task-status-badge";
import { apiClient } from "@/lib/api/client";
import { endpoints } from "@/lib/api/endpoints";
import type { GenerationJobDetail, GenerationJobSummary, JobEvent } from "@/lib/api/types";
import { useTaskEvents } from "@/lib/sse/use-task-events";

const DEV_USER_ID = process.env.NEXT_PUBLIC_DEV_USER_ID ?? "00000000-0000-0000-0000-000000000001";
const DEV_PROJECT_ID = process.env.NEXT_PUBLIC_DEV_PROJECT_ID ?? "00000000-0000-0000-0000-000000000001";
const authHeaders = { "X-TM-User-Id": DEV_USER_ID };

type TaskResponse = {
  id: string;
  project_id: string;
  job_type: string;
  title: string;
  status: GenerationJobSummary["status"];
  phase: GenerationJobSummary["phase"];
  percent: number;
  input_json: unknown;
  result_json?: unknown;
  error_message?: string | null;
  updated_at: string;
};

function mapTask(task: TaskResponse): GenerationJobDetail {
  return {
    id: task.id,
    type: task.job_type,
    status: task.status,
    phase: task.phase,
    percent: task.percent,
    title: task.title,
    updated_at: task.updated_at,
    input: task.input_json,
    result: task.result_json,
    error: task.error_message
  };
}

function mergeEvent(job: GenerationJobDetail, event: JobEvent): GenerationJobDetail {
  const status = event.type === "done" ? "succeeded" : event.type === "error" ? "failed" : job.status;
  return {
    ...job,
    status,
    phase: event.phase,
    percent: event.percent ?? job.percent,
    updated_at: event.created_at,
    result: event.payload ?? job.result,
    error: event.type === "error" ? event.message ?? job.error : job.error
  };
}

export default function TasksPage() {
  const [jobs, setJobs] = React.useState<GenerationJobDetail[]>([]);
  const [activeJobId, setActiveJobId] = React.useState<string | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [loading, setLoading] = React.useState(false);
  const activeJob = jobs.find((job) => job.id === activeJobId) ?? jobs[0];
  const taskEvents = useTaskEvents(activeJob?.id ?? "", [], Boolean(activeJob));

  const refreshJobs = React.useCallback(async () => {
    setLoading(true);
    try {
      const data = await apiClient.get<TaskResponse[]>(endpoints.tasks, { headers: authHeaders });
      const mapped = data.map(mapTask);
      setJobs(mapped);
      setActiveJobId((current) => current ?? mapped[0]?.id ?? null);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "读取任务列表失败");
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void refreshJobs();
  }, [refreshJobs]);

  React.useEffect(() => {
    const latest = taskEvents.latest;
    if (!activeJob || !latest) {
      return;
    }
    setJobs((current) => current.map((job) => (job.id === activeJob.id ? mergeEvent(job, latest) : job)));
  }, [activeJob, taskEvents.latest]);

  const createDemoTask = async () => {
    try {
      const task = await apiClient.post<TaskResponse, unknown>(
        endpoints.tasks,
        {
          project_id: DEV_PROJECT_ID,
          title: "Demo 生成任务",
          input_json: { step_delay_seconds: 0.2 }
        },
        { headers: authHeaders }
      );
      const mapped = mapTask(task);
      setJobs((current) => [mapped, ...current]);
      setActiveJobId(mapped.id);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "创建任务失败，请确认开发用户与项目已存在");
    }
  };

  const cancelTask = async () => {
    if (!activeJob) {
      return;
    }
    try {
      await apiClient.post(endpoints.taskCancel(activeJob.id), undefined, { headers: authHeaders });
      await refreshJobs();
    } catch (err) {
      setError(err instanceof Error ? err.message : "取消任务失败");
    }
  };

  const retryTask = async () => {
    if (!activeJob) {
      return;
    }
    try {
      const task = await apiClient.post<TaskResponse, undefined>(endpoints.taskRetry(activeJob.id), undefined, { headers: authHeaders });
      const mapped = mapTask(task);
      setJobs((current) => current.map((job) => (job.id === mapped.id ? mapped : job)));
      setActiveJobId(mapped.id);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "重试任务失败");
    }
  };

  return (
    <>
      <PageHeader
        title="任务中心"
        description="统一查看 Celery 后台长任务状态、阶段进度、事件流、取消与重试入口。"
        actions={
          <>
            <Button variant="secondary" size="sm" onClick={refreshJobs} disabled={loading}>
              <RefreshCcw className="mr-2 h-4 w-4" />
              刷新
            </Button>
            <Button size="sm" onClick={createDemoTask}>
              <PlayCircle className="mr-2 h-4 w-4" />
              创建 demo 任务
            </Button>
            <Button variant="secondary" size="sm" onClick={retryTask} disabled={!activeJob || !["failed", "cancelled"].includes(activeJob.status)}>
              <RefreshCcw className="mr-2 h-4 w-4" />
              重试
            </Button>
            <Button variant="danger" size="sm" onClick={cancelTask} disabled={!activeJob || ["succeeded", "failed", "cancelled"].includes(activeJob.status)}>
              <XCircle className="mr-2 h-4 w-4" />
              取消
            </Button>
          </>
        }
      />
      {error ? <p className="mb-4 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">{error}</p> : null}
      <div className="grid gap-4 xl:grid-cols-[360px_1fr]">
        <div className="space-y-3">
          {jobs.length === 0 ? (
            <Card className="bg-white/86">
              <CardHeader>
                <CardTitle>还没有任务</CardTitle>
                <CardDescription>点击“创建 demo 任务”后会从真实 API 读取后台任务。</CardDescription>
              </CardHeader>
            </Card>
          ) : null}
          {jobs.map((job) => (
            <Card key={job.id} className={`cursor-pointer bg-white/86 ${job.id === activeJob?.id ? "ring-2 ring-primary" : ""}`} onClick={() => setActiveJobId(job.id)}>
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
            <CardTitle>{activeJob ? `${activeJob.title} 事件流` : "事件流"}</CardTitle>
            <CardDescription>
              {activeJob ? `已接入 GET /api/tasks/${activeJob.id}/events 的 SSE 增量事件。` : "选择任务后查看实时事件。"}
            </CardDescription>
          </CardHeader>
          <CardContent>
            {taskEvents.error ? <p className="mb-3 text-sm text-destructive">{taskEvents.error}</p> : null}
            <TaskEventList events={taskEvents.events} />
          </CardContent>
        </Card>
      </div>
    </>
  );
}
