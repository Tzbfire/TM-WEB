import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/common/card";

export default function ModelsPage() {
  return (
    <>
      <PageHeader title="AI Models" description="模型 ID、供应商、能力、上下文窗口和限流信息。" />
      <Card>
        <CardHeader><CardTitle>模型能力占位</CardTitle></CardHeader>
        <CardContent className="text-sm text-muted-foreground">后续展示 ai_models.capabilities_json。</CardContent>
      </Card>
    </>
  );
}
