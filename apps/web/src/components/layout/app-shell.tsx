"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  BarChart3,
  Bell,
  BookOpen,
  Bot,
  FlaskConical,
  LayoutDashboard,
  LogIn,
  LogOut,
  Newspaper,
  Settings,
  ShieldCheck,
  SlidersHorizontal,
  Users,
  Wallet,
} from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import { quantApiClient } from "@/lib/api-client";
import { cn, formatIstClock } from "@/lib/utils";

const NAV_ITEMS = [
  { href: "/", label: "Command Center", icon: LayoutDashboard, phase: "Live" },
  { href: "/market", label: "Market Intelligence", icon: Activity, phase: "Live" },
  { href: "/news", label: "News Intelligence", icon: Newspaper, phase: "Live" },
  { href: "/alerts", label: "Smart Alerts", icon: Bell, phase: "Live" },
  { href: "/agents", label: "AI Research Desk", icon: Bot, phase: "Live" },
  { href: "/analytics", label: "Options Analytics", icon: BarChart3, phase: "Live" },
  { href: "/research", label: "Research Lab", icon: FlaskConical, phase: "Live" },
  { href: "/paper", label: "Paper Desk", icon: Wallet, phase: "Live" },
  { href: "/journal", label: "Trade Journal", icon: BookOpen, phase: "Live" },
  { href: "/settings", label: "Profile & Capital", icon: Settings, phase: "Live" },
  { href: "/system/feed", label: "Feed Health", icon: Activity, phase: "Phase 2" },
  { href: "/system", label: "System Health", icon: SlidersHorizontal, phase: "Live" },
  { href: "/system/engineering", label: "Engineering", icon: ShieldCheck, phase: "Live" },
] as const;

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const queryClient = useQueryClient();
  const [istTime, setIstTime] = useState<string>("--:--:--");

  const meQuery = useQuery({
    queryKey: ["auth-me"],
    queryFn: quantApiClient.getMe,
    retry: false,
  });

  const feedQuery = useQuery({
    queryKey: ["market-feed-status"],
    queryFn: quantApiClient.getFeedStatus,
    refetchInterval: 15_000,
    retry: false,
  });

  useEffect(() => {
    const update = () => setIstTime(formatIstClock(new Date()));
    update();
    const timer = window.setInterval(update, 1000);
    return () => window.clearInterval(timer);
  }, []);

  async function handleLogout() {
    try {
      await quantApiClient.logout();
    } finally {
      queryClient.removeQueries({ queryKey: ["auth-me"] });
      router.push("/login");
    }
  }

  const currentUser = meQuery.data?.user ?? null;

  return (
    <div className="flex min-h-screen bg-[var(--background)] text-[var(--foreground)]">
      <aside className="hidden w-64 shrink-0 flex-col border-r border-[var(--border)] bg-[#0c0f15] md:flex">
        <div className="flex h-16 items-center gap-2.5 border-b border-[var(--border)] px-5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-sky-500/15 text-sky-400">
            <ShieldCheck className="h-4 w-4" />
          </div>
          <div>
            <div className="text-sm font-semibold tracking-tight text-slate-100">
              Quant AI
            </div>
            <div className="text-[11px] text-slate-400">
              Private Research Desk
            </div>
          </div>
        </div>

        <nav className="flex-1 space-y-1 p-3" aria-label="Main Navigation">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "flex items-center justify-between rounded-lg px-3 py-2 text-sm transition-colors",
                  active
                    ? "bg-sky-500/15 font-medium text-sky-300"
                    : "text-slate-400 hover:bg-slate-800/60 hover:text-slate-100",
                )}
              >
                <span className="flex items-center gap-2.5">
                  <Icon className="h-4 w-4" />
                  {item.label}
                </span>
                <span className="text-[10px] uppercase tracking-wider text-slate-500">
                  {item.phase}
                </span>
              </Link>
            );
          })}

          {currentUser?.role === "owner_admin" && (
            <Link
              href="/settings/users"
              className={cn(
                "flex items-center justify-between rounded-lg px-3 py-2 text-sm transition-colors",
                pathname === "/settings/users"
                  ? "bg-sky-500/15 font-medium text-sky-300"
                  : "text-slate-400 hover:bg-slate-800/60 hover:text-slate-100",
              )}
            >
              <span className="flex items-center gap-2.5">
                <Users className="h-4 w-4" />
                User Access
              </span>
              <span className="text-[10px] uppercase tracking-wider text-amber-400">
                Owner
              </span>
            </Link>
          )}
        </nav>

        <div className="border-t border-[var(--border)] p-4 text-xs text-slate-400">
          <div className="flex items-center justify-between">
            <span>Execution Mode</span>
            <Badge variant="warning">Manual Only</Badge>
          </div>
          <p className="mt-2 leading-relaxed text-[11px] text-slate-500">
            No live order placement. NIFTY &amp; BANKNIFTY intraday CE/PE buying
            intelligence only.
          </p>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-16 items-center justify-between border-b border-[var(--border)] bg-[#0c0f15]/80 px-6 backdrop-blur">
          <div className="flex items-center gap-3">
            <span className="text-xs font-medium uppercase tracking-wider text-slate-400">
              NSE F&amp;O Scope
            </span>
            <Badge variant="default">NIFTY</Badge>
            <Badge variant="default">BANKNIFTY</Badge>
          </div>

          <div className="flex items-center gap-3">
            <Link href="/system/feed">
              <Badge
                variant={
                  feedQuery.data?.data_quality === "valid"
                    ? "success"
                    : feedQuery.data?.data_quality === "delayed"
                      ? "warning"
                      : "neutral"
                }
              >
                Data:{" "}
                {feedQuery.data
                  ? `${feedQuery.data.data_quality} (${feedQuery.data.feed_status})`
                  : "unchecked"}
              </Badge>
            </Link>
            <div className="rounded-md border border-[var(--border)] bg-[var(--card)] px-3 py-1 font-mono text-xs text-slate-200">
              IST {istTime}
            </div>
            {currentUser ? (
              <div className="flex items-center gap-2">
                <Badge variant="success">{currentUser.role}</Badge>
                <button
                  type="button"
                  onClick={handleLogout}
                  className="inline-flex items-center gap-1.5 rounded-md border border-[var(--border)] bg-[var(--card)] px-2.5 py-1 text-xs text-slate-300 hover:border-slate-600 hover:text-white"
                >
                  <LogOut className="h-3.5 w-3.5" />
                  Sign out
                </button>
              </div>
            ) : (
              <Link
                href="/login"
                className="inline-flex items-center gap-1.5 rounded-md border border-sky-500/40 bg-sky-500/10 px-2.5 py-1 text-xs font-medium text-sky-300 hover:bg-sky-500/20"
              >
                <LogIn className="h-3.5 w-3.5" />
                Sign in
              </Link>
            )}
          </div>
        </header>

        <main className="flex-1 p-6">{children}</main>
      </div>
    </div>
  );
}
