import { z } from "zod";
import { OptionTypeSchema } from "./enums";

export const UnderlyingSchema = z.enum(["NIFTY", "BANKNIFTY"]);

export const ExpiryListResponseSchema = z.object({
  underlying: UnderlyingSchema,
  expiries: z.array(z.string()),
});

export const OptionContractQuoteViewSchema = z.object({
  strike_price: z.string(),
  option_type: OptionTypeSchema,
  ltp: z.string().nullable(),
  bid: z.string().nullable(),
  ask: z.string().nullable(),
  spread_pct: z.string().nullable(),
  volume: z.number().int().nullable(),
  oi: z.number().int().nullable(),
  oi_change: z.number().int().nullable(),
  iv: z.string().nullable(),
  delta: z.string().nullable(),
  gamma: z.string().nullable(),
  theta: z.string().nullable(),
  vega: z.string().nullable(),
  is_liquid: z.boolean(),
});

export const ExpiryRiskViewSchema = z.object({
  is_expiry_day: z.boolean(),
  days_to_expiry: z.number().int(),
  is_past_square_off_cutoff: z.boolean(),
  gamma_risk_elevated: z.boolean(),
  note: z.string(),
});

export const OptionChainResponseSchema = z.object({
  underlying: UnderlyingSchema,
  expiry_date: z.string().nullable(),
  spot_price: z.string().nullable(),
  snapshot_exchange_ts: z.string().datetime().nullable(),
  received_ts: z.string().datetime().nullable(),
  atm_strike: z.string().nullable(),
  atm_straddle_price: z.string().nullable(),
  implied_move_pct: z.string().nullable(),
  pcr_oi: z.string().nullable(),
  pcr_volume: z.string().nullable(),
  max_pain_strike: z.string().nullable(),
  call_oi_wall: z.string().nullable(),
  put_oi_wall: z.string().nullable(),
  data_quality: z.string(),
  expiry_risk: ExpiryRiskViewSchema.nullable(),
  quotes: z.array(OptionContractQuoteViewSchema),
});

export const BuyCandidateViewSchema = z.object({
  strike_price: z.string(),
  option_type: OptionTypeSchema,
  side: z.literal("BUY"),
  product_type: z.literal("INTRADAY"),
  moneyness_bucket: z.enum(["near_itm", "atm", "near_otm"]),
  ltp: z.string(),
  spread_pct: z.string(),
  oi: z.number().int(),
  volume: z.number().int(),
  iv: z.string().nullable(),
  delta: z.string().nullable(),
  score: z.string(),
});

export const BuyCandidatesResponseSchema = z.object({
  underlying: UnderlyingSchema,
  option_type: OptionTypeSchema,
  expiry_date: z.string().nullable(),
  spot_price: z.string().nullable(),
  data_quality: z.string(),
  candidates: z.array(BuyCandidateViewSchema),
});

export type ExpiryListResponse = z.infer<typeof ExpiryListResponseSchema>;
export type OptionContractQuoteView = z.infer<typeof OptionContractQuoteViewSchema>;
export type OptionChainResponse = z.infer<typeof OptionChainResponseSchema>;
export type BuyCandidateView = z.infer<typeof BuyCandidateViewSchema>;
export type BuyCandidatesResponse = z.infer<typeof BuyCandidatesResponseSchema>;
