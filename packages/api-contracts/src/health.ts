import { z } from "zod";
import {
  InstrumentSchema,
  ProductTypeSchema,
  SessionPhaseSchema,
  SideSchema,
} from "./enums";

export const DependencyCheckSchema = z.object({
  status: z.enum(["up", "down"]),
  latency_ms: z.number().nullable().optional(),
  error: z.string().nullable().optional(),
});
export type DependencyCheck = z.infer<typeof DependencyCheckSchema>;

export const LivenessResponseSchema = z.object({
  status: z.literal("ok"),
  service: z.string(),
  version: z.string(),
  environment: z.string(),
  timestamp_utc: z.string(),
});
export type LivenessResponse = z.infer<typeof LivenessResponseSchema>;

export const ReadinessResponseSchema = z.object({
  status: z.enum(["ready", "degraded"]),
  service: z.string(),
  version: z.string(),
  timestamp_utc: z.string(),
  dependencies: z.record(DependencyCheckSchema),
});
export type ReadinessResponse = z.infer<typeof ReadinessResponseSchema>;

export const GovernanceSummarySchema = z.object({
  live_trading_enabled: z.literal(false),
  order_placement_available: z.literal(false),
  public_registration_enabled: z.literal(false),
  execution_mode: z.literal("manual_only"),
  allowed_side: SideSchema,
  allowed_product_type: ProductTypeSchema,
  broker: z.literal("DhanHQ API v2 (read-only planned)"),
});
export type GovernanceSummary = z.infer<typeof GovernanceSummarySchema>;

export const SystemInfoResponseSchema = z.object({
  app_name: z.string(),
  version: z.string(),
  environment: z.string(),
  timezone: z.string(),
  server_time_utc: z.string(),
  server_time_ist: z.string(),
  market_session_phase: SessionPhaseSchema,
  initial_capital_inr: z.union([z.string(), z.number()]),
  allowed_instruments: z.array(InstrumentSchema),
  governance: GovernanceSummarySchema,
});
export type SystemInfoResponse = z.infer<typeof SystemInfoResponseSchema>;
