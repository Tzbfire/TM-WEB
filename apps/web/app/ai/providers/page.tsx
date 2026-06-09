import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/common/card";

export default function ProvidersPage() {
  return (
    <>
      <PageHeader title="AI Provider" description="供应商、Endpoint、API Key 元数据和能力探测。前端不保存真实密钥。" />
      <Card>
        <CardHeader><CardTitle>Provider 列表占位</CardTitle></CardHeader>
        <CardContent className="text-sm text-muted-foreground">后续接入 `/api/ai/providers`。</CardContent>
      </Card>
    </>
  );
}
