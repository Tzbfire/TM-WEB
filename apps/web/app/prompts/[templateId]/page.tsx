import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/common/card";

export default async function PromptDetailPage({ params }: { params: Promise<{ templateId: string }> }) {
  const { templateId } = await params;

  return (
    <>
      <PageHeader title="提示词详情" description={`模板 ${templateId} 的 system prompt、user template 和变量预览。`} />
      <Card>
        <CardHeader><CardTitle>模板编辑器占位</CardTitle></CardHeader>
        <CardContent className="grid gap-4 md:grid-cols-2">
          <textarea className="min-h-72 rounded-md border border-border bg-white p-4" placeholder="SystemPrompt" />
          <textarea className="min-h-72 rounded-md border border-border bg-white p-4" placeholder="UserTemplate" />
        </CardContent>
      </Card>
    </>
  );
}
