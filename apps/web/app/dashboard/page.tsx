import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/common/card";

const cards = [
  ["项目", "0", "账号隔离项目空间已预留"],
  ["运行中任务", "0", "Celery 后台任务中心待接入"],
  ["Prompt 模板", "内置", "旧项目模板将迁移为版本化资源"],
  ["Agent", "就绪", "工具调用 trace 与确认流已预留"]
];

export default function DashboardPage() {
  return (
    <>
      <PageHeader title="总览" description="第一阶段聚焦 Web 骨架、任务事件、Prompt/Provider/Agent 接入边界。" />
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {cards.map(([title, value, description]) => (
          <Card key={title}>
            <CardHeader>
              <CardTitle>{title}</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="text-3xl font-semibold">{value}</div>
              <p className="mt-2 text-sm text-muted-foreground">{description}</p>
            </CardContent>
          </Card>
        ))}
      </div>
    </>
  );
}
