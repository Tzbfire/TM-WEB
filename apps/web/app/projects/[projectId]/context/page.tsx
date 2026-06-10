"use client";

import * as React from "react";
import { RefreshCcw } from "lucide-react";
import { Button } from "@/components/common/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/common/card";
import { PageHeader } from "@/components/layout/page-header";
import { apiClient } from "@/lib/api/client";
import { endpoints } from "@/lib/api/endpoints";
import type { ContextPackage, FactSnapshot } from "@/lib/api/types";

export default function ContextPage({ params }: { params: Promise<{ projectId: string }> }) {
  const { projectId } = React.use(params);
  const [packages, setPackages] = React.useState<ContextPackage[]>([]);
  const [snapshots, setSnapshots] = React.useState<FactSnapshot[]>([]);
  const [error, setError] = React.useState<string | null>(null);
  const [loading, setLoading] = React.useState(false);
  const [creatingPackage, setCreatingPackage] = React.useState(false);
  const [creatingSnapshot, setCreatingSnapshot] = React.useState(false);

  const refresh = React.useCallback(async () => {
    setLoading(true);
    try {
      const [packageData, snapshotData] = await Promise.all([
        apiClient.get<ContextPackage[]>(endpoints.contextPackages(projectId)),
        apiClient.get<FactSnapshot[]>(endpoints.factSnapshots(projectId))
      ]);
      setPackages(packageData);
      setSnapshots(snapshotData);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "读取上下文数据失败");
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  React.useEffect(() => {
    void refresh();
  }, [refresh]);

  const createContextPackage = async () => {
    setCreatingPackage(true);
    try {
      await apiClient.post<ContextPackage>(endpoints.contextPackages(projectId), {
        scope_type: "project",
        generation_type: "general",
        payload_json: { source: "web" }
      });
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "生成上下文包失败");
    } finally {
      setCreatingPackage(false);
    }
  };

  const createFactSnapshot = async () => {
    setCreatingSnapshot(true);
    try {
      await apiClient.post<FactSnapshot>(endpoints.factSnapshots(projectId), {
        payload_json: { source: "web" }
      });
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "创建事实快照失败");
    } finally {
      setCreatingSnapshot(false);
    }
  };

  return (
    <>
      <PageHeader
        title="上下文"
        description="查看上下文包、事实快照、token 估算和对象存储 metadata。"
        actions={
          <div className="flex gap-2">
            <Button variant="secondary" size="sm" onClick={refresh} disabled={loading}>
              <RefreshCcw className="mr-2 h-4 w-4" />
              刷新
            </Button>
            <Button size="sm" onClick={createContextPackage} disabled={creatingPackage}>
              生成上下文包
            </Button>
            <Button variant="secondary" size="sm" onClick={createFactSnapshot} disabled={creatingSnapshot}>
              创建事实快照
            </Button>
          </div>
        }
      />
      {error ? <p className="mb-4 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">{error}</p> : null}
      <div className="grid gap-4 xl:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>上下文包</CardTitle>
            <CardDescription>相同来源 hash 会复用已有成功包。</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-sm text-muted-foreground">
            {packages.map((item) => (
              <div key={item.id} className="rounded-md border border-border p-3">
                <p className="font-medium text-foreground">{item.context_id}</p>
                <p>{item.generation_type} · {item.status} · {item.token_estimate} tokens</p>
                <p className="break-all">storage_key：{item.storage_key ?? "未写入"}</p>
                <p className="break-all">content_hash：{item.content_hash ?? "未写入"}</p>
                <p className="break-all">source_hash：{item.source_hash}</p>
              </div>
            ))}
            {packages.length === 0 ? <p>暂无上下文包</p> : null}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>事实快照</CardTitle>
            <CardDescription>基于设计资料和生成 metadata 形成版本化事实摘要。</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-sm text-muted-foreground">
            {snapshots.map((snapshot) => (
              <div key={snapshot.id} className="rounded-md border border-border p-3">
                <p className="font-medium text-foreground">版本 {snapshot.snapshot_version}</p>
                <p>{snapshot.fact_count} 条事实 · {new Date(snapshot.created_at).toLocaleString()}</p>
                <p className="break-all">storage_key：{snapshot.storage_key ?? "未写入"}</p>
                <p className="break-all">content_hash：{snapshot.content_hash ?? "未写入"}</p>
              </div>
            ))}
            {snapshots.length === 0 ? <p>暂无事实快照</p> : null}
          </CardContent>
        </Card>
      </div>
    </>
  );
}
