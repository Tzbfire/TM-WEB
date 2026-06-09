import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/common/card";

export default function UsagePage() {
  return (
    <>
      <PageHeader title="用量" description="Token、费用、Provider 调用和用户额度统计。" />
      <Card>
        <CardHeader><CardTitle>用量图表占位</CardTitle></CardHeader>
        <CardContent className="text-sm text-muted-foreground">后续展示 usage_records 与限流状态。</CardContent>
      </Card>
    </>
  );
}
