import { z } from "zod";
import { InstrumentSchema } from "./enums";

export const AlertSeveritySchema = z.enum(["critical", "high", "medium", "info"]);
export type AlertSeverity = z.infer<typeof AlertSeveritySchema>;

export const AlertStatusSchema = z.enum([
  "active",
  "fired",
  "suppressed",
  "expired",
  "resolved",
]);
export type AlertStatus = z.infer<typeof AlertStatusSchema>;

export const DeliveryChannelSchema = z.enum([
  "in_app",
  "browser",
  "telegram",
  "email",
]);
export type DeliveryChannel = z.infer<typeof DeliveryChannelSchema>;

export const RuleTypeSchema = z.enum([
  "price",
  "technical",
  "news",
  "volatility",
  "system_health",
]);
export type RuleType = z.infer<typeof RuleTypeSchema>;

export const AlertRuleCreateRequestSchema = z.object({
  name: z.string().min(2).max(120),
  rule_type: RuleTypeSchema,
  instrument: InstrumentSchema.nullable().optional(),
  condition_json: z.record(z.unknown()),
  severity: AlertSeveritySchema.default("medium"),
  channels: z.array(DeliveryChannelSchema).default(["in_app"]),
  cooldown_seconds: z.number().int().min(60).max(86400).default(300),
});
export type AlertRuleCreateRequest = z.infer<typeof AlertRuleCreateRequestSchema>;

export const AlertRuleSummarySchema = z.object({
  id: z.string().uuid(),
  name: z.string(),
  rule_type: RuleTypeSchema,
  instrument: InstrumentSchema.nullable().optional(),
  condition_json: z.record(z.unknown()),
  severity: AlertSeveritySchema,
  channels: z.array(DeliveryChannelSchema),
  cooldown_seconds: z.number().int(),
  enabled: z.boolean(),
  created_at: z.string(),
});
export type AlertRuleSummary = z.infer<typeof AlertRuleSummarySchema>;

export const AlertRuleListResponseSchema = z.object({
  items: z.array(AlertRuleSummarySchema),
});
export type AlertRuleListResponse = z.infer<typeof AlertRuleListResponseSchema>;

export const AlertEventSummarySchema = z.object({
  id: z.string().uuid(),
  rule_id: z.string().uuid(),
  status: AlertStatusSchema,
  severity: AlertSeveritySchema,
  title: z.string(),
  trigger_snapshot_json: z.record(z.unknown()),
  data_quality: z.string(),
  occurred_at: z.string(),
  acknowledged_at: z.string().nullable().optional(),
});
export type AlertEventSummary = z.infer<typeof AlertEventSummarySchema>;

export const AlertEventListResponseSchema = z.object({
  items: z.array(AlertEventSummarySchema),
  next_cursor: z.string().nullable().optional(),
});
export type AlertEventListResponse = z.infer<typeof AlertEventListResponseSchema>;
