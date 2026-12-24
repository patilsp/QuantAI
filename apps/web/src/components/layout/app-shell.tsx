"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ChevronDown,
  ChevronRight,
  Laptop,
  LogIn,
  LogOut,
  Menu,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  Search,
  Sparkles,
  Sun,
  X,
} from "lucide-react";
import { useState, type ReactNode } from "react";
import { Button, IconButton } from "@/components/ui/button";
import { Modal } from "@/components/ui/modal";
import { StatusIndicator } from "@/components/ui/status-indicator";
import { useTheme, type Theme } from "@/components/providers/theme-provider";
import { useWorkspace } from "@/components/providers/workspace-provider";
import { quantApiClient } from "@/lib/api-client";
import {
  INSTRUMENT_ROUTES,
  resolveNav,
  visibleNavGroups,
} from "@/lib/navigation";
import { authMeQuery, feedStatusQuery, queryKeys } from "@/lib/queries";
import { cn } from "@/lib/utils";

const CommandPalette = dynamic(
  () => import("@/components/layout/command-palette").then((m) => m.CommandPalette),
  { ssr: false },
);

const AssistantPanel = dynamic(
  () => import("@/components/layout/assistant-panel").then((m) => m.AssistantPanel),
  { ssr: false },
);

function feedTone(quality: string | undefined): "pos" | "warn" | "neg" | "neutral" {
  if (quality === "valid") return "pos";
  if (quality === "delayed") return "warn";
  if (quality === "stale" || quality === "invalid") return "neg";
  return "neutral";
}

function SidebarContent({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();
  const router = useRouter();
  const queryClient = useQueryClient();
  const { theme, setTheme } = useTheme();
  const { setPaletteOpen, toggleSidebar } = useWorkspace();
  const meQuery = useQuery(authMeQuery());
  const currentUser = meQuery.data?.user ?? null;

  const [collapsedGroups, setCollapsedGroups] = useState<Record<string, boolean>>({});
  const groups = visibleNavGroups(currentUser?.role);

  function toggleGroup(id: string) {
    setCollapsedGroups((prev) => ({ ...prev, [id]: !prev[id] }));
  }

  async function handleLogout() {
    try {
      await quantApiClient.logout();
    } finally {
      queryClient.removeQueries({ queryKey: queryKeys.authMe });
      router.push("/login");
    }
  }

  const themeOptions: { value: Theme; label: string; icon: typeof Sun }[] = [
    { value: "light", label: "Light", icon: Sun },
    { value: "dark", label: "Dark", icon: Moon },
    { value: "system", label: "System", icon: Laptop },
  ];

  return (
    <div className="flex h-full flex-col bg-sidebar text-ink">
      {/* Workspace header */}
      <div className="flex h-12 items-center justify-between px-3">
        <Link
          href="/"
          onClick={onNavigate}
          className="flex min-w-0 items-center gap-2 rounded-md px-1.5 py-1 hover:bg-hover"
        >
          <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded bg-ink text-[11px] font-semibold text-canvas">
            Q
          </span>
          <span className="truncate text-sm font-semibold text-ink">Quant AI</span>
        </Link>
        {onNavigate ? (
          <IconButton label="Close navigation" onClick={onNavigate}>
            <X className="h-4 w-4" />
          </IconButton>
        ) : (
          <IconButton label="Collapse sidebar" onClick={toggleSidebar}>
            <PanelLeftClose className="h-4 w-4" />
          </IconButton>
        )}
      </div>

      {/* Global search trigger */}
      <div className="px-2.5 pb-2">
        <button
          type="button"
          onClick={() => {
            onNavigate?.();
            setPaletteOpen(true);
          }}
          className="flex w-full items-center justify-between rounded-md border border-line bg-canvas px-2.5 py-1.5 text-xs text-ink-2 transition-colors hover:bg-hover hover:text-ink"
        >
          <span className="flex items-center gap-2">
            <Search aria-hidden="true" className="h-3.5 w-3.5 text-ink-muted" />
            Search...
          </span>
          <kbd className="rounded border border-line px-1 text-[10px] text-ink-muted">Ctrl K</kbd>
        </button>
      </div>

      {/* Grouped navigation */}
      <nav aria-label="Main Navigation" className="flex-1 space-y-3 overflow-y-auto px-2 py-1">
        {groups.map((group) => {
          const isCollapsed = Boolean(collapsedGroups[group.id]);
          const isAdmin = group.id === "administration";
          return (
            <div key={group.id}>
              <button
                type="button"
                onClick={() => toggleGroup(group.id)}
                aria-expanded={!isCollapsed}
                className="flex w-full items-center gap-1 rounded px-2 py-1 text-[11px] font-medium text-ink-muted hover:bg-hover hover:text-ink-2"
              >
                {isCollapsed ? (
                  <ChevronRight aria-hidden="true" className="h-3 w-3" />
                ) : (
                  <ChevronDown aria-hidden="true" className="h-3 w-3" />
                )}
                <span>{group.label}</span>
              </button>

              {!isCollapsed ? (
                <ul className="mt-0.5 space-y-0.5">
                  {group.items.map((item) => {
                    const Icon = item.icon;
                    const active = pathname === item.href;
                    return (
                      <li key={item.href}>
                        <Link
                          href={item.href}
                          onClick={onNavigate}
                          aria-current={active ? "page" : undefined}
                          className={cn(
                            "flex items-center gap-2 rounded-md px-2 py-1 text-[14px] leading-5 transition-colors",
                            active
                              ? "bg-selected font-medium text-ink"
                              : isAdmin
                                ? "text-ink-muted hover:bg-hover hover:text-ink"
                                : "text-ink-2 hover:bg-hover hover:text-ink",
                          )}
                        >
                          <Icon aria-hidden="true" className="h-4 w-4 shrink-0" />
                          <span className="truncate">{item.label}</span>
                        </Link>
                      </li>
                    );
                  })}
                </ul>
              ) : null}
            </div>
          );
        })}
      </nav>

      {/* Footer: theme + account */}
      <div className="space-y-2 border-t border-line p-2.5">
        <div
          role="group"
          aria-label="Theme preference"
          className="grid grid-cols-3 gap-1 rounded-md bg-hover p-0.5"
        >
          {themeOptions.map((opt) => {
            const Icon = opt.icon;
            const active = theme === opt.value;
            return (
              <button
                key={opt.value}
                type="button"
                onClick={() => setTheme(opt.value)}
                aria-pressed={active}
                className={cn(
                  "flex items-center justify-center gap-1 rounded py-1 text-[11px] font-medium transition-colors",
                  active ? "bg-canvas text-ink shadow-xs" : "text-ink-2 hover:text-ink",
                )}
              >
                <Icon aria-hidden="true" className="h-3 w-3" />
                <span>{opt.label}</span>
              </button>
            );
          })}
        </div>

        {currentUser ? (
          <div className="flex items-center justify-between gap-2 px-1">
            <div className="min-w-0">
              <div className="truncate text-xs font-medium text-ink">
                {currentUser.display_name}
              </div>
              <div className="truncate text-[11px] text-ink-muted">{currentUser.role}</div>
            </div>
            <IconButton label="Sign out" onClick={handleLogout}>
              <LogOut className="h-3.5 w-3.5" />
            </IconButton>
          </div>
        ) : (
          <Link
            href="/login"
            onClick={onNavigate}
            className="flex w-full items-center justify-center gap-1.5 rounded-md border border-line-strong bg-canvas px-2.5 py-1.5 text-xs font-medium text-ink hover:bg-hover"
          >
            <LogIn className="h-3.5 w-3.5" />
            Sign in
          </Link>
        )}
      </div>
    </div>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const {
    instrument,
    setInstrument,
    sidebarCollapsed,
    toggleSidebar,
    mobileNavOpen,
    setMobileNavOpen,
    assistantOpen,
    assistantEverOpened,
    toggleAssistant,
  } = useWorkspace();

  const feedQuery = useQuery({
    ...feedStatusQuery(),
    enabled: pathname !== "/login",
  });

  // Standalone minimal authentication layout without workspace sidebar or top bar
  if (pathname === "/login") {
    return (
      <main className="flex min-h-dvh flex-col items-center justify-center bg-canvas px-4 py-10 text-ink">
        {children}
      </main>
    );
  }

  const { group, item } = resolveNav(pathname);
  const showInstrument = INSTRUMENT_ROUTES.includes(pathname);
  const feedLabel = feedQuery.data
    ? `${feedQuery.data.session_phase.replace("_", " ")} · ${feedQuery.data.data_quality}`
    : "Feed unchecked";

  return (
    <div className="flex min-h-dvh bg-canvas text-ink">
      {/* Desktop collapsible sidebar */}
      {!sidebarCollapsed ? (
        <aside
          aria-label="Workspace sidebar"
          className="sticky top-0 hidden h-dvh w-60 shrink-0 border-r border-line md:block"
        >
          <SidebarContent />
        </aside>
      ) : null}

      {/* Mobile navigation drawer */}
      <Modal
        open={mobileNavOpen}
        onClose={() => setMobileNavOpen(false)}
        label="Navigation menu"
        side="left"
      >
        <SidebarContent onNavigate={() => setMobileNavOpen(false)} />
      </Modal>

      {/* Main column */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-12 items-center justify-between gap-3 border-b border-line bg-canvas/95 px-4 backdrop-blur-xs">
          {/* Left: sidebar toggle + breadcrumbs */}
          <div className="flex min-w-0 items-center gap-2">
            <IconButton
              label="Open navigation menu"
              onClick={() => setMobileNavOpen(true)}
              className="md:hidden"
            >
              <Menu className="h-4 w-4" />
            </IconButton>

            {sidebarCollapsed ? (
              <IconButton
                label="Expand sidebar"
                onClick={toggleSidebar}
                className="hidden md:inline-flex"
              >
                <PanelLeftOpen className="h-4 w-4" />
              </IconButton>
            ) : null}

            <nav aria-label="Breadcrumb" className="flex min-w-0 items-center gap-1.5 text-xs">
              {group ? (
                <>
                  <span className="hidden truncate text-ink-muted sm:inline">{group.label}</span>
                  <span aria-hidden="true" className="hidden text-ink-muted sm:inline">
                    /
                  </span>
                </>
              ) : null}
              <span className="truncate font-medium text-ink">{item?.label ?? "Workspace"}</span>
            </nav>
          </div>

          {/* Right: instrument selector, feed status, AI assistant toggle */}
          <div className="flex shrink-0 items-center gap-2">
            {showInstrument ? (
              <div
                role="group"
                aria-label="Active instrument"
                className="flex items-center rounded-md border border-line bg-surface p-0.5 text-xs"
              >
                {(["NIFTY", "BANKNIFTY"] as const).map((sym) => (
                  <button
                    key={sym}
                    type="button"
                    aria-pressed={instrument === sym}
                    onClick={() => setInstrument(sym)}
                    className={cn(
                      "rounded px-2 py-0.5 font-medium transition-colors",
                      instrument === sym ? "bg-canvas text-ink shadow-xs" : "text-ink-2 hover:text-ink",
                    )}
                  >
                    {sym}
                  </button>
                ))}
              </div>
            ) : null}

            <Link
              href="/system/feed"
              className="hidden rounded-md px-2 py-1 hover:bg-hover sm:inline-flex"
            >
              <StatusIndicator tone={feedTone(feedQuery.data?.data_quality)} label={feedLabel} />
            </Link>

            <Button
              size="sm"
              variant={assistantOpen ? "secondary" : "ghost"}
              onClick={toggleAssistant}
              aria-expanded={assistantOpen}
            >
              <Sparkles aria-hidden="true" className="h-3.5 w-3.5 text-accent-text" />
              <span className="hidden sm:inline">Assistant</span>
            </Button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[960px] flex-1 px-5 py-8 sm:px-12">{children}</main>
      </div>

      {/* Collapsible right-side AI assistant (lazy-loaded once opened) */}
      {assistantEverOpened ? <AssistantPanel /> : null}

      <CommandPalette />
    </div>
  );
}
