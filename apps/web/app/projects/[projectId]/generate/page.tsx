import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/common/card";

const steps = ["大纲", "分卷设计", "章节规划", "章节蓝图", "正文生成", "一键生成"];

export default function GeneratePage() {
  return (
    <>
      <PageHeader title="生成工作台" description="迁移旧项目 Generate 链路，所有长任务将由 Celery 后台执行。" />
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {steps.map((step) => (
          <Card key={step}>
            <CardHeader><CardTitle>{step}</CardTitle></CardHeader>
            <CardContent className="text-sm text-muted-foreground">任务触发与进度展示待接入</CardContent>
          </Card>
        ))}
      </div>
    </>
  );
}
