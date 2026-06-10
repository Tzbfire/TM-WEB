"use client";

import * as React from "react";
import { RefreshCcw } from "lucide-react";
import { Button } from "@/components/common/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/common/card";
import { PageHeader } from "@/components/layout/page-header";
import { apiClient } from "@/lib/api/client";
import { endpoints } from "@/lib/api/endpoints";
import type { UsageSummary } from "@/lib/api/types";

const DEV_USER_ID = process.env.NEXT_PUBLIC_DEV_USER_ID ?? "00000000-0000-0000-0000-000000000001";
const authHeaders = { "X-TM-User-Id": DEV_USER_ID };

export default function UsagePage() {
  const [summary, setSummary] = React.useState<UsageSummary | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [loading, setLoading] = React.useState(false);

  const refresh = React.useCallback(async () => {
    setLoading(true);
    try {
      const data = await apiClient.get<UsageSummary>(endpoints.usage, { headers: authHeaders });
      setSummary(data);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "读取用量失败");
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void refresh();
  }, [refresh]);

  return (
    <>
      <PageHeader
        title="用量"
        description="Token、费用、Provider 调用和用户额度统计。"
        actions={<Button variant="secondary" size="sm" onClick={refresh} disabled={loading}><RefreshCcw className="mr-2 h-4 w-4" />刷新</Button>}
      />
      {error ? <p className="mb-4 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">{error}</p> : null}
      <div className="grid gap-4 md:grid-cols-4">
        <Card><CardHeader><CardTitle className="text-base">Prompt tokens</CardTitle></CardHeader><CardContent className="text-2xl font-semibold">{summary?.total_prompt_tokens ?? 0}</CardContent></Card>
        <Card><CardHeader><CardTitle className="text-base">Completion tokens</CardTitle></CardHeader><CardContent className="text-2xl font-semibold">{summary?.total_completion_tokens ?? 0}</CardContent></Card>
        <Card><CardHeader><CardTitle className="text-base">Total tokens</CardTitle></CardHeader><CardContent className="text-2xl font-semibold">{summary?.total_tokens ?? 0}</CardContent></Card>
        <Card><CardHeader><CardTitle className="text-base">Duration</CardTitle></CardHeader><CardContent className="text-2xl font-semibold">{summary?.total_duration_ms ?? 0}ms</CardContent></Card>
      </div>
      <div className="mt-4 space-y-3">
        {summary?.records.map((record) => (
          <Card key={record.id}>
            <CardHeader>
              <CardTitle className="text-base">{record.purpose} · {record.status}</CardTitle>
              <CardDescription>{new Date(record.created_at).toLocaleString("zh-CN")} · {record.duration_ms}ms</CardDescription>
            </CardHeader>
            <CardContent className="grid gap-2 text-sm text-muted-foreground md:grid-cols-3">
              <p>Prompt：{record.prompt_tokens}</p>
              <p>Completion：{record.completion_tokens}</p>
              <p>Total：{record.total_tokens}</p>
            </CardContent>
          </Card>
        ))}
        {summary && summary.records.length === 0 ? (
          <Card>
            <CardHeader><CardTitle>暂无用量记录</CardTitle></CardHeader>
            <CardContent className="text-sm text-muted-foreground">运行一次 Prompt 测试后会写入 usage_records。</CardContent>
          </Card>
        ) : null}
      </div>
    </>
  );
}
