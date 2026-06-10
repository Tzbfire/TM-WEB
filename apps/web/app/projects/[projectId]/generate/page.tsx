"use client";

import * as React from "react";
import Link from "next/link";
import { RefreshCcw } from "lucide-react";
import { Button } from "@/components/common/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/common/card";
import { PageHeader } from "@/components/layout/page-header";
import { apiClient } from "@/lib/api/client";
import { endpoints } from "@/lib/api/endpoints";
import type { GenerateArtifact, TaskRead } from "@/lib/api/types";

const artifactTypes = [
  { type: "outlines", label: "大纲", input: {} },
  { type: "volumes", label: "分卷设计", input: { volume_index: 1 } },
  { type: "chapter-plans", label: "章节规划", input: { chapter_index: 1 } },
  { type: "blueprints", label: "蓝图", input: { blueprint_type: "short" } },
  { type: "chapters", label: "章节生成", input: { chapter_index: 1 } }
];

export default function GeneratePage({ params }: { params: Promise<{ projectId: string }> }) {
  const { projectId } = React.use(params);
  const [artifacts, setArtifacts] = React.useState<Record<string, GenerateArtifact[]>>({});
  const [lastTask, setLastTask] = React.useState<TaskRead | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [loading, setLoading] = React.useState(false);

  const refresh = React.useCallback(async () => {
    setLoading(true);
    try {
      const entries = await Promise.all(
        artifactTypes
          .filter((artifactType) => artifactType.type !== "chapters")
          .map(async (artifactType) => [
            artifactType.type,
            await apiClient.get<GenerateArtifact[]>(endpoints.generateArtifacts(projectId, artifactType.type))
          ] as const)
      );
      setArtifacts(Object.fromEntries(entries));
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "读取生成结果失败");
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  React.useEffect(() => {
    void refresh();
  }, [refresh]);

  const createTask = async (artifactType: (typeof artifactTypes)[number]) => {
    try {
      const task = await apiClient.post<TaskRead>(endpoints.generateTasks(projectId, artifactType.type), {
        title: `Web ${artifactType.label}`,
        input_json: artifactType.input
      });
      setLastTask(task);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "创建生成任务失败");
    }
  };

  return (
    <>
      <PageHeader
        title="生成工作台"
        description="发起大纲、分卷、章节规划、蓝图和章节生成；长任务进入 Celery 后台执行。"
        actions={
          <Button variant="secondary" size="sm" onClick={refresh} disabled={loading}>
            <RefreshCcw className="mr-2 h-4 w-4" />
            刷新结果
          </Button>
        }
      />
      {error ? <p className="mb-4 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">{error}</p> : null}
      {lastTask ? (
        <Card className="mb-4 bg-white/86">
          <CardHeader>
            <CardTitle>最近任务：{lastTask.title}</CardTitle>
            <CardDescription>{lastTask.job_type} · {lastTask.status} · {lastTask.percent}%</CardDescription>
          </CardHeader>
          <CardContent className="text-sm text-muted-foreground">
            <Link className="text-primary underline" href="/tasks">前往任务中心查看进度</Link>
          </CardContent>
        </Card>
      ) : null}
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {artifactTypes.map((artifactType) => (
          <Card key={artifactType.type} className="bg-white/86">
            <CardHeader>
              <CardTitle>{artifactType.label}</CardTitle>
              <CardDescription>{artifactType.type === "chapters" ? "生成章节 metadata 与版本" : "查看已生成 metadata"}</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-sm text-muted-foreground">
              <Button size="sm" onClick={() => createTask(artifactType)}>创建后台任务</Button>
              {artifactType.type === "chapters" ? (
                <Link className="block text-primary underline" href={`/projects/${projectId}/chapters`}>查看章节列表</Link>
              ) : (
                <div className="space-y-2">
                  {(artifacts[artifactType.type] ?? []).slice(0, 3).map((artifact) => (
                    <div key={artifact.id} className="rounded-md border border-border p-2">
                      <p className="font-medium text-foreground">{artifact.title}</p>
                      <p>{artifact.status} · {artifact.storage_key ?? "未写入 storage_key"}</p>
                    </div>
                  ))}
                  {(artifacts[artifactType.type] ?? []).length === 0 ? <p>暂无生成结果</p> : null}
                </div>
              )}
            </CardContent>
          </Card>
        ))}
      </div>
    </>
  );
}
