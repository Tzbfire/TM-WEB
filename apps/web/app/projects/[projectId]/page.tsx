import type { Route } from "next";
import Link from "next/link";
import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/common/card";

const sections = [
  ["设计工作台", "世界观、角色、势力、地点、剧情、素材", "design"],
  ["生成工作台", "大纲、分卷、章节规划、蓝图、正文", "generate"],
  ["章节", "章节列表、正文编辑、版本历史", "chapters"],
  ["上下文", "ContentGuide、ContextIds、FactSnapshot", "context"],
  ["校验", "变更检测、一致性校验、GenerationGate", "validation"],
  ["打包", "项目打包、历史记录、manifest", "package"]
];

export default async function ProjectDetailPage({ params }: { params: Promise<{ projectId: string }> }) {
  const { projectId } = await params;

  return (
    <>
      <PageHeader title="项目总览" description={`项目 ${projectId} 的 Web 化功能入口。`} />
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {sections.map(([title, description, href]) => (
          <Link key={href} href={`/projects/${projectId}/${href}` as Route}>
            <Card className="h-full transition hover:-translate-y-0.5 hover:shadow-md">
              <CardHeader>
                <CardTitle>{title}</CardTitle>
                <CardDescription>{description}</CardDescription>
              </CardHeader>
              <CardContent className="text-sm text-muted-foreground">进入模块</CardContent>
            </Card>
          </Link>
        ))}
      </div>
    </>
  );
}
