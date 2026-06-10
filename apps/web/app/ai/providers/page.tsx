"use client";

import * as React from "react";
import { RefreshCcw } from "lucide-react";
import { Button } from "@/components/common/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/common/card";
import { PageHeader } from "@/components/layout/page-header";
import { apiClient } from "@/lib/api/client";
import { endpoints } from "@/lib/api/endpoints";
import type { AiProviderSummary } from "@/lib/api/types";

const DEV_USER_ID = process.env.NEXT_PUBLIC_DEV_USER_ID ?? "00000000-0000-0000-0000-000000000001";
const authHeaders = { "X-TM-User-Id": DEV_USER_ID };

export default function ProvidersPage() {
  const [providers, setProviders] = React.useState<AiProviderSummary[]>([]);
  const [name, setName] = React.useState("Fake Provider");
  const [slug, setSlug] = React.useState("fake");
  const [providerType, setProviderType] = React.useState("fake");
  const [apiKey, setApiKey] = React.useState("");
  const [selectedProviderId, setSelectedProviderId] = React.useState<string | null>(null);
  const [message, setMessage] = React.useState<string | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [loading, setLoading] = React.useState(false);

  const refresh = React.useCallback(async () => {
    setLoading(true);
    try {
      const data = await apiClient.get<AiProviderSummary[]>(endpoints.providers);
      setProviders(data);
      setSelectedProviderId((current) => current ?? data[0]?.id ?? null);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "读取 AI Provider 失败");
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void refresh();
  }, [refresh]);

  const createProvider = async () => {
    try {
      await apiClient.post(endpoints.providers, {
        name,
        slug,
        provider_type: providerType,
        payload_json: { source: "web" }
      });
      setMessage("Provider 已创建");
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "创建 Provider 失败");
    }
  };

  const createKey = async () => {
    if (!selectedProviderId) return;
    try {
      const key = await apiClient.post<{ masked_key: string }, unknown>(
        `${endpoints.providers}/${selectedProviderId}/api-keys`,
        { name: "默认 Key", api_key: apiKey },
        { headers: authHeaders }
      );
      setApiKey("");
      setMessage(`Key 已保存为元数据：${key.masked_key}`);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "保存 API Key 元数据失败");
    }
  };

  const healthCheck = async (providerId: string) => {
    try {
      const data = await apiClient.post<{ status: string; latency_ms?: number | null }, unknown>(`${endpoints.providers}/${providerId}/health-check`, {});
      setMessage(`Health check：${data.status} · ${data.latency_ms ?? 0}ms`);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Health check 失败");
    }
  };

  return (
    <>
      <PageHeader
        title="AI Provider"
        description="供应商、Endpoint、API Key 元数据和能力探测。前端不保存真实密钥。"
        actions={<Button variant="secondary" size="sm" onClick={refresh} disabled={loading}><RefreshCcw className="mr-2 h-4 w-4" />刷新</Button>}
      />
      {error ? <p className="mb-4 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">{error}</p> : null}
      {message ? <p className="mb-4 rounded-md border border-primary/30 bg-primary/10 px-3 py-2 text-sm text-primary">{message}</p> : null}
      <div className="grid gap-4 xl:grid-cols-[1fr_360px]">
        <div className="grid gap-4 md:grid-cols-2">
          {providers.map((provider) => (
            <Card key={provider.id} className="bg-white/86">
              <CardHeader>
                <CardTitle className="text-base">{provider.name}</CardTitle>
                <CardDescription>{provider.provider_type} · {provider.status} · {provider.is_enabled ? "启用" : "停用"}</CardDescription>
              </CardHeader>
              <CardContent className="space-y-3 text-sm text-muted-foreground">
                <p>slug：{provider.slug}</p>
                <p>base URL：{provider.base_url ?? "默认"}</p>
                <div className="flex flex-wrap gap-2">
                  <Button size="sm" variant="secondary" onClick={() => setSelectedProviderId(provider.id)}>选择 Key 目标</Button>
                  <Button size="sm" onClick={() => healthCheck(provider.id)}>Health check</Button>
                </div>
              </CardContent>
            </Card>
          ))}
          {providers.length === 0 ? (
            <Card>
              <CardHeader><CardTitle>暂无 Provider</CardTitle></CardHeader>
              <CardContent className="text-sm text-muted-foreground">创建 fake Provider 后即可运行 Prompt 测试。</CardContent>
            </Card>
          ) : null}
        </div>
        <div className="space-y-4">
          <Card>
            <CardHeader><CardTitle>新增 Provider</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              <input className="w-full rounded-md border border-border px-3 py-2 text-sm" value={name} onChange={(event) => setName(event.target.value)} placeholder="名称" />
              <input className="w-full rounded-md border border-border px-3 py-2 text-sm" value={slug} onChange={(event) => setSlug(event.target.value)} placeholder="slug" />
              <input className="w-full rounded-md border border-border px-3 py-2 text-sm" value={providerType} onChange={(event) => setProviderType(event.target.value)} placeholder="fake / claude / openai-compatible" />
              <Button className="w-full" onClick={createProvider}>创建 Provider</Button>
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle>保存 API Key 元数据</CardTitle><CardDescription>只提交一次明文，响应仅显示 masked key 与 fingerprint。</CardDescription></CardHeader>
            <CardContent className="space-y-3">
              <select className="w-full rounded-md border border-border px-3 py-2 text-sm" value={selectedProviderId ?? ""} onChange={(event) => setSelectedProviderId(event.target.value)}>
                <option value="" disabled>选择 Provider</option>
                {providers.map((provider) => <option key={provider.id} value={provider.id}>{provider.name}</option>)}
              </select>
              <input className="w-full rounded-md border border-border px-3 py-2 text-sm" type="password" value={apiKey} onChange={(event) => setApiKey(event.target.value)} placeholder="API Key" />
              <Button className="w-full" variant="secondary" onClick={createKey} disabled={!selectedProviderId || !apiKey}>保存 Key 元数据</Button>
            </CardContent>
          </Card>
        </div>
      </div>
    </>
  );
}
