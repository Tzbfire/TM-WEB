"use client";

import * as React from "react";
import { RefreshCcw } from "lucide-react";
import { Button } from "@/components/common/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/common/card";
import { PageHeader } from "@/components/layout/page-header";
import { apiClient } from "@/lib/api/client";
import { endpoints } from "@/lib/api/endpoints";
import type { AiModelSummary, AiProviderSummary } from "@/lib/api/types";

export default function ModelsPage() {
  const [models, setModels] = React.useState<AiModelSummary[]>([]);
  const [providers, setProviders] = React.useState<AiProviderSummary[]>([]);
  const [providerId, setProviderId] = React.useState("");
  const [modelName, setModelName] = React.useState("fake-model");
  const [displayName, setDisplayName] = React.useState("Fake Model");
  const [error, setError] = React.useState<string | null>(null);
  const [loading, setLoading] = React.useState(false);

  const refresh = React.useCallback(async () => {
    setLoading(true);
    try {
      const [providerData, modelData] = await Promise.all([
        apiClient.get<AiProviderSummary[]>(endpoints.providers),
        apiClient.get<AiModelSummary[]>(endpoints.models)
      ]);
      setProviders(providerData);
      setModels(modelData);
      setProviderId((current) => current || providerData[0]?.id || "");
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "读取模型列表失败");
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void refresh();
  }, [refresh]);

  const createModel = async () => {
    try {
      await apiClient.post(endpoints.models, {
        provider_id: providerId,
        model_name: modelName,
        display_name: displayName,
        context_window: 128000,
        max_output_tokens: 4096,
        supports_streaming: true,
        is_default: models.length === 0,
        is_enabled: true,
        payload_json: { source: "web" }
      });
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "创建模型失败");
    }
  };

  const providerName = React.useCallback((id: string) => providers.find((provider) => provider.id === id)?.name ?? id, [providers]);

  return (
    <>
      <PageHeader
        title="AI Models"
        description="模型 ID、供应商、能力、上下文窗口和限流信息。"
        actions={<Button variant="secondary" size="sm" onClick={refresh} disabled={loading}><RefreshCcw className="mr-2 h-4 w-4" />刷新</Button>}
      />
      {error ? <p className="mb-4 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">{error}</p> : null}
      <div className="grid gap-4 xl:grid-cols-[1fr_360px]">
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {models.map((model) => (
            <Card key={model.id} className="bg-white/86">
              <CardHeader>
                <CardTitle className="text-base">{model.display_name}</CardTitle>
                <CardDescription>{providerName(model.provider_id)} · {model.model_name}</CardDescription>
              </CardHeader>
              <CardContent className="space-y-2 text-sm text-muted-foreground">
                <p>上下文：{model.context_window ?? "未知"}</p>
                <p>最大输出：{model.max_output_tokens ?? "未知"}</p>
                <p>{model.supports_streaming ? "支持 streaming" : "不支持 streaming"} · {model.is_default ? "默认模型" : "非默认"}</p>
                <p>{model.is_enabled ? "启用" : "停用"}</p>
              </CardContent>
            </Card>
          ))}
          {models.length === 0 ? (
            <Card>
              <CardHeader><CardTitle>暂无模型</CardTitle></CardHeader>
              <CardContent className="text-sm text-muted-foreground">创建 Provider 后添加 fake-model 或真实 Provider 模型。</CardContent>
            </Card>
          ) : null}
        </div>
        <Card>
          <CardHeader><CardTitle>新增模型</CardTitle></CardHeader>
          <CardContent className="space-y-3">
            <select className="w-full rounded-md border border-border px-3 py-2 text-sm" value={providerId} onChange={(event) => setProviderId(event.target.value)}>
              <option value="" disabled>选择 Provider</option>
              {providers.map((provider) => <option key={provider.id} value={provider.id}>{provider.name}</option>)}
            </select>
            <input className="w-full rounded-md border border-border px-3 py-2 text-sm" value={modelName} onChange={(event) => setModelName(event.target.value)} placeholder="model_name" />
            <input className="w-full rounded-md border border-border px-3 py-2 text-sm" value={displayName} onChange={(event) => setDisplayName(event.target.value)} placeholder="display_name" />
            <Button className="w-full" onClick={createModel} disabled={!providerId}>创建模型</Button>
          </CardContent>
        </Card>
      </div>
    </>
  );
}
