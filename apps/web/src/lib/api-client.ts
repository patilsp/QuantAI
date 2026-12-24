import {
  AdminUserListResponseSchema,
  AgentApprovalViewSchema,
  AgentRunDetailViewSchema,
  AgentRunListResponseSchema,
  AlertEventListResponseSchema,
  AlertEventSummarySchema,
  AlertRuleListResponseSchema,
  AlertRuleSummarySchema,
  ApprovalListResponseSchema,
  AssessmentListResponseSchema,
  BuyCandidatesResponseSchema,
  DatasetListResponseSchema,
  DhanSyncResponseSchema,
  DhanTokenStatusResponseSchema,
  EngineeringTaskListResponseSchema,
  EngineeringTaskViewSchema,
  ErrorEnvelopeSchema,
  ExperimentDetailResponseSchema,
  ExperimentListResponseSchema,
  ExpiryListResponseSchema,
  FeedStatusResponseSchema,
  InstrumentIntelligenceResponseSchema,
  InstrumentListResponseSchema,
  JournalEntryViewSchema,
  JournalListResponseSchema,
  LivenessResponseSchema,
  LoginResponseSchema,
  LogoutResponseSchema,
  MarketOverviewResponseSchema,
  MeResponseSchema,
  NewsItemListResponseSchema,
  NewsSourceListResponseSchema,
  NewsSyncResponseSchema,
  OptionChainResponseSchema,
  PaperEntryResponseSchema,
  PaperPerformanceResponseSchema,
  PaperPositionListResponseSchema,
  PaperPositionViewSchema,
  ProfileSummarySchema,
  ReadinessResponseSchema,
  RiskProfileViewSchema,
  StrategyListResponseSchema,
  SystemInfoResponseSchema,
  UserSummarySchema,
  VixContextResponseSchema,
  type AdminCreateUserRequest,
  type AdminUpdateUserRequest,
  type AdminUserListResponse,
  type AgentApprovalView,
  type AgentRunDetailView,
  type AgentRunListResponse,
  type AlertEventListResponse,
  type AlertEventSummary,
  type AlertRuleCreateRequest,
  type AlertRuleListResponse,
  type AlertRuleSummary,
  type ApprovalDecisionRequest,
  type ApprovalListResponse,
  type AssessmentListResponse,
  type BuyCandidatesResponse,
  type CreateExperimentRequest,
  type DatasetListResponse,
  type DhanSyncRequest,
  type DhanSyncResponse,
  type DhanTokenStatusResponse,
  type DhanTokenStoreRequest,
  type EngineeringTaskListResponse,
  type EngineeringTaskView,
  type ExperimentDetailResponse,
  type ExperimentListResponse,
  type ExpiryListResponse,
  type FeedStatusResponse,
  type InstrumentIntelligenceResponse,
  type InstrumentListResponse,
  type JournalEntryView,
  type JournalListResponse,
  type LivenessResponse,
  type LoginRequest,
  type LoginResponse,
  type LogoutResponse,
  type MarketOverviewResponse,
  type MeResponse,
  type NewsItemListResponse,
  type NewsSourceListResponse,
  type NewsSyncResponse,
  type OptionChainResponse,
  type PaperEntryResponse,
  type PaperPerformanceResponse,
  type PaperPositionListResponse,
  type PaperPositionView,
  type ProfileSummary,
  type RiskProfileView,
  type RunBriefingRequest,
  type StrategyListResponse,
  type ProfileUpdateRequest,
  type ReadinessResponse,
  type SystemInfoResponse,
  type UserSummary,
  type VixContextResponse,
} from "@quant-ai/api-contracts";
import { z } from "zod";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

const DEFAULT_TIMEOUT_MS = 10_000;

export class ApiClientError extends Error {
  readonly status: number;
  readonly code: string;
  readonly requestId: string | null;

  constructor(
    message: string,
    options: { status: number; code: string; requestId: string | null },
  ) {
    super(message);
    this.name = "ApiClientError";
    this.status = options.status;
    this.code = options.code;
    this.requestId = options.requestId;
  }
}

async function fetchJson<T>(
  path: string,
  schema: z.ZodType<T>,
  options: {
    method?: "GET" | "POST" | "PATCH" | "DELETE";
    body?: unknown;
    headers?: Record<string, string>;
    allowNonOk?: boolean;
  } = {},
): Promise<T> {
  const { method = "GET", body, headers, allowNonOk = false } = options;
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method,
    headers: {
      Accept: "application/json",
      ...(body !== undefined ? { "Content-Type": "application/json" } : {}),
      ...(headers ?? {}),
    },
    body: body !== undefined ? JSON.stringify(body) : undefined,
    credentials: "include",
    cache: "no-store",
    signal: AbortSignal.timeout(DEFAULT_TIMEOUT_MS),
  });

  const raw: unknown = await response.json();

  if (!response.ok && !allowNonOk) {
    const parsedError = ErrorEnvelopeSchema.safeParse(raw);
    if (parsedError.success) {
      throw new ApiClientError(parsedError.data.error.message, {
        status: response.status,
        code: parsedError.data.error.code,
        requestId: parsedError.data.error.request_id,
      });
    }
    throw new ApiClientError(
      `API request failed (${response.status}) for ${path}`,
      {
        status: response.status,
        code: "HTTP_ERROR",
        requestId: response.headers.get("X-Request-Id"),
      },
    );
  }

  return schema.parse(raw);
}

export const quantApiClient = {
  getLiveness: (): Promise<LivenessResponse> =>
    fetchJson("/api/v1/health/live", LivenessResponseSchema),

  getReadiness: (): Promise<ReadinessResponse> =>
    fetchJson("/api/v1/health/ready", ReadinessResponseSchema, {
      allowNonOk: true,
    }),

  getSystemInfo: (): Promise<SystemInfoResponse> =>
    fetchJson("/api/v1/system/info", SystemInfoResponseSchema),

  login: (payload: LoginRequest): Promise<LoginResponse> =>
    fetchJson("/api/v1/auth/login", LoginResponseSchema, {
      method: "POST",
      body: payload,
    }),

  logout: (): Promise<LogoutResponse> =>
    fetchJson("/api/v1/auth/logout", LogoutResponseSchema, {
      method: "POST",
    }),

  getMe: (): Promise<MeResponse> =>
    fetchJson("/api/v1/auth/me", MeResponseSchema),

  getProfile: (): Promise<ProfileSummary> =>
    fetchJson("/api/v1/profile", ProfileSummarySchema),

  updateProfile: (payload: ProfileUpdateRequest): Promise<ProfileSummary> =>
    fetchJson("/api/v1/profile", ProfileSummarySchema, {
      method: "PATCH",
      body: payload,
    }),

  listAdminUsers: (): Promise<AdminUserListResponse> =>
    fetchJson("/api/v1/admin/users", AdminUserListResponseSchema),

  createAdminUser: (payload: AdminCreateUserRequest): Promise<UserSummary> =>
    fetchJson("/api/v1/admin/users", UserSummarySchema, {
      method: "POST",
      body: payload,
    }),

  updateAdminUser: (
    userId: string,
    payload: AdminUpdateUserRequest,
  ): Promise<UserSummary> =>
    fetchJson(`/api/v1/admin/users/${userId}`, UserSummarySchema, {
      method: "PATCH",
      body: payload,
    }),

  getFeedStatus: (): Promise<FeedStatusResponse> =>
    fetchJson("/api/v1/market/feed/status", FeedStatusResponseSchema),

  listInstruments: (): Promise<InstrumentListResponse> =>
    fetchJson("/api/v1/market/instruments", InstrumentListResponseSchema),

  upsertDhanToken: (
    payload: DhanTokenStoreRequest,
  ): Promise<DhanTokenStatusResponse> =>
    fetchJson("/api/v1/admin/dhan/token", DhanTokenStatusResponseSchema, {
      method: "POST",
      body: payload,
    }),

  triggerDhanSync: (
    payload: Partial<DhanSyncRequest> = {},
  ): Promise<DhanSyncResponse> =>
    fetchJson("/api/v1/admin/dhan/sync", DhanSyncResponseSchema, {
      method: "POST",
      body: {
        sync_instruments: payload.sync_instruments ?? true,
        sync_candles: payload.sync_candles ?? true,
        lookback_days: payload.lookback_days ?? 3,
      },
    }),

  getMarketOverview: (): Promise<MarketOverviewResponse> =>
    fetchJson("/api/v1/intelligence/overview", MarketOverviewResponseSchema),

  getInstrumentIntelligence: (
    instrument: "NIFTY" | "BANKNIFTY",
  ): Promise<InstrumentIntelligenceResponse> =>
    fetchJson(
      `/api/v1/intelligence/${instrument}`,
      InstrumentIntelligenceResponseSchema,
    ),

  getVixContext: (): Promise<VixContextResponse> =>
    fetchJson("/api/v1/intelligence/vix", VixContextResponseSchema),

  listNews: (params?: {
    instrument?: string;
    impact_level?: string;
  }): Promise<NewsItemListResponse> => {
    const query = new URLSearchParams();
    if (params?.instrument) query.set("instrument", params.instrument);
    if (params?.impact_level) query.set("impact_level", params.impact_level);
    const suffix = query.toString() ? `?${query.toString()}` : "";
    return fetchJson(`/api/v1/news${suffix}`, NewsItemListResponseSchema);
  },

  listNewsSources: (): Promise<NewsSourceListResponse> =>
    fetchJson("/api/v1/news/sources", NewsSourceListResponseSchema),

  triggerNewsSync: (): Promise<NewsSyncResponse> =>
    fetchJson("/api/v1/admin/news/sync", NewsSyncResponseSchema, {
      method: "POST",
    }),

  listAlertRules: (): Promise<AlertRuleListResponse> =>
    fetchJson("/api/v1/alerts/rules", AlertRuleListResponseSchema),

  createAlertRule: (payload: AlertRuleCreateRequest): Promise<AlertRuleSummary> =>
    fetchJson("/api/v1/alerts/rules", AlertRuleSummarySchema, {
      method: "POST",
      body: payload,
    }),

  listAlertEvents: (): Promise<AlertEventListResponse> =>
    fetchJson("/api/v1/alerts/events", AlertEventListResponseSchema),

  acknowledgeAlertEvent: (eventId: string): Promise<AlertEventSummary> =>
    fetchJson(`/api/v1/alerts/events/${eventId}/acknowledge`, AlertEventSummarySchema, {
      method: "POST",
    }),

  runAgentBriefing: (
    payload: Partial<RunBriefingRequest>,
  ): Promise<AgentRunDetailView> =>
    fetchJson("/api/v1/agents/briefings/run", AgentRunDetailViewSchema, {
      method: "POST",
      body: payload,
    }),

  listAgentRuns: (): Promise<AgentRunListResponse> =>
    fetchJson("/api/v1/agents/runs", AgentRunListResponseSchema),

  listAgentAssessments: (instrument?: string): Promise<AssessmentListResponse> => {
    const suffix = instrument ? `?instrument=${encodeURIComponent(instrument)}` : "";
    return fetchJson(`/api/v1/agents/assessments${suffix}`, AssessmentListResponseSchema);
  },

  listAgentApprovals: (status?: string): Promise<ApprovalListResponse> => {
    const suffix = status ? `?status=${encodeURIComponent(status)}` : "";
    return fetchJson(`/api/v1/agents/approvals${suffix}`, ApprovalListResponseSchema);
  },

  decideAgentApproval: (
    approvalId: string,
    payload: ApprovalDecisionRequest,
  ): Promise<AgentApprovalView> =>
    fetchJson(`/api/v1/agents/approvals/${approvalId}/decision`, AgentApprovalViewSchema, {
      method: "POST",
      body: payload,
    }),

  getOptionExpiries: (underlying: "NIFTY" | "BANKNIFTY"): Promise<ExpiryListResponse> =>
    fetchJson(`/api/v1/options/${underlying}/expiries`, ExpiryListResponseSchema),

  getOptionChain: (
    underlying: "NIFTY" | "BANKNIFTY",
    expiry?: string,
  ): Promise<OptionChainResponse> => {
    const suffix = expiry ? `?expiry=${encodeURIComponent(expiry)}` : "";
    return fetchJson(`/api/v1/options/${underlying}/chain${suffix}`, OptionChainResponseSchema);
  },

  getOptionBuyCandidates: (
    underlying: "NIFTY" | "BANKNIFTY",
    optionType: "CE" | "PE",
    expiry?: string,
  ): Promise<BuyCandidatesResponse> => {
    const params = new URLSearchParams({ option_type: optionType });
    if (expiry) params.set("expiry", expiry);
    return fetchJson(
      `/api/v1/options/${underlying}/candidates?${params.toString()}`,
      BuyCandidatesResponseSchema,
    );
  },

  listResearchStrategies: (): Promise<StrategyListResponse> =>
    fetchJson("/api/v1/research/strategies", StrategyListResponseSchema),

  listResearchDatasets: (): Promise<DatasetListResponse> =>
    fetchJson("/api/v1/research/datasets", DatasetListResponseSchema),

  listResearchExperiments: (): Promise<ExperimentListResponse> =>
    fetchJson("/api/v1/research/experiments", ExperimentListResponseSchema),

  createResearchExperiment: (
    payload: Partial<CreateExperimentRequest> & { strategy_name: string; dataset_id: string },
  ): Promise<ExperimentDetailResponse> =>
    fetchJson("/api/v1/research/experiments", ExperimentDetailResponseSchema, {
      method: "POST",
      body: payload,
    }),

  getRiskProfile: (): Promise<RiskProfileView> =>
    fetchJson("/api/v1/risk/profile", RiskProfileViewSchema),

  updateRiskProfile: (payload: Record<string, unknown>): Promise<RiskProfileView> =>
    fetchJson("/api/v1/risk/profile", RiskProfileViewSchema, {
      method: "PATCH",
      body: payload,
    }),

  submitPaperEntry: (
    payload: Record<string, unknown>,
    idempotencyKey: string,
  ): Promise<PaperEntryResponse> =>
    fetchJson("/api/v1/paper/entries", PaperEntryResponseSchema, {
      method: "POST",
      body: payload,
      headers: { "Idempotency-Key": idempotencyKey },
    }),

  listPaperPositions: (): Promise<PaperPositionListResponse> =>
    fetchJson("/api/v1/paper/positions", PaperPositionListResponseSchema),

  closePaperPosition: (
    positionId: string,
    exitReferencePrice: number,
  ): Promise<PaperPositionView> =>
    fetchJson(`/api/v1/paper/positions/${positionId}/close`, PaperPositionViewSchema, {
      method: "POST",
      body: { exit_reference_price: exitReferencePrice },
    }),

  getPaperPerformance: (): Promise<PaperPerformanceResponse> =>
    fetchJson("/api/v1/paper/performance", PaperPerformanceResponseSchema),

  listJournalEntries: (): Promise<JournalListResponse> =>
    fetchJson("/api/v1/journal", JournalListResponseSchema),

  createJournalEntry: (payload: Record<string, unknown>): Promise<JournalEntryView> =>
    fetchJson("/api/v1/journal", JournalEntryViewSchema, {
      method: "POST",
      body: payload,
    }),

  listEngineeringTasks: (): Promise<EngineeringTaskListResponse> =>
    fetchJson("/api/v1/admin/engineering/tasks", EngineeringTaskListResponseSchema),

  decideEngineeringTask: (
    taskId: string,
    decision: "approved" | "rejected",
    note?: string,
  ): Promise<EngineeringTaskView> =>
    fetchJson(`/api/v1/admin/engineering/tasks/${taskId}/decision`, EngineeringTaskViewSchema, {
      method: "POST",
      body: { decision, note },
    }),
};
