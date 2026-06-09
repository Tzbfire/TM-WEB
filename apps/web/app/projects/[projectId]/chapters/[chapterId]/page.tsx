import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/common/card";

export default async function ChapterEditorPage({ params }: { params: Promise<{ chapterId: string }> }) {
  const { chapterId } = await params;

  return (
    <>
      <PageHeader title={`章节 ${chapterId}`} description="第一阶段使用 textarea 占位，后续接入 Markdown 编辑器、diff 和保存前校验。" />
      <Card>
        <CardHeader><CardTitle>正文编辑器占位</CardTitle></CardHeader>
        <CardContent>
          <textarea className="min-h-96 w-full rounded-md border border-border bg-white p-4" placeholder="章节正文将在后续从对象存储加载。" />
        </CardContent>
      </Card>
    </>
  );
}
