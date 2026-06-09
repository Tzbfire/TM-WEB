import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/common/card";

export default function ValidationPage() {
  return (
    <>
      <PageHeader title="校验" description="变更检测、一致性校验、CHANGES 协议和 GenerationGate 报告。" />
      <Card>
        <CardHeader><CardTitle>校验报告占位</CardTitle></CardHeader>
        <CardContent className="text-sm text-muted-foreground">后续展示 validation_results 和 change_detection_records。</CardContent>
      </Card>
    </>
  );
}
