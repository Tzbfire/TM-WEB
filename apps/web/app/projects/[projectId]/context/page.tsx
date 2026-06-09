import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/common/card";

export default function ContextPage() {
  return (
    <>
      <PageHeader title="上下文" description="ContentGuide、ContextIds、FactSnapshot 和长距离召回预览。" />
      <Card>
        <CardHeader><CardTitle>上下文构建占位</CardTitle></CardHeader>
        <CardContent className="text-sm text-muted-foreground">后续由 Celery 构建并通过任务中心展示进度。</CardContent>
      </Card>
    </>
  );
}
