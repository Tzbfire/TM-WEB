import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/common/card";

export default function AdminSystemPage() {
  return (
    <>
      <PageHeader title="系统管理" description="服务健康、队列状态、Redis/PostgreSQL/对象存储状态。" />
      <Card>
        <CardHeader><CardTitle>系统状态占位</CardTitle></CardHeader>
        <CardContent className="text-sm text-muted-foreground">后续接入 `/api/health` 和 worker queue metrics。</CardContent>
      </Card>
    </>
  );
}
