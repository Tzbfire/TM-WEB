"use client";

import * as React from "react";
import { RefreshCcw } from "lucide-react";
import { Button } from "@/components/common/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/common/card";
import { PageHeader } from "@/components/layout/page-header";
import { apiClient } from "@/lib/api/client";
import type { PromptTestRun } from "@/lib/api/types";

const DEV_USER_ID = process.env.NEXT_PUBLIC_DEV_USER_ID ?? "00000000-0000-0000-0000-000000000001";
const authHeaders = { "X-TM-User-Id": DEV_USER_ID };

export default function PromptTestsPage() {
  const [runs, setRuns] = React.useState<PromptTestRun[]>([]);
  const [error, setError] = React.useState<string | null>(null);

  const refresh = React.useCallback(async () => {
    try {
      const data = await apiClient.get<PromptTestRun[]>("/api/prompt-tests", { headers: authHeaders });
      setRuns(data);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "读取 Prompt 测试失败");
    }
  }, []);

  React.useEffect(() => {
    void refresh();
  }, [refresh]);

  return (
    <>
      <PageHeader
        title="Prompt 测试"
        description="Prompt 版本测试、多模型对比、评分和实际输出记录。"
        actions={<Button variant="secondary" size="sm" onClick={refresh}><RefreshCcw className="mr-2 h-4 w-4" />刷新</Button>}
      />
      {error ? <p className="mb-4 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">{error}</p> : null}
      <div className="space-y-4">
        {runs.map((run) => (
          <Card key={run.id}>
            <CardHeader>
              <CardTitle className="text-base">{run.status} · {run.duration_ms ?? 0}ms</CardTitle>
              <CardDescription>tokens：{run.result?.total_tokens ?? 0} · {new Date(run.created_at).toLocaleString("zh-CN")}</CardDescription>
            </CardHeader>
            <CardContent className="whitespace-pre-wrap text-sm text-muted-foreground">{run.result?.output_text ?? run.error_message ?? "无输出"}</CardContent>
          </Card>
        ))}
        {runs.length === 0 ? (
          <Card>
            <CardHeader><CardTitle>暂无测试记录</CardTitle></CardHeader>
            <CardContent className="text-sm text-muted-foreground">在 Prompt 详情页运行一次 fake 测试后会出现在这里。</CardContent>
          </Card>
        ) : null}
      </div>
    </>
  );
}
