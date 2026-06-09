import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/common/card";

export default function ChaptersPage() {
  return (
    <>
      <PageHeader title="章节" description="章节列表、正文状态、版本历史和编辑入口。" />
      <Card>
        <CardHeader><CardTitle>章节列表占位</CardTitle></CardHeader>
        <CardContent className="text-sm text-muted-foreground">后续接入 `generated_chapters` 与对象存储正文。</CardContent>
      </Card>
    </>
  );
}
