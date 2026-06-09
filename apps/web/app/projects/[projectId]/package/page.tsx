import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/common/card";

export default function PackagePage() {
  return (
    <>
      <PageHeader title="打包" description="项目打包、ContentGuide、FactSnapshot、历史 manifest。" />
      <Card>
        <CardHeader><CardTitle>打包任务占位</CardTitle></CardHeader>
        <CardContent className="text-sm text-muted-foreground">后续触发 `package_project_context` Celery 任务。</CardContent>
      </Card>
    </>
  );
}
