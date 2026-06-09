import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/common/card";

export default function PromptsPage() {
  return (
    <>
      <PageHeader title="提示词" description="内置模板、用户覆盖模板、变量预览和版本测试入口。" />
      <Card>
        <CardHeader>
          <CardTitle>内置模板迁移占位</CardTitle>
          <CardDescription>小说创作者、小说设计师、素材设计师、拆书分析师等模板将作为版本化资源。</CardDescription>
        </CardHeader>
        <CardContent className="text-sm text-muted-foreground">后续接入 PromptService 迁移后的 PostgreSQL 表。</CardContent>
      </Card>
    </>
  );
}
