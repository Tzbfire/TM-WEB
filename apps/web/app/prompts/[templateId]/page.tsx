"use client";

import * as React from "react";
import { Button } from "@/components/common/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/common/card";
import { PageHeader } from "@/components/layout/page-header";
import { apiClient } from "@/lib/api/client";
import { endpoints } from "@/lib/api/endpoints";
import type { PromptTemplateDetail, PromptTestRun } from "@/lib/api/types";

const DEV_USER_ID = process.env.NEXT_PUBLIC_DEV_USER_ID ?? "00000000-0000-0000-0000-000000000001";
const authHeaders = { "X-TM-User-Id": DEV_USER_ID };

export default function PromptDetailPage({ params }: { params: Promise<{ templateId: string }> }) {
  const resolvedParams = React.use(params);
  const [detail, setDetail] = React.useState<PromptTemplateDetail | null>(null);
  const [content, setContent] = React.useState("");
  const [version, setVersion] = React.useState("1.0.1");
  const [testRun, setTestRun] = React.useState<PromptTestRun | null>(null);
  const [error, setError] = React.useState<string | null>(null);

  const refresh = React.useCallback(async () => {
    try {
      const data = await apiClient.get<PromptTemplateDetail>(endpoints.prompt(resolvedParams.templateId));
      setDetail(data);
      setContent(data.current_version_content ?? "");
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "读取 Prompt 详情失败");
    }
  }, [resolvedParams.templateId]);

  React.useEffect(() => {
    void refresh();
  }, [refresh]);

  const saveVersion = async () => {
    try {
      await apiClient.post(`${endpoints.prompt(resolvedParams.templateId)}/versions`, {
        version,
        content,
        payload_json: { source: "web-editor" }
      });
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "保存 Prompt 版本失败");
    }
  };

  const runTest = async () => {
    try {
      const data = await apiClient.post<PromptTestRun, unknown>(
        `${endpoints.prompt(resolvedParams.templateId)}/test-runs`,
        { input_json: { sample: "Phase 3 Prompt 测试" } },
        { headers: authHeaders }
      );
      setTestRun(data);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "运行 Prompt 测试失败，请确认开发用户已存在");
    }
  };

  return (
    <>
      <PageHeader title={detail?.name ?? "提示词详情"} description={detail?.description ?? `模板 ${resolvedParams.templateId} 的版本、内容和测试入口。`} />
      {error ? <p className="mb-4 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">{error}</p> : null}
      <div className="grid gap-4 xl:grid-cols-[1fr_360px]">
        <Card>
          <CardHeader>
            <CardTitle>模板编辑器</CardTitle>
            <CardDescription>{detail ? `${detail.category} · 当前版本 ${detail.current_version ?? "无"}` : "读取中"}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <textarea className="min-h-96 w-full rounded-md border border-border bg-white p-4 text-sm" value={content} onChange={(event) => setContent(event.target.value)} />
            <div className="flex flex-wrap items-center gap-3">
              <input className="rounded-md border border-border px-3 py-2 text-sm" value={version} onChange={(event) => setVersion(event.target.value)} />
              <Button onClick={saveVersion}>保存为新版本</Button>
              <Button variant="secondary" onClick={runTest}>运行 fake 测试</Button>
            </div>
          </CardContent>
        </Card>
        <div className="space-y-4">
          <Card>
            <CardHeader><CardTitle>版本记录</CardTitle></CardHeader>
            <CardContent className="space-y-2 text-sm text-muted-foreground">
              {detail?.versions.map((item) => <p key={item.id}>{item.version} · {new Date(item.created_at).toLocaleString("zh-CN")}</p>)}
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle>最近测试输出</CardTitle></CardHeader>
            <CardContent className="whitespace-pre-wrap text-sm text-muted-foreground">
              {testRun?.result?.output_text ?? "尚未运行测试"}
            </CardContent>
          </Card>
        </div>
      </div>
    </>
  );
}
