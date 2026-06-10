"use client";

import * as React from "react";
import { RefreshCcw } from "lucide-react";
import { Button } from "@/components/common/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/common/card";
import { PageHeader } from "@/components/layout/page-header";
import { apiClient } from "@/lib/api/client";
import { endpoints } from "@/lib/api/endpoints";
import type { ValidationResult } from "@/lib/api/types";

function resultClassName(result: ValidationResult) {
  if (result.status === "failed" || result.severity === "error") {
    return "border-destructive/40 bg-destructive/10";
  }
  if (result.severity === "warning") {
    return "border-amber-300 bg-amber-50";
  }
  return "border-border bg-white/80";
}

export default function ValidationPage({ params }: { params: Promise<{ projectId: string }> }) {
  const { projectId } = React.use(params);
  const [results, setResults] = React.useState<ValidationResult[]>([]);
  const [error, setError] = React.useState<string | null>(null);
  const [loading, setLoading] = React.useState(false);

  const refresh = React.useCallback(async () => {
    setLoading(true);
    try {
      const data = await apiClient.get<ValidationResult[]>(endpoints.validationResults(projectId));
      setResults(data);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "读取校验结果失败");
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
        title="校验"
        description="查看 GenerationGate、上下文预算和一致性校验结果。"
        actions={
          <Button variant="secondary" size="sm" onClick={refresh} disabled={loading}>
            <RefreshCcw className="mr-2 h-4 w-4" />
            刷新
          </Button>
        }
      />
      {error ? <p className="mb-4 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">{error}</p> : null}
      <Card>
        <CardHeader>
          <CardTitle>校验结果</CardTitle>
          <CardDescription>失败项会阻止生成任务进入 Celery。</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3 text-sm text-muted-foreground">
          {results.map((result) => (
            <div key={result.id} className={`rounded-md border p-3 ${resultClassName(result)}`}>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="font-medium text-foreground">{result.check_type}</p>
                <span className="rounded-full border border-border bg-card px-2 py-1 text-xs">
                  {result.status} · {result.severity}
                </span>
              </div>
              <p className="mt-2 text-foreground">{result.message}</p>
              <p>{result.target_type}{result.target_id ? ` · ${result.target_id}` : ""}</p>
              <p>{new Date(result.created_at).toLocaleString()}</p>
            </div>
          ))}
          {results.length === 0 ? <p>暂无校验结果。发起生成任务或门控检查后会写入记录。</p> : null}
        </CardContent>
      </Card>
    </>
  );
}
