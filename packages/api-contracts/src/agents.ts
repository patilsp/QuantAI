import { z } from "zod";

export const AgentNameSchema = z.enum([
  "chief_market_analyst",
  "news_intelligence_agent",
  "technical_analyst_agent",
  "options_analyst_agent",
  "strategy_research_agent",
  "engineering_maintenance_agent",
]);

export const AssessmentVerdictSchema = z.enum([
  "bullish",
  "bearish",
  "neutral",
  "no_signal",
  "insufficient_data",
]);

export const ConfidenceBandSchema = z.enum(["low", "medium", "high", "none"]);

export const AgentRunStatusSchema = z.enum([
  "queued",
  "running",
  "succeeded",
  "failed",
  "timed_out",
  "cancelled",
]);

export const ApprovalStatusSchema = z.enum([
  "pending_review",
  "approved_by_human",
  "rejected_by_human",
  "expired",
]);

export const RunBriefingRequestSchema = z.object({
  agent_name: AgentNameSchema.default("chief_market_analyst"),
  instrument: z.enum(["NIFTY", "BANKNIFTY"]).default("NIFTY"),
  trigger_type: z.enum(["manual", "scheduled", "event"]).default("manual"),
  execute_now: z.boolean().default(true),
});

export const MarketAssessmentViewSchema = z.object({
  id: z.string().uuid(),
  agent_run_id: z.string().uuid(),
  instrument: z.string(),
  verdict: AssessmentVerdictSchema,
  confidence_band: ConfidenceBandSchema,
  summary: z.string(),
  evidence_json: z.record(z.unknown()),
  data_quality: z.string(),
  created_at: z.string().datetime(),
});

export const AgentApprovalViewSchema = z.object({
  id: z.string().uuid(),
  agent_run_id: z.string().uuid(),
  proposal_type: z.string(),
  payload_json: z.record(z.unknown()),
  status: ApprovalStatusSchema,
  reviewed_by: z.string().uuid().nullable(),
  reviewed_at: z.string().datetime().nullable(),
  review_note: z.string().nullable(),
  created_at: z.string().datetime(),
});

export const AgentRunViewSchema = z.object({
  id: z.string().uuid(),
  user_id: z.string().uuid(),
  agent_name: z.string(),
  trigger_type: z.string(),
  status: AgentRunStatusSchema,
  model_id: z.string(),
  prompt_version: z.string(),
  input_snapshot_hash: z.string(),
  token_input: z.number().int().nullable(),
  token_output: z.number().int().nullable(),
  latency_ms: z.number().int().nullable(),
  error_code: z.string().nullable(),
  started_at: z.string().datetime(),
  completed_at: z.string().datetime().nullable(),
});

export const AgentRunDetailViewSchema = z.object({
  run: AgentRunViewSchema,
  assessments: z.array(MarketAssessmentViewSchema),
  approvals: z.array(AgentApprovalViewSchema),
});

export const AgentObservabilitySummarySchema = z.object({
  total_runs: z.number().int(),
  succeeded_runs: z.number().int(),
  failed_runs: z.number().int(),
  avg_latency_ms: z.number().int().nullable(),
  tokens_used_today: z.number().int(),
  daily_token_budget: z.number().int(),
  pending_approvals: z.number().int(),
});

export const AgentRunListResponseSchema = z.object({
  runs: z.array(AgentRunViewSchema),
  observability: AgentObservabilitySummarySchema,
});

export const AssessmentListResponseSchema = z.object({
  assessments: z.array(MarketAssessmentViewSchema),
  next_cursor: z.string().nullable(),
});

export const ApprovalListResponseSchema = z.object({
  approvals: z.array(AgentApprovalViewSchema),
});

export const ApprovalDecisionRequestSchema = z.object({
  decision: z.enum(["approved_by_human", "rejected_by_human"]),
  review_note: z.string().max(1000).optional(),
});

export type AgentName = z.infer<typeof AgentNameSchema>;
export type AssessmentVerdict = z.infer<typeof AssessmentVerdictSchema>;
export type RunBriefingRequest = z.infer<typeof RunBriefingRequestSchema>;
export type MarketAssessmentView = z.infer<typeof MarketAssessmentViewSchema>;
export type AgentApprovalView = z.infer<typeof AgentApprovalViewSchema>;
export type AgentRunView = z.infer<typeof AgentRunViewSchema>;
export type AgentRunDetailView = z.infer<typeof AgentRunDetailViewSchema>;
export type AgentObservabilitySummary = z.infer<typeof AgentObservabilitySummarySchema>;
export type AgentRunListResponse = z.infer<typeof AgentRunListResponseSchema>;
export type AssessmentListResponse = z.infer<typeof AssessmentListResponseSchema>;
export type ApprovalListResponse = z.infer<typeof ApprovalListResponseSchema>;
export type ApprovalDecisionRequest = z.infer<typeof ApprovalDecisionRequestSchema>;
