import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/common/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/common/card";

export default function ProjectsPage() {
  return (
    <>
      <PageHeader title="项目" description="多用户账号隔离的小说项目空间。" actions={<Button>新建项目</Button>} />
      <Card>
        <CardHeader>
          <CardTitle>还没有项目</CardTitle>
          <CardDescription>后续会从 `GET /api/projects` 读取当前用户项目列表。</CardDescription>
        </CardHeader>
        <CardContent className="text-sm text-muted-foreground">第一阶段先保留项目入口，避免阻塞任务系统和 Prompt/Provider 骨架。</CardContent>
      </Card>
    </>
  );
}
