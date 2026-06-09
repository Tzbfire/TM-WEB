"use client";

import * as React from "react";
import type { Route } from "next";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Activity, Bot, Database, FileText, FolderKanban, Gauge, Settings, Shield, Sparkles } from "lucide-react";
import { cn } from "@/lib/utils";

const items: Array<{ href: Route; label: string; icon: React.ComponentType<{ className?: string }> }> = [
  { href: "/dashboard", label: "总览", icon: Gauge },
  { href: "/projects", label: "项目", icon: FolderKanban },
  { href: "/tasks", label: "任务中心", icon: Activity },
  { href: "/agent", label: "Agent", icon: Bot },
  { href: "/prompts", label: "提示词", icon: FileText },
  { href: "/prompt-tests", label: "Prompt 测试", icon: Sparkles },
  { href: "/ai/providers", label: "AI Provider", icon: Database },
  { href: "/admin/users", label: "管理", icon: Shield },
  { href: "/admin/system", label: "系统", icon: Settings }
];

export function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="hidden w-72 shrink-0 border-r border-border bg-white/72 px-4 py-5 backdrop-blur lg:block">
      <div className="mb-8 px-2">
        <div className="text-xl font-semibold tracking-tight">天命 Web</div>
        <div className="text-sm text-muted-foreground">多用户 AI 小说创作平台</div>
      </div>
      <nav className="space-y-1">
        {items.map((item) => {
          const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={cn(
                "flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition",
                active ? "bg-primary text-primary-foreground shadow-sm" : "text-muted-foreground hover:bg-muted hover:text-foreground"
              )}
            >
              <Icon className="h-4 w-4" />
              {item.label}
            </Link>
          );
        })}
      </nav>
    </aside>
  );
}
