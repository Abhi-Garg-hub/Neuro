"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useProjects } from "@/hooks/use-analysis";
import { cn } from "@/lib/utils";

export default function Sidebar() {
  const pathname = usePathname();
  const { data: projects, isLoading } = useProjects();

  const navigation = [
    { name: "Creative Analysis Lab", href: "/", icon: "biotech" },
  ];

  return (
    <aside className="w-64 h-screen bg-inverse-surface border-r border-outline-variant/30 flex flex-col fixed left-0 top-0 z-50 py-6 px-4">
      {/* Brand logo & Header */}
      <div className="flex items-center gap-3 px-3 mb-8">
        <div className="w-8 h-8 rounded bg-primary flex items-center justify-center text-on-primary font-bold shadow-md shadow-primary/20">
          <span className="material-symbols-outlined text-[20px] font-fill text-white">biotech</span>
        </div>
        <div>
          <h1 className="font-headline-sm text-base font-bold text-surface-bright leading-tight">NeuroBrain</h1>
          <p className="font-label-md text-[10px] text-surface-dim/70 tracking-wide uppercase">Creative Analysis Lab</p>
        </div>
      </div>

      {/* Main Navigation Links */}
      <nav className="flex-1 flex flex-col gap-1 overflow-y-auto">
        {navigation.map((item) => {
          const isActive = pathname === item.href || (item.href !== "/" && pathname?.startsWith(item.href));
          return (
            <Link
              key={item.name}
              href={item.href}
              className={cn(
                "flex items-center gap-3 px-3 py-2 rounded-md font-body-md text-sm transition-all duration-200 cursor-pointer select-none active:scale-[0.98]",
                isActive
                  ? "text-primary border-l-2 border-primary bg-primary-container/10 font-semibold"
                  : "text-surface-dim hover:text-surface-bright hover:bg-surface-container-high/15"
              )}
            >
              <span className="material-symbols-outlined text-[20px]">{item.icon}</span>
              <span>{item.name}</span>
            </Link>
          );
        })}
      </nav>
    </aside>
  );
}
