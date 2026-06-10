"use client";

import * as React from "react";
import Link from "next/link";
import { RefreshCcw } from "lucide-react";
import { Button } from "@/components/common/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/common/card";
import { PageHeader } from "@/components/layout/page-header";
import { apiClient } from "@/lib/api/client";
import { endpoints } from "@/lib/api/endpoints";
import type { PromptTemplateSummary } from "@/lib/api/types";

export default function PromptsPage() {
  const [prompts, setPrompts] = React.useState<PromptTemplateSummary[]>([]);
  const [error, setError] = React.useState<string | null>(null);
  const [loading, setLoading] = React.useState(false);

  const refresh = React.useCallback(async () => {
    setLoading(true);
    try {
      const data = await apiClient.get<PromptTemplateSummary[]>(endpoints.prompts);
      setPrompts(data);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "读取 Prompt 列表失败");
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void refresh();
  }, [refresh]);

  const syncBuiltins = async () => {
    try {
      await apiClient.post(`${endpoints.prompts}/sync-builtins`);
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "同步内置 Prompt 失败");
    }
  };

  return (
    <>
      <PageHeader
        title="提示词"
        description="内置模板、用户覆盖模板、变量预览和版本测试入口。"
        actions={
          <>
            <Button variant="secondary" size="sm" onClick={refresh} disabled={loading}>
              <RefreshCcw className="mr-2 h-4 w-4" />
              刷新
            </Button>
            <Button size="sm" onClick={syncBuiltins}>同步内置 Prompt</Button>
          </>
        }
      />
      {error ? <p className="mb-4 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">{error}</p> : null}
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {prompts.map((prompt) => (
          <Link key={prompt.id} href={`/prompts/${prompt.id}`}>
            <Card className="h-full bg-white/86 transition hover:ring-2 hover:ring-primary">
              <CardHeader>
                <CardTitle className="text-base">{prompt.name}</CardTitle>
                <CardDescription>{prompt.category} · {prompt.current_version ?? "无版本"}</CardDescription>
              </CardHeader>
              <CardContent className="space-y-3 text-sm text-muted-foreground">
                <p>{prompt.description ?? "暂无描述"}</p>
                <p>slug：{prompt.slug}</p>
                <p>{prompt.is_builtin ? "内置模板" : "自定义模板"}</p>
              </CardContent>
            </Card>
          </Link>
        ))}
        {prompts.length === 0 ? (
          <Card>
            <CardHeader>
              <CardTitle>暂无 Prompt</CardTitle>
              <CardDescription>点击“同步内置 Prompt”导入 Phase 3 首批模板。</CardDescription>
            </CardHeader>
          </Card>
        ) : null}
      </div>
    </>
  );
}
