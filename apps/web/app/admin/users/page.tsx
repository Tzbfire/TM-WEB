import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/common/card";

export default function AdminUsersPage() {
  return (
    <>
      <PageHeader title="用户管理" description="管理员查看用户、禁用账号和审计用量。" />
      <Card>
        <CardHeader><CardTitle>用户列表占位</CardTitle></CardHeader>
        <CardContent className="text-sm text-muted-foreground">首版账号隔离，团队协作后续扩展。</CardContent>
      </Card>
    </>
  );
}
