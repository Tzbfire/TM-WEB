import { Bot, CheckCircle2, ShieldCheck, Wrench } from "lucide-react";
import { Button } from "@/components/common/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/common/card";
import { PageHeader } from "@/components/layout/page-header";
import { TaskStatusBadge } from "@/components/tasks/task-status-badge";
import type { AgentEvent, AgentRunSummary } from "@/lib/api/types";

const runs: AgentRunSummary[] = [
  {
    id: "run-demo-writer",
    title: "小说创作者 Agent",
    mode: "writer",
    status: "running",
    updated_at: "2026-06-09T10:16:00.000Z"
  },
  {
    id: "run-demo-reviewer",
    title: "一致性校验 Agent",
    mode: "validator",
    status: "queued",
    updated_at: "2026-06-09T09:55:00.000Z"
  }
];

const events: AgentEvent[] = [
  {
    id: "agent-evt-1",
    run_id: "run-demo-writer",
    type: "message",
    payload: { role: "assistant", content: "已读取项目设定，准备生成章节蓝图。" },
    created_at: "2026-06-09T10:11:00.000Z"
  },
  {
    id: "agent-evt-2",
    run_id: "run-demo-writer",
    type: "tool_call",
    payload: { name: "DataLookupPlugin.query", preview_required: false, scope: "project" },
    created_at: "2026-06-09T10:12:00.000Z"
  },
  {
    id: "agent-evt-3",
    run_id: "run-demo-writer",
    type: "tool_call",
    payload: { name: "ContentEditPlugin.applyChanges", preview_required: true, status: "waiting_confirm" },
    created_at: "2026-06-09T10:14:00.000Z"
  }
];

export default function AgentPage() {
  return (
    <>
      <PageHeader
        title="Agent 控制台"
        description="服务端可恢复、可审计的 Agent run；工具写操作必须 preview/confirm 两阶段。"
        actions={<Button size="sm">新建 Agent Run</Button>}
      />
      <div className="grid gap-4 xl:grid-cols-[360px_1fr]">
        <div className="space-y-3">
          {runs.map((run) => (
            <Card key={run.id} className="bg-white/86">
              <CardHeader>
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <CardTitle className="flex items-center gap-2 text-base">
                      <Bot className="h-4 w-4 text-primary" />
                      {run.title}
                    </CardTitle>
                    <CardDescription>{run.mode}</CardDescription>
                  </div>
                  <TaskStatusBadge status={run.status} />
                </div>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">更新时间：{new Date(run.updated_at).toLocaleString("zh-CN")}</CardContent>
            </Card>
          ))}
        </div>
        <Card>
          <CardHeader>
            <CardTitle>运行事件与工具调用</CardTitle>
            <CardDescription>后续接入 `/api/agent/runs/:runId/events`，记录消息、tool call、tool result、usage 与错误。</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {events.map((event) => (
              <div key={event.id} className="rounded-md border border-border bg-white/80 p-3">
                <div className="flex items-center justify-between gap-3 text-xs text-muted-foreground">
                  <span className="flex items-center gap-2 rounded-full bg-muted px-2 py-0.5">
                    {event.type === "tool_call" ? <Wrench className="h-3.5 w-3.5" /> : <CheckCircle2 className="h-3.5 w-3.5" />}
                    {event.type}
                  </span>
                  <time>{new Date(event.created_at).toLocaleString("zh-CN")}</time>
                </div>
                <pre className="mt-2 whitespace-pre-wrap rounded-md bg-muted p-3 text-xs text-muted-foreground">{JSON.stringify(event.payload, null, 2)}</pre>
              </div>
            ))}
            <div className="rounded-md border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800">
              <ShieldCheck className="mr-2 inline h-4 w-4" />
              写入数据库、章节正文、文件覆盖和批量替换前，必须先展示 preview 并等待用户确认。
            </div>
          </CardContent>
        </Card>
      </div>
    </>
  );
}
