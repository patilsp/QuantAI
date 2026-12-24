import { queryOptions } from "@tanstack/react-query";
import { quantApiClient } from "@/lib/api-client";

/**
 * Centralised query keys + options. Keys intentionally match the literals already used by
 * individual pages so every observer of the same data shares one cache entry and one poll.
 * Polling stops automatically while the tab is hidden (refetchIntervalInBackground is false).
 */
export const queryKeys = {
  authMe: ["auth-me"],
  feedStatus: ["market-feed-status"],
  systemInfo: ["system-info"],
  healthReady: ["health-ready"],
  marketOverview: ["intelligence-overview"],
  agentRuns: ["agent-runs"],
  agentAssessments: ["agent-assessments"],
  agentApprovals: ["agent-approvals"],
  alertEvents: ["alert-events"],
  paperPositions: ["paper-positions"],
  paperPerformance: ["paper-performance"],
  journal: ["trade-journal"],
} as const;

export const authMeQuery = () =>
  queryOptions({
    queryKey: queryKeys.authMe,
    queryFn: quantApiClient.getMe,
    staleTime: 60_000,
    retry: false,
  });

export const feedStatusQuery = () =>
  queryOptions({
    queryKey: queryKeys.feedStatus,
    queryFn: quantApiClient.getFeedStatus,
    staleTime: 10_000,
    refetchInterval: 20_000,
    retry: false,
  });

export const systemInfoQuery = () =>
  queryOptions({
    queryKey: queryKeys.systemInfo,
    queryFn: quantApiClient.getSystemInfo,
    staleTime: 5 * 60_000,
  });

export const marketOverviewQuery = () =>
  queryOptions({
    queryKey: queryKeys.marketOverview,
    queryFn: quantApiClient.getMarketOverview,
    staleTime: 15_000,
    refetchInterval: 30_000,
    retry: false,
  });

/**
 * Active runs are polled quickly when young and back off as they age; idle polling is slow.
 * A run still "active" after 10 minutes is treated as stuck and stops being fast-polled.
 */
export const agentRunsQuery = () =>
  queryOptions({
    queryKey: queryKeys.agentRuns,
    queryFn: quantApiClient.listAgentRuns,
    staleTime: 10_000,
    retry: false,
    refetchInterval: (query) => {
      const active = query.state.data?.runs.filter((run) => run.status === "queued" || run.status === "running") ?? [];
      if (active.length === 0) return 60_000;
      const oldestStart = Math.min(...active.map((run) => Date.parse(run.started_at)));
      const ageMs = Date.now() - oldestStart;
      if (ageMs > 10 * 60_000) return 60_000;
      return Math.min(15_000, Math.max(2_000, Math.round(ageMs / 4)));
    },
  });

export const agentAssessmentsQuery = () =>
  queryOptions({
    queryKey: queryKeys.agentAssessments,
    queryFn: () => quantApiClient.listAgentAssessments(),
    staleTime: 30_000,
    refetchInterval: 60_000,
    retry: false,
  });

export const agentApprovalsQuery = () =>
  queryOptions({
    queryKey: queryKeys.agentApprovals,
    queryFn: () => quantApiClient.listAgentApprovals(),
    staleTime: 15_000,
    refetchInterval: 30_000,
    retry: false,
  });

export const alertEventsQuery = () =>
  queryOptions({
    queryKey: queryKeys.alertEvents,
    queryFn: quantApiClient.listAlertEvents,
    staleTime: 15_000,
    refetchInterval: 30_000,
    retry: false,
  });

export const paperPositionsQuery = () =>
  queryOptions({
    queryKey: queryKeys.paperPositions,
    queryFn: quantApiClient.listPaperPositions,
    staleTime: 15_000,
    refetchInterval: 30_000,
    retry: false,
  });

export const paperPerformanceQuery = () =>
  queryOptions({
    queryKey: queryKeys.paperPerformance,
    queryFn: quantApiClient.getPaperPerformance,
    staleTime: 15_000,
    refetchInterval: 30_000,
    retry: false,
  });

export const journalQuery = () =>
  queryOptions({
    queryKey: queryKeys.journal,
    queryFn: quantApiClient.listJournalEntries,
    staleTime: 60_000,
    retry: false,
  });
