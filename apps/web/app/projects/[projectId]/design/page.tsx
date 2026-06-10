"use client";

import * as React from "react";
import { RefreshCcw } from "lucide-react";
import { Button } from "@/components/common/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/common/card";
import { PageHeader } from "@/components/layout/page-header";
import { apiClient } from "@/lib/api/client";
import { endpoints } from "@/lib/api/endpoints";
import type { DesignEntity } from "@/lib/api/types";

const modules = [
  { type: "world-rules", label: "世界规则" },
  { type: "characters", label: "角色" },
  { type: "factions", label: "势力" },
  { type: "locations", label: "地点" },
  { type: "plot-rules", label: "剧情规则" },
  { type: "creative-materials", label: "创作素材" },
  { type: "module-categories", label: "模块分类" }
];

export default function DesignPage({ params }: { params: Promise<{ projectId: string }> }) {
  const { projectId } = React.use(params);
  const [activeType, setActiveType] = React.useState(modules[0].type);
  const [entities, setEntities] = React.useState<DesignEntity[]>([]);
  const [name, setName] = React.useState("");
  const [description, setDescription] = React.useState("");
  const [search, setSearch] = React.useState("");
  const [error, setError] = React.useState<string | null>(null);
  const [loading, setLoading] = React.useState(false);

  const activeModule = modules.find((module) => module.type === activeType) ?? modules[0];

  const refresh = React.useCallback(async () => {
    setLoading(true);
    try {
      const query = search ? `?search=${encodeURIComponent(search)}` : "";
      const data = await apiClient.get<DesignEntity[]>(
        `${endpoints.designEntities(projectId, activeType)}${query}`
      );
      setEntities(data);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "读取设计实体失败");
    } finally {
      setLoading(false);
    }
  }, [activeType, projectId, search]);

  React.useEffect(() => {
    void refresh();
  }, [refresh]);

  const createEntity = async () => {
    if (!name.trim()) {
      setError("请输入名称");
      return;
    }
    try {
      await apiClient.post(endpoints.designEntities(projectId, activeType), {
        name,
        description: description || null,
        payload_json: { source: "web" }
      });
      setName("");
      setDescription("");
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "创建设计实体失败");
    }
  };

  const deleteEntity = async (entityId: string) => {
    try {
      await apiClient.delete(endpoints.designEntity(projectId, activeType, entityId));
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "删除设计实体失败");
    }
  };

  return (
    <>
      <PageHeader
        title="设计工作台"
        description="维护世界观、角色、势力、地点、剧情规则、素材和模块分类。"
        actions={
          <Button variant="secondary" size="sm" onClick={refresh} disabled={loading}>
            <RefreshCcw className="mr-2 h-4 w-4" />
            刷新
          </Button>
        }
      />
      {error ? <p className="mb-4 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">{error}</p> : null}
      <div className="mb-4 flex flex-wrap gap-2">
        {modules.map((module) => (
          <Button
            key={module.type}
            size="sm"
            variant={module.type === activeType ? "primary" : "secondary"}
            onClick={() => setActiveType(module.type)}
          >
            {module.label}
          </Button>
        ))}
      </div>
      <div className="grid gap-4 lg:grid-cols-[320px_1fr]">
        <Card>
          <CardHeader>
            <CardTitle>新增{activeModule.label}</CardTitle>
            <CardDescription>写入项目作用域设计资料。</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <input className="w-full rounded-md border border-border px-3 py-2 text-sm" value={name} onChange={(event) => setName(event.target.value)} placeholder="名称" />
            <textarea className="min-h-28 w-full rounded-md border border-border px-3 py-2 text-sm" value={description} onChange={(event) => setDescription(event.target.value)} placeholder="描述" />
            <Button className="w-full" onClick={createEntity}>创建</Button>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>{activeModule.label}列表</CardTitle>
            <CardDescription>支持按名称和描述搜索。</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex gap-2">
              <input className="flex-1 rounded-md border border-border px-3 py-2 text-sm" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="搜索" />
              <Button variant="secondary" onClick={refresh}>搜索</Button>
            </div>
            <div className="grid gap-3 md:grid-cols-2">
              {entities.map((entity) => (
                <Card key={entity.id} className="bg-white/80">
                  <CardHeader>
                    <CardTitle className="text-base">{entity.name}</CardTitle>
                    <CardDescription>{entity.description ?? "暂无描述"}</CardDescription>
                  </CardHeader>
                  <CardContent className="space-y-2 text-xs text-muted-foreground">
                    <p>ID：{entity.id}</p>
                    <Button size="sm" variant="danger" onClick={() => deleteEntity(entity.id)}>删除</Button>
                  </CardContent>
                </Card>
              ))}
              {entities.length === 0 ? <p className="text-sm text-muted-foreground">暂无数据</p> : null}
            </div>
          </CardContent>
        </Card>
      </div>
    </>
  );
}
