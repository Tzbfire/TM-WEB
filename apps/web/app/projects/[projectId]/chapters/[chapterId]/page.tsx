"use client";

import * as React from "react";
import { RefreshCcw } from "lucide-react";
import { Button } from "@/components/common/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/common/card";
import { PageHeader } from "@/components/layout/page-header";
import { apiClient } from "@/lib/api/client";
import { endpoints } from "@/lib/api/endpoints";
import type { ChapterDetail } from "@/lib/api/types";

export default function ChapterEditorPage({ params }: { params: Promise<{ projectId: string; chapterId: string }> }) {
  const { projectId, chapterId } = React.use(params);
  const [chapter, setChapter] = React.useState<ChapterDetail | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [loading, setLoading] = React.useState(false);

  const refresh = React.useCallback(async () => {
    setLoading(true);
    try {
      const data = await apiClient.get<ChapterDetail>(endpoints.chapter(projectId, chapterId));
      setChapter(data);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "读取章节详情失败");
    } finally {
      setLoading(false);
    }
  }, [chapterId, projectId]);

  React.useEffect(() => {
    void refresh();
  }, [refresh]);

  return (
    <>
      <PageHeader
        title={chapter ? `第 ${chapter.chapter_index} 章：${chapter.title}` : `章节 ${chapterId}`}
        description="Phase 4 只展示 metadata 与版本历史；正文后续从对象存储 storage_key 加载。"
        actions={
          <Button variant="secondary" size="sm" onClick={refresh} disabled={loading}>
            <RefreshCcw className="mr-2 h-4 w-4" />
            刷新
          </Button>
        }
      />
      {error ? <p className="mb-4 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">{error}</p> : null}
      {chapter ? (
        <div className="grid gap-4 lg:grid-cols-[1fr_320px]">
          <Card className="bg-white/86">
            <CardHeader>
              <CardTitle>章节 metadata</CardTitle>
              <CardDescription>{chapter.status} · {chapter.storage_key ?? "未写入 storage_key"}</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2 text-sm text-muted-foreground">
              <p>content_hash：{chapter.content_hash ?? "无"}</p>
              <p>chapter_plan_id：{chapter.chapter_plan_id ?? "无"}</p>
              <p>API 响应不包含 content / body 字段，正文由 storage_key 指向对象存储。</p>
            </CardContent>
          </Card>
          <Card className="bg-white/86">
            <CardHeader>
              <CardTitle>版本历史</CardTitle>
              <CardDescription>{chapter.versions.length} 个版本</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-sm text-muted-foreground">
              {chapter.versions.map((version) => (
                <div key={version.id} className="rounded-md border border-border p-3">
                  <p className="font-medium text-foreground">v{version.version_number}</p>
                  <p>{version.storage_key ?? "未写入 storage_key"}</p>
                  <p>{version.content_hash ?? "无 content_hash"}</p>
                </div>
              ))}
              {chapter.versions.length === 0 ? <p>暂无版本</p> : null}
            </CardContent>
          </Card>
        </div>
      ) : null}
    </>
  );
}
