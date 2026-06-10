"use client";

import * as React from "react";
import Link from "next/link";
import { RefreshCcw } from "lucide-react";
import { Button } from "@/components/common/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/common/card";
import { PageHeader } from "@/components/layout/page-header";
import { apiClient } from "@/lib/api/client";
import { endpoints } from "@/lib/api/endpoints";
import type { ChapterSummary } from "@/lib/api/types";

export default function ChaptersPage({ params }: { params: Promise<{ projectId: string }> }) {
  const { projectId } = React.use(params);
  const [chapters, setChapters] = React.useState<ChapterSummary[]>([]);
  const [error, setError] = React.useState<string | null>(null);
  const [loading, setLoading] = React.useState(false);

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

  React.useEffect(() => {
    void refresh();
  }, [refresh]);

  return (
    <>
      <PageHeader
        title="章节"
        description="章节 metadata、storage_key、content_hash 和版本历史入口。"
        actions={
          <Button variant="secondary" size="sm" onClick={refresh} disabled={loading}>
            <RefreshCcw className="mr-2 h-4 w-4" />
            刷新
          </Button>
        }
      />
      {error ? <p className="mb-4 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">{error}</p> : null}
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {chapters.map((chapter) => (
          <Link key={chapter.id} href={`/projects/${projectId}/chapters/${chapter.id}`}>
            <Card className="h-full bg-white/86 transition hover:ring-2 hover:ring-primary">
              <CardHeader>
                <CardTitle className="text-base">第 {chapter.chapter_index} 章：{chapter.title}</CardTitle>
                <CardDescription>{chapter.status} · {chapter.storage_key ?? "未写入 storage_key"}</CardDescription>
              </CardHeader>
              <CardContent className="space-y-2 text-sm text-muted-foreground">
                <p>content_hash：{chapter.content_hash ?? "无"}</p>
                <p>正文从对象存储 key 加载，API 不返回普通正文。</p>
              </CardContent>
            </Card>
          </Link>
        ))}
        {chapters.length === 0 ? (
          <Card>
            <CardHeader>
              <CardTitle>暂无章节</CardTitle>
              <CardDescription>请先在生成工作台创建章节生成任务。</CardDescription>
            </CardHeader>
          </Card>
        ) : null}
      </div>
    </>
  );
}
