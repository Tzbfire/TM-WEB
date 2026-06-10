"use client";

import * as React from "react";
import Link from "next/link";
import { RefreshCcw } from "lucide-react";
import { Button } from "@/components/common/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/common/card";
import { PageHeader } from "@/components/layout/page-header";
import { apiClient } from "@/lib/api/client";
import { endpoints } from "@/lib/api/endpoints";
import type { ChapterGenerateRequest, ChapterSummary, TaskRead } from "@/lib/api/types";

export default function ChaptersPage({ params }: { params: Promise<{ projectId: string }> }) {
  const { projectId } = React.use(params);
  const [chapters, setChapters] = React.useState<ChapterSummary[]>([]);
  const [error, setError] = React.useState<string | null>(null);
  const [loading, setLoading] = React.useState(false);
  const [generatingId, setGeneratingId] = React.useState<string | null>(null);
  const [createdTask, setCreatedTask] = React.useState<TaskRead | null>(null);

  const refresh = React.useCallback(async () => {
    setLoading(true);
    try {
      const data = await apiClient.get<ChapterSummary[]>(endpoints.chapters(projectId));
      setChapters(data);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "读取章节列表失败");
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  const createGenerateTask = React.useCallback(
    async (chapter: ChapterSummary) => {
      setGeneratingId(chapter.id);
      try {
        const body: ChapterGenerateRequest = {
          title: `生成正文：${chapter.title}`,
          chapter_plan_id: chapter.chapter_plan_id ?? null,
          auto_rewrite: false,
          input_json: { source: "chapters-page" }
        };
        const task = await apiClient.post<TaskRead, ChapterGenerateRequest>(
          endpoints.chapterGenerate(projectId, chapter.id),
          body
        );
        setCreatedTask(task);
        setError(null);
      } catch (err) {
        setError(err instanceof Error ? err.message : "创建正文生成任务失败");
      } finally {
        setGeneratingId(null);
      }
    },
    [projectId]
  );

  React.useEffect(() => {
    void refresh();
  }, [refresh]);

  return (
    <>
      <PageHeader
        title="章节"
        description="章节正文生产入口，展示 storage_key、content_hash，并可进入详情执行 AutoRewrite 与版本恢复。"
        actions={
          <Button variant="secondary" size="sm" onClick={refresh} disabled={loading}>
            <RefreshCcw className="mr-2 h-4 w-4" />
            刷新
          </Button>
        }
      />
      {error ? <p className="mb-4 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">{error}</p> : null}
      {createdTask ? (
        <Card className="mb-4 bg-primary/5">
          <CardContent className="flex flex-wrap items-center justify-between gap-3 py-4 text-sm">
            <span>已创建任务：{createdTask.title} · {createdTask.status}</span>
            <Link className="text-primary hover:underline" href="/tasks">前往任务中心查看 SSE chunk</Link>
          </CardContent>
        </Card>
      ) : null}
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {chapters.map((chapter) => (
          <Card key={chapter.id} className="h-full bg-white/86">
            <CardHeader>
              <CardTitle className="text-base">第 {chapter.chapter_index} 章：{chapter.title}</CardTitle>
              <CardDescription>{chapter.status} · {chapter.storage_key ?? "未写入 storage_key"}</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-sm text-muted-foreground">
              <p>content_hash：{chapter.content_hash ?? "无"}</p>
              <p>正文从对象存储 key 加载，API 不返回普通 content / body 字段。</p>
              <div className="flex flex-wrap gap-2">
                <Button
                  variant="primary"
                  size="sm"
                  onClick={() => void createGenerateTask(chapter)}
                  disabled={generatingId === chapter.id}
                >
                  {generatingId === chapter.id ? "创建中" : "生成正文"}
                </Button>
                <Link href={`/projects/${projectId}/chapters/${chapter.id}`}>
                  <Button variant="secondary" size="sm">编辑与版本</Button>
                </Link>
              </div>
            </CardContent>
          </Card>
        ))}
        {chapters.length === 0 ? (
          <Card>
            <CardHeader>
              <CardTitle>暂无章节</CardTitle>
              <CardDescription>请先在生成工作台创建章节 metadata，再从本页发起正文生成。</CardDescription>
            </CardHeader>
          </Card>
        ) : null}
      </div>
    </>
  );
}
