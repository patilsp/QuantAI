import {
  BarChart3,
  Bell,
  BookOpen,
  Bot,
  FlaskConical,
  LayoutDashboard,
  LineChart,
  Newspaper,
  Radio,
  Settings,
  ShieldCheck,
  SlidersHorizontal,
  Users,
  Wallet,
  type LucideIcon,
} from "lucide-react";

export interface NavItem {
  href: string;
  label: string;
  icon: LucideIcon;
  keywords?: readonly string[];
  /** Only shown to owner_admin. The API remains the enforcement point. */
  ownerOnly?: boolean;
}

export interface NavGroup {
  id: string;
  label: string;
  items: readonly NavItem[];
}

export const NAV_GROUPS: readonly NavGroup[] = [
  {
    id: "workspace",
    label: "Workspace",
    items: [
      { href: "/", label: "Overview", icon: LayoutDashboard, keywords: ["home", "dashboard", "briefing"] },
      { href: "/market", label: "Market", icon: LineChart, keywords: ["nifty", "banknifty", "vix", "indicators"] },
      { href: "/analytics", label: "Options", icon: BarChart3, keywords: ["option chain", "greeks", "oi", "pcr"] },
      { href: "/news", label: "News", icon: Newspaper, keywords: ["headlines", "rbi", "sebi"] },
      { href: "/alerts", label: "Alerts", icon: Bell, keywords: ["rules", "notifications"] },
    ],
  },
  {
    id: "intelligence",
    label: "Intelligence",
    items: [
      { href: "/agents", label: "AI Agents", icon: Bot, keywords: ["assistant", "approvals", "runs"] },
      { href: "/research", label: "Research", icon: FlaskConical, keywords: ["backtest", "strategy", "experiments"] },
    ],
  },
  {
    id: "trading",
    label: "Trading workspace",
    items: [
      { href: "/paper", label: "Paper Trading", icon: Wallet, keywords: ["positions", "risk guardian", "simulated"] },
      { href: "/journal", label: "Journal", icon: BookOpen, keywords: ["notes", "trades"] },
    ],
  },
  {
    id: "administration",
    label: "Administration",
    items: [
      { href: "/settings", label: "Settings", icon: Settings, keywords: ["profile", "capital", "preferences"] },
      { href: "/settings/users", label: "User Management", icon: Users, keywords: ["access", "roles"], ownerOnly: true },
      { href: "/system", label: "System Health", icon: SlidersHorizontal, keywords: ["status", "dependencies"] },
      { href: "/system/feed", label: "Market Feed", icon: Radio, keywords: ["dhan", "websocket", "latency"] },
      { href: "/system/engineering", label: "Engineering", icon: ShieldCheck, keywords: ["tasks", "maintenance"] },
    ],
  },
];

/** Routes where the current-instrument selector is meaningful. */
export const INSTRUMENT_ROUTES: readonly string[] = ["/", "/market", "/analytics", "/news", "/agents", "/research"];

export function visibleNavGroups(role: string | null | undefined): NavGroup[] {
  return NAV_GROUPS.map((group) => ({
    ...group,
    items: group.items.filter((item) => !item.ownerOnly || role === "owner_admin"),
  })).filter((group) => group.items.length > 0);
}

export function resolveNav(pathname: string): { group: NavGroup | null; item: NavItem | null } {
  let best: { group: NavGroup; item: NavItem } | null = null;
  for (const group of NAV_GROUPS) {
    for (const item of group.items) {
      const matches = pathname === item.href || (item.href !== "/" && pathname.startsWith(`${item.href}/`));
      if (matches && (!best || item.href.length > best.item.href.length)) best = { group, item };
    }
  }
  return best ?? { group: null, item: null };
}
