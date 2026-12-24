import type { AgentName } from "@quant-ai/api-contracts";
import type { AssistantTab } from "@/components/providers/workspace-provider";

export interface AssistantAction {
  id: string;
  label: string;
  description: string;
  /** Runs this agent through the existing validated run workflow. */
  agent?: AgentName;
  /** Navigates instead of running an agent. */
  href?: string;
  /** Switches assistant tab instead of running an agent. */
  tab?: AssistantTab;
  /** Route prefixes where the action is contextually relevant. "*" = everywhere. */
  routes: readonly string[];
}

export const ASSISTANT_ACTIONS: readonly AssistantAction[] = [
  {
    id: "analyze-market",
    label: "Analyze current market",
    description: "Chief Market Analyst briefing for the selected instrument.",
    agent: "chief_market_analyst",
    routes: ["*"],
  },
  {
    id: "technical",
    label: "Review technical structure",
    description: "Indicators, VWAP, and multi-timeframe trend.",
    agent: "technical_analyst_agent",
    routes: ["/", "/market", "/analytics"],
  },
  {
    id: "options",
    label: "Explain option chain",
    description: "PCR, ATM IV, and max pain from the latest snapshot.",
    agent: "options_analyst_agent",
    routes: ["/analytics", "/market", "/paper"],
  },
  {
    id: "news",
    label: "Summarize market news",
    description: "Verified headlines and their likely market impact.",
    agent: "news_intelligence_agent",
    routes: ["/news", "/", "/market", "/alerts"],
  },
  {
    id: "research",
    label: "Draft research hypothesis",
    description: "Offline backtest hypothesis. Needs human review before use.",
    agent: "strategy_research_agent",
    routes: ["/research", "/agents"],
  },
  {
    id: "risk",
    label: "Review risk controls",
    description: "Open the deterministic Risk Guardian profile and limits.",
    href: "/paper",
    routes: ["/paper", "/", "/alerts", "/journal"],
  },
  {
    id: "engineering",
    label: "Check system health",
    description: "Read-only review of feed, database, and cache telemetry.",
    agent: "engineering_maintenance_agent",
    routes: ["/system"],
  },
  {
    id: "approvals",
    label: "Open pending approvals",
    description: "Review agent proposals waiting for your decision.",
    tab: "approvals",
    routes: ["*"],
  },
];

export function actionMatchesRoute(action: AssistantAction, route: string): boolean {
  return action.routes.some((prefix) => {
    if (prefix === "*") return true;
    if (prefix === "/") return route === "/";
    return route === prefix || route.startsWith(`${prefix}/`);
  });
}

export function partitionActions(route: string): { relevant: AssistantAction[]; other: AssistantAction[] } {
  const relevant: AssistantAction[] = [];
  const other: AssistantAction[] = [];
  for (const action of ASSISTANT_ACTIONS) {
    (actionMatchesRoute(action, route) ? relevant : other).push(action);
  }
  return { relevant, other };
}
