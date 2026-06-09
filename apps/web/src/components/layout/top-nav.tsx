export function TopNav() {
  return (
    <header className="flex h-16 items-center justify-between border-b border-border bg-white/70 px-6 backdrop-blur">
      <div>
        <div className="text-sm font-medium">第一阶段开发环境</div>
        <div className="text-xs text-muted-foreground">FastAPI + Celery + Next.js 骨架</div>
      </div>
      <div className="rounded-full border border-border bg-card px-3 py-1 text-sm text-muted-foreground">账号隔离模式</div>
    </header>
  );
}
