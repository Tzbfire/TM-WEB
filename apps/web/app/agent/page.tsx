"use client";

import { Bot, CheckCircle2, ShieldCheck, Wrench } from "lucide-react";
import * as React from "react";
import { Badge } from "@/components/common/badge";
import { Button } from "@/components/common/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/common/card";
import { PageHeader } from "@/components/layout/page-header";
import { cn } from "@/lib/utils";
import { apiClient } from "@/lib/api/client";
import { endpoints } from "@/lib/api/endpoints";
import type { AgentEvent, AgentRunCreate, AgentRunRead, AgentRunSummary, AgentStatus } from "@/lib/api/types";

const eventSourceBaseUrl = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

const agentStatusLabels: Record<AgentStatus, string> = {
  queued: "排队中",
  running: "运行中",
  waiting_confirm: "待确认",
  succeeded: "已完成",
  failed: "失败",
  cancelled: "已取消"
};

const agentStatusColors: Record<AgentStatus, string> = {
  queued: "bg-muted text-muted-foreground",
  running: "bg-blue-50 text-blue-700",
  waiting_confirm: "bg-amber-50 text-amber-700",
  succeeded: "bg-emerald-50 text-emerald-700",
  failed: "bg-red-50 text-red-700",
  cancelled: "bg-zinc-100 text-zinc-600"
};

function AgentStatusBadge({ status }: { status: AgentStatus }) {
  return <Badge className={cn("border-transparent", agentStatusColors[status])}>{agentStatusLabels[status]}</Badge>;
}

function formatJson(payload: unknown) {
  return JSON.stringify(payload, null, 2);
}

export default function AgentPage() {
  const [runs, setRuns] = React.useState<AgentRunSummary[]>([]);
  const [selectedRunId, setSelectedRunId] = React.useState<string | null>(null);
  const [selectedRun, setSelectedRun] = React.useState<AgentRunRead | null>(null);
  const [events, setEvents] = React.useState<AgentEvent[]>([]);
  const [projectId, setProjectId] = React.useState("");
  const [message, setMessage] = React.useState("");
  const [error, setError] = React.useState<string | null>(null);
  const [loading, setLoading] = React.useState(false);

  const loadRuns = React.useCallback(async () => {
    const data = await apiClient.get<AgentRunSummary[]>(endpoints.agentRuns);
    setRuns(data);
    setSelectedRunId((current) => current ?? data[0]?.id ?? null);
  }, []);

  const loadRun = React.useCallback(async (runId: string) => {
    const data = await apiClient.get<AgentRunRead>(endpoints.agentRun(runId));
    setSelectedRun(data);
    setEvents(data.events);
  }, []);

  React.useEffect(() => {
    loadRuns().catch((exc: Error) => setError(exc.message));
  }, [loadRuns]);

  React.useEffect(() => {
    if (!selectedRunId) {
      setSelectedRun(null);
      setEvents([]);
      return;
    }
    loadRun(selectedRunId).catch((exc: Error) => setError(exc.message));
    const source = new EventSource(`${eventSourceBaseUrl}${endpoints.agentRunEvents(selectedRunId)}`);
    source.onmessage = (event) => {
      const payload = JSON.parse(event.data) as AgentEvent;
      setEvents((current) => [...current.filter((item) => item.id !== payload.id), payload]);
    };
    source.onerror = () => source.close();
    return () => source.close();
  }, [loadRun, selectedRunId]);

  async function createRun() {
    if (!projectId.trim()) {
      setError("请先输入 project_id");
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const body: AgentRunCreate = {
        project_id: projectId.trim(),
        title: "Agent Run",
        mode: "writer",
        input_json: {}
      };
      const run = await apiClient.post<AgentRunRead, AgentRunCreate>(endpoints.agentRuns, body);
      await loadRuns();
      setSelectedRunId(run.id);
      setSelectedRun(run);
      setEvents(run.events);
    } catch (exc) {
      setError((exc as Error).message);
    } finally {
      setLoading(false);
    }
  }

  async function sendMessage() {
    if (!selectedRunId || !message.trim()) {
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const run = await apiClient.post<AgentRunRead>(endpoints.agentRunMessages(selectedRunId), {
        role: "user",
        content: message.trim(),
        payload_json: {}
      });
      setMessage("");
      setSelectedRun(run);
      setEvents(run.events);
      await loadRuns();
    } catch (exc) {
      setError((exc as Error).message);
    } finally {
      setLoading(false);
    }
  }

  async function decideToolCall(toolCallId: string, decision: "confirm" | "reject") {
    if (!selectedRunId) {
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const endpoint =
        decision === "confirm"
          ? endpoints.agentToolCallConfirm(selectedRunId, toolCallId)
          : endpoints.agentToolCallReject(selectedRunId, toolCallId);
      const run = await apiClient.post<AgentRunRead>(endpoint, { payload_json: {} });
      setSelectedRun(run);
      setEvents(run.events);
      await loadRuns();
    } catch (exc) {
      setError((exc as Error).message);
    } finally {
      setLoading(false);
    }
  }

  const waitingToolCalls = selectedRun?.tool_calls.filter((toolCall) => toolCall.status === "waiting_confirm") ?? [];

  return (
    <>
      <PageHeader
        title="Agent 控制台"
        description="服务端可恢复、可审计的 Agent run；工具写操作必须 preview/confirm 两阶段。"
        actions={<Button size="sm" onClick={createRun} disabled={loading}>新建 Agent Run</Button>}
      />
      <div className="mb-4 grid gap-3 rounded-lg border border-border bg-white/80 p-4 md:grid-cols-[1fr_auto]">
        <input
          className="rounded-md border border-border bg-white px-3 py-2 text-sm outline-none focus:border-primary"
          placeholder="输入 project_id 后创建 Agent run"
          value={projectId}
          onChange={(event) => setProjectId(event.target.value)}
        />
        <Button variant="secondary" onClick={loadRuns} disabled={loading}>刷新列表</Button>
      </div>
      {error ? <div className="mb-4 rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div> : null}
      <div className="grid gap-4 xl:grid-cols-[360px_1fr]">
        <div className="space-y-3">
          {runs.map((run) => (
            <button key={run.id} className="block w-full text-left" onClick={() => setSelectedRunId(run.id)}>
              <Card className={run.id === selectedRunId ? "border-primary bg-white" : "bg-white/86"}>
                <CardHeader>
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <CardTitle className="flex items-center gap-2 text-base">
                        <Bot className="h-4 w-4 text-primary" />
                        {run.title}
                      </CardTitle>
                      <CardDescription>{run.mode} · {run.phase} · {run.percent}%</CardDescription>
                    </div>
                    <AgentStatusBadge status={run.status} />
                  </div>
                </CardHeader>
                <CardContent className="text-xs text-muted-foreground">更新时间：{new Date(run.updated_at).toLocaleString("zh-CN")}</CardContent>
              </Card>
            </button>
          ))}
        </div>
        <Card>
          <CardHeader>
            <CardTitle>运行事件与工具调用</CardTitle>
            <CardDescription>订阅 `/api/agent/runs/:runId/events`，记录 message、tool call、tool result 与错误。</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="flex gap-2">
              <input
                className="min-w-0 flex-1 rounded-md border border-border bg-white px-3 py-2 text-sm outline-none focus:border-primary"
                placeholder={'发送消息；可粘贴 <tool_call name="design.create">{...}</tool_call>'}
                value={message}
                onChange={(event) => setMessage(event.target.value)}
              />
              <Button onClick={sendMessage} disabled={loading || !selectedRunId}>发送</Button>
            </div>
            {waitingToolCalls.map((toolCall) => (
              <div key={toolCall.id} className="rounded-md border border-amber-200 bg-amber-50 p-3">
                <div className="flex items-center justify-between gap-3">
                  <div className="text-sm font-medium text-amber-900">等待确认：{toolCall.tool_name}</div>
                  <div className="flex gap-2">
                    <Button size="sm" onClick={() => decideToolCall(toolCall.id, "confirm")} disabled={loading}>确认</Button>
                    <Button size="sm" variant="danger" onClick={() => decideToolCall(toolCall.id, "reject")} disabled={loading}>拒绝</Button>
                  </div>
                </div>
                <pre className="mt-2 whitespace-pre-wrap rounded-md bg-white/80 p-3 text-xs text-amber-900">{formatJson(toolCall.preview_json)}</pre>
              </div>
            ))}
            {events.map((event) => (
              <div key={event.id} className="rounded-md border border-border bg-white/80 p-3">
                <div className="flex items-center justify-between gap-3 text-xs text-muted-foreground">
                  <span className="flex items-center gap-2 rounded-full bg-muted px-2 py-0.5">
                    {event.type === "tool_call" || event.type === "tool_result" ? <Wrench className="h-3.5 w-3.5" /> : <CheckCircle2 className="h-3.5 w-3.5" />}
                    {event.type} · {event.phase} · {event.percent ?? 0}%
                  </span>
                  <time>{new Date(event.created_at).toLocaleString("zh-CN")}</time>
                </div>
                {event.message ? <p className="mt-2 text-sm text-foreground">{event.message}</p> : null}
                <pre className="mt-2 whitespace-pre-wrap rounded-md bg-muted p-3 text-xs text-muted-foreground">{formatJson(event.payload_json ?? event.payload)}</pre>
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
