"use client";

import * as React from "react";
import Link from "next/link";
import { RefreshCcw } from "lucide-react";
import { Button } from "@/components/common/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/common/card";
import { PageHeader } from "@/components/layout/page-header";
import { apiClient } from "@/lib/api/client";
import { endpoints } from "@/lib/api/endpoints";
import type { IndexItem, TaskRead } from "@/lib/api/types";

export default function PackagePage({ params }: { params: Promise<{ projectId: string }> }) {
  const { projectId } = React.use(params);
  const [items, setItems] = React.useState<IndexItem[]>([]);
  const [lastTask, setLastTask] = React.useState<TaskRead | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [loading, setLoading] = React.useState(false);
  const [rebuilding, setRebuilding] = React.useState(false);

  const refresh = React.useCallback(async () => {
    setLoading(true);
    try {
      const data = await apiClient.get<IndexItem[]>(endpoints.indexItems(projectId));
      setItems(data);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "读取索引项失败");
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  React.useEffect(() => {
    void refresh();
  }, [refresh]);

  const rebuildIndex = async () => {
    setRebuilding(true);
    try {
      const task = await apiClient.post<TaskRead>(endpoints.indexRebuild(projectId), {});
      setLastTask(task);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "创建索引重建任务失败");
    } finally {
      setRebuilding(false);
    }
  };

  return (
    <>
      <PageHeader
        title="打包"
        description="重建项目索引，查看章节 metadata 形成的可检索索引项。"
        actions={
          <div className="flex gap-2">
            <Button variant="secondary" size="sm" onClick={refresh} disabled={loading}>
              <RefreshCcw className="mr-2 h-4 w-4" />
              刷新
            </Button>
            <Button size="sm" onClick={rebuildIndex} disabled={rebuilding}>
              重建索引
            </Button>
          </div>
        }
      />
      {error ? <p className="mb-4 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">{error}</p> : null}
      {lastTask ? (
        <Card className="mb-4 bg-white/86">
          <CardHeader>
            <CardTitle>索引重建任务：{lastTask.title}</CardTitle>
            <CardDescription>{lastTask.job_type} · {lastTask.status} · {lastTask.percent}%</CardDescription>
          </CardHeader>
          <CardContent className="text-sm text-muted-foreground">
            <Link className="text-primary underline" href="/tasks">前往任务中心查看进度</Link>
          </CardContent>
        </Card>
      ) : null}
      <Card>
        <CardHeader>
          <CardTitle>索引项</CardTitle>
          <CardDescription>首版保存 storage_key、content_hash 和来源 metadata，不保存正文。</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3 text-sm text-muted-foreground">
          {items.map((item) => (
            <div key={item.id} className="rounded-md border border-border p-3">
              <p className="font-medium text-foreground">{item.title}</p>
              <p>{item.source_type}{item.source_id ? ` · ${item.source_id}` : ""}</p>
              <p className="break-all">storage_key：{item.storage_key ?? "未写入"}</p>
              <p className="break-all">content_hash：{item.content_hash ?? "未写入"}</p>
            </div>
          ))}
          {items.length === 0 ? <p>暂无索引项。点击“重建索引”创建后台任务。</p> : null}
        </CardContent>
      </Card>
    </>
  );
}
