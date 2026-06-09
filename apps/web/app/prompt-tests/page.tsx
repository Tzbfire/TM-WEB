import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/common/card";

export default function PromptTestsPage() {
  return (
    <>
      <PageHeader title="Prompt 测试" description="Prompt 版本测试、多模型对比、评分和实际输出记录。" />
      <Card>
        <CardHeader><CardTitle>测试任务占位</CardTitle></CardHeader>
        <CardContent className="text-sm text-muted-foreground">后续通过 Celery 执行批量测试，不依赖真实外部 LLM 的默认测试。</CardContent>
      </Card>
    </>
  );
}
