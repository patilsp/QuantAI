import { z } from "zod";
import { OptionTypeSchema } from "./enums";

export const RiskProfileViewSchema = z.object({
  user_id: z.string().uuid(),
  allocated_capital_inr: z.string(),
  max_daily_loss_inr: z.string(),
  max_risk_per_trade_inr: z.string(),
  max_deployment_pct: z.string(),
  max_trades_per_day: z.number().int(),
  max_concurrent_positions: z.number().int(),
  max_consecutive_losses: z.number().int(),
  manual_halt: z.boolean(),
  updated_at: z.string().datetime(),
});

export const PaperOrderViewSchema = z.object({
  id: z.string().uuid(),
  risk_eval_id: z.string().uuid(),
  instrument: z.string(),
  option_type: OptionTypeSchema,
  strike_price: z.string(),
  expiry_date: z.string(),
  side: z.literal("BUY"),
  product_type: z.literal("INTRADAY"),
  order_action: z.string(),
  qty: z.number().int(),
  fill_price: z.string().nullable(),
  costs_inr: z.string().nullable(),
  status: z.string(),
  idempotency_key: z.string(),
  created_at: z.string().datetime(),
  filled_at: z.string().datetime().nullable(),
});

export const PaperPositionViewSchema = z.object({
  id: z.string().uuid(),
  instrument: z.string(),
  option_type: OptionTypeSchema,
  strike_price: z.string(),
  expiry_date: z.string(),
  qty: z.number().int(),
  avg_entry_price: z.string(),
  stop_loss_price: z.string().nullable(),
  target_price: z.string().nullable(),
  exit_price: z.string().nullable(),
  costs_inr: z.string().nullable(),
  realized_pnl_inr: z.string().nullable(),
  status: z.string(),
  opened_at: z.string().datetime(),
  closed_at: z.string().datetime().nullable(),
});

export const PaperEntryResponseSchema = z.object({
  order: PaperOrderViewSchema,
  position: PaperPositionViewSchema.nullable(),
  risk_eval_id: z.string().uuid(),
  risk_decision: z.string(),
});

export const PaperPositionListResponseSchema = z.object({
  positions: z.array(PaperPositionViewSchema),
});

export const PaperPerformanceResponseSchema = z.object({
  allocated_capital_inr: z.string(),
  currently_deployed_inr: z.string(),
  capital_utilization_pct: z.string(),
  open_positions: z.number().int(),
  closed_trades: z.number().int(),
  realized_pnl_inr: z.string(),
  total_costs_inr: z.string(),
  win_rate_pct: z.string().nullable(),
  expectancy_inr: z.string().nullable(),
  manual_halt: z.boolean(),
});

export type RiskProfileView = z.infer<typeof RiskProfileViewSchema>;
export type PaperPositionView = z.infer<typeof PaperPositionViewSchema>;
export type PaperEntryResponse = z.infer<typeof PaperEntryResponseSchema>;
export type PaperPositionListResponse = z.infer<typeof PaperPositionListResponseSchema>;
export type PaperPerformanceResponse = z.infer<typeof PaperPerformanceResponseSchema>;
