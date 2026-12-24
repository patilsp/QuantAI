import type { AgentName } from "@quant-ai/api-contracts";

/** User-facing labels. Summaries are taken from what each agent's prompt/implementation actually does. */
export const AGENT_META: Record<AgentName, { label: string; summary: string }> = {
  chief_market_analyst: {
    label: "Chief Market Analyst",
    summary: "Synthesizes technical, news, and options inputs into an advisory briefing.",
  },
  technical_analyst_agent: {
    label: "Technical Analyst",
    summary: "Reviews deterministic indicators and multi-timeframe structure.",
  },
  news_intelligence_agent: {
    label: "News Intelligence",
    summary: "Summarizes verified market news and its likely impact.",
  },
  options_analyst_agent: {
    label: "Options Analyst",
    summary: "Reads the option-chain snapshot: PCR, ATM IV, and max pain.",
  },
  strategy_research_agent: {
    label: "Strategy Research",
    summary: "Drafts offline research hypotheses for backtesting. Human review required.",
  },
  engineering_maintenance_agent: {
    label: "Engineering Maintenance",
    summary: "Read-only review of system health telemetry.",
  },
};

export function agentLabel(name: string): string {
  return name in AGENT_META ? AGENT_META[name as AgentName].label : name;
}
