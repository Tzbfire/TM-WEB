import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/common/card";

const modules = ["世界观", "角色", "势力", "地点", "剧情", "创作素材", "拆书分析", "内容提炼"];

export default function DesignPage() {
  return (
    <>
      <PageHeader title="设计工作台" description="迁移旧项目 Design 模块，第一阶段先保留模块入口。" />
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {modules.map((module) => (
          <Card key={module}>
            <CardHeader><CardTitle>{module}</CardTitle></CardHeader>
            <CardContent className="text-sm text-muted-foreground">CRUD 与 AI 生成待接入</CardContent>
          </Card>
        ))}
      </div>
    </>
  );
}
