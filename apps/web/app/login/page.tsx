import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/common/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/common/card";

export default function LoginPage() {
  return (
    <div className="mx-auto max-w-md py-12">
      <PageHeader title="登录" description="第一阶段保留登录入口，后续接入 FastAPI 认证和账号隔离。" />
      <Card>
        <CardHeader>
          <CardTitle>进入天命 Web</CardTitle>
          <CardDescription>真实认证接口将在后端骨架完成后接入。</CardDescription>
        </CardHeader>
        <CardContent>
          <form className="space-y-4">
            <input className="w-full rounded-md border border-border bg-white px-3 py-2" placeholder="邮箱" type="email" />
            <input className="w-full rounded-md border border-border bg-white px-3 py-2" placeholder="密码" type="password" />
            <Button type="button" className="w-full">开发期进入</Button>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
