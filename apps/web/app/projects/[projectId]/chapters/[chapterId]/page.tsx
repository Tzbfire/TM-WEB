"use client";

import * as React from "react";
import Link from "next/link";
import { RefreshCcw } from "lucide-react";
import { Button } from "@/components/common/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/common/card";
import { PageHeader } from "@/components/layout/page-header";
import { apiClient } from "@/lib/api/client";
import { endpoints } from "@/lib/api/endpoints";
import type {
  ChapterDetail,
  ChapterGenerateRequest,
  ChapterRewriteRequest,
  ChapterVersion,
  TaskRead
} from "@/lib/api/types";

const REWRITE_TYPES = ["polish", "dialogue", "scene", "emotion", "pace", "concise", "fix_validation"];

function readString(payload: Record<string, unknown>, key: string) {
  const value = payload[key];
  return typeof value === "string" ? value : null;
}

function readUsage(payload: Record<string, unknown>) {
  const usage = payload.usage;
  if (!usage || typeof usage !== "object") {
    return null;
  }
  return usage as Record<string, unknown>;
}

function readDiff(payload: Record<string, unknown>) {
  const diff = payload.diff;
  if (!diff || typeof diff !== "object") {
    return null;
  }
  return diff as Record<string, unknown>;
}

export default function ChapterEditorPage({ params }: { params: Promise<{ projectId: string; chapterId: string }> }) {
  const { projectId, chapterId } = React.use(params);
  const [chapter, setChapter] = React.useState<ChapterDetail | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [loading, setLoading] = React.useState(false);
  const [submitting, setSubmitting] = React.useState<string | null>(null);
  const [autoRewrite, setAutoRewrite] = React.useState(false);
  const [rewriteType, setRewriteType] = React.useState("polish");
  const [sourceVersionId, setSourceVersionId] = React.useState<string | null>(null);
  const [createdTask, setCreatedTask] = React.useState<TaskRead | null>(null);

  const refresh = React.useCallback(async () => {
    setLoading(true);
    try {
      const data = await apiClient.get<ChapterDetail>(endpoints.chapter(projectId, chapterId));
      setChapter(data);
      setSourceVersionId((current) => current ?? data.versions.at(0)?.id ?? null);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "读取章节详情失败");
    } finally {
      setLoading(false);
    }
  }, [chapterId, projectId]);

  const createGenerateTask = React.useCallback(async () => {
    if (!chapter) {
      return;
    }
    setSubmitting("generate");
    try {
      const body: ChapterGenerateRequest = {
        title: `生成正文：${chapter.title}`,
        chapter_plan_id: chapter.chapter_plan_id ?? null,
        auto_rewrite: autoRewrite,
        input_json: { source: "chapter-detail" }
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
      setSubmitting(null);
    }
  }, [autoRewrite, chapter, projectId]);

  const createRewriteTask = React.useCallback(async () => {
    if (!chapter) {
      return;
    }
    setSubmitting("rewrite");
    try {
      const body: ChapterRewriteRequest = {
        source_version_id: sourceVersionId,
        rewrite_type: rewriteType,
        input_json: { source: "chapter-detail" }
      };
      const task = await apiClient.post<TaskRead, ChapterRewriteRequest>(
        endpoints.chapterRewrite(projectId, chapter.id),
        body
      );
      setCreatedTask(task);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "创建 AutoRewrite 任务失败");
    } finally {
      setSubmitting(null);
    }
  }, [chapter, projectId, rewriteType, sourceVersionId]);

  const restoreVersion = React.useCallback(
    async (version: ChapterVersion) => {
      if (!chapter) {
        return;
      }
      setSubmitting(version.id);
      try {
        const data = await apiClient.post<ChapterDetail>(
          endpoints.chapterVersionRestore(projectId, chapter.id, version.id)
        );
        setChapter(data);
        setError(null);
      } catch (err) {
        setError(err instanceof Error ? err.message : "恢复章节版本失败");
      } finally {
        setSubmitting(null);
      }
    },
    [chapter, projectId]
  );

  React.useEffect(() => {
    void refresh();
  }, [refresh]);

  const payload = chapter?.payload_json ?? {};
  const usage = readUsage(payload);
  const diff = readDiff(payload);
  const preview = readString(payload, "preview");

  return (
    <>
      <PageHeader
        title={chapter ? `第 ${chapter.chapter_index} 章：${chapter.title}` : `章节 ${chapterId}`}
        description="Phase 6 章节正文生成、AutoRewrite、版本恢复与对象存储 metadata。"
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
      {chapter ? (
        <div className="grid gap-4 lg:grid-cols-[1fr_340px]">
          <div className="space-y-4">
            <Card className="bg-white/86">
              <CardHeader>
                <CardTitle>正文生产</CardTitle>
                <CardDescription>{chapter.status} · {chapter.storage_key ?? "未写入 storage_key"}</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4 text-sm text-muted-foreground">
                <div className="space-y-2">
                  <p>content_hash：{chapter.content_hash ?? "无"}</p>
                  <p>chapter_plan_id：{chapter.chapter_plan_id ?? "无"}</p>
                  <p>API 响应不包含普通 content / body 字段，正文由 storage_key 指向对象存储。</p>
                </div>
                <label className="flex items-center gap-2 text-foreground">
                  <input
                    type="checkbox"
                    checked={autoRewrite}
                    onChange={(event) => setAutoRewrite(event.target.checked)}
                  />
                  生成完成后自动进入 polish metadata
                </label>
                <Button variant="primary" size="sm" onClick={() => void createGenerateTask()} disabled={submitting === "generate"}>
                  {submitting === "generate" ? "创建中" : "生成正文"}
                </Button>
              </CardContent>
            </Card>

            <Card className="bg-white/86">
              <CardHeader>
                <CardTitle>AutoRewrite</CardTitle>
                <CardDescription>基于指定章节版本创建 Celery 改写任务。</CardDescription>
              </CardHeader>
              <CardContent className="space-y-3 text-sm text-muted-foreground">
                <label className="block space-y-1">
                  <span className="text-foreground">源版本</span>
                  <select
                    className="w-full rounded-md border border-border bg-white px-3 py-2"
                    value={sourceVersionId ?? ""}
                    onChange={(event) => setSourceVersionId(event.target.value || null)}
                  >
                    <option value="">最新版本</option>
                    {chapter.versions.map((version) => (
                      <option key={version.id} value={version.id}>v{version.version_number}</option>
                    ))}
                  </select>
                </label>
                <label className="block space-y-1">
                  <span className="text-foreground">改写类型</span>
                  <select
                    className="w-full rounded-md border border-border bg-white px-3 py-2"
                    value={rewriteType}
                    onChange={(event) => setRewriteType(event.target.value)}
                  >
                    {REWRITE_TYPES.map((type) => (
                      <option key={type} value={type}>{type}</option>
                    ))}
                  </select>
                </label>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => void createRewriteTask()}
                  disabled={submitting === "rewrite" || chapter.versions.length === 0}
                >
                  {submitting === "rewrite" ? "创建中" : "创建 AutoRewrite"}
                </Button>
                {chapter.versions.length === 0 ? <p>暂无可改写版本，请先生成正文。</p> : null}
              </CardContent>
            </Card>

            <Card className="bg-white/86">
              <CardHeader>
                <CardTitle>当前版本 metadata</CardTitle>
                <CardDescription>展示 preview、usage 和 diff 摘要，不展示完整正文。</CardDescription>
              </CardHeader>
              <CardContent className="space-y-3 text-sm text-muted-foreground">
                <p>preview：{preview ?? "暂无 preview"}</p>
                <p>usage：{usage ? JSON.stringify(usage) : "暂无 usage"}</p>
                <p>diff：{diff ? JSON.stringify(diff) : "暂无 diff"}</p>
              </CardContent>
            </Card>
          </div>

          <Card className="bg-white/86">
            <CardHeader>
              <CardTitle>版本历史</CardTitle>
              <CardDescription>{chapter.versions.length} 个版本</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-sm text-muted-foreground">
              {chapter.versions.map((version) => (
                <div key={version.id} className="space-y-2 rounded-md border border-border p-3">
                  <p className="font-medium text-foreground">v{version.version_number}</p>
                  <p>{version.storage_key ?? "未写入 storage_key"}</p>
                  <p>{version.content_hash ?? "无 content_hash"}</p>
                  <p>{readString(version.payload_json, "summary") ?? "无摘要"}</p>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => void restoreVersion(version)}
                    disabled={submitting === version.id}
                  >
                    {submitting === version.id ? "恢复中" : "恢复此版本"}
                  </Button>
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
