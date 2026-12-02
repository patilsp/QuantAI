import { z } from "zod";
import { DataQualitySchema, InstrumentSchema, SessionPhaseSchema } from "./enums";

const DecimalLikeSchema = z.union([z.string(), z.number()]);

export const TimeframeTrendSchema = z.object({
  timeframe: z.enum(["1m", "5m", "15m", "1d"]),
  direction: z.enum(["bullish", "bearish", "neutral", "insufficient_data"]),
  last_close: DecimalLikeSchema.nullable().optional(),
  ema_fast: DecimalLikeSchema.nullable().optional(),
  ema_slow: DecimalLikeSchema.nullable().optional(),
});
export type TimeframeTrend = z.infer<typeof TimeframeTrendSchema>;

export const SwingPointSchema = z.object({
  exchange_ts: z.string(),
  kind: z.enum(["swing_high", "swing_low"]),
  price: DecimalLikeSchema,
});
export type SwingPoint = z.infer<typeof SwingPointSchema>;

export const InstrumentIntelligenceResponseSchema = z.object({
  instrument: InstrumentSchema,
  trade_date_ist: z.string(),
  data_quality: DataQualitySchema,
  session_phase: SessionPhaseSchema,
  spot_close: DecimalLikeSchema.nullable().optional(),
  day_change: DecimalLikeSchema.nullable().optional(),
  day_change_pct: DecimalLikeSchema.nullable().optional(),
  session_vwap: DecimalLikeSchema.nullable().optional(),
  vwap_reason: z.string().nullable().optional(),
  prev_day_high: DecimalLikeSchema.nullable().optional(),
  prev_day_low: DecimalLikeSchema.nullable().optional(),
  prev_day_close: DecimalLikeSchema.nullable().optional(),
  or_15m_high: DecimalLikeSchema.nullable().optional(),
  or_15m_low: DecimalLikeSchema.nullable().optional(),
  or_30m_high: DecimalLikeSchema.nullable().optional(),
  or_30m_low: DecimalLikeSchema.nullable().optional(),
  or_15m_state: z.enum(["above", "below", "inside", "unknown"]),
  ema_9: DecimalLikeSchema.nullable().optional(),
  ema_21: DecimalLikeSchema.nullable().optional(),
  atr_14: DecimalLikeSchema.nullable().optional(),
  rsi_14: DecimalLikeSchema.nullable().optional(),
  mtf_consensus: z.enum([
    "aligned_bullish",
    "aligned_bearish",
    "mixed",
    "insufficient_data",
  ]),
  mtf_timeframes: z.array(TimeframeTrendSchema),
  recent_swings: z.array(SwingPointSchema),
  computed_at_utc: z.string(),
});
export type InstrumentIntelligenceResponse = z.infer<
  typeof InstrumentIntelligenceResponseSchema
>;

export const VixContextResponseSchema = z.object({
  instrument: z.literal("INDIAVIX"),
  context_only: z.literal(true),
  data_quality: DataQualitySchema,
  session_phase: SessionPhaseSchema,
  spot_close: DecimalLikeSchema.nullable().optional(),
  prev_day_close: DecimalLikeSchema.nullable().optional(),
  day_change: DecimalLikeSchema.nullable().optional(),
  day_change_pct: DecimalLikeSchema.nullable().optional(),
  regime: z.enum(["low", "normal", "elevated", "high", "unknown"]),
  computed_at_utc: z.string(),
});
export type VixContextResponse = z.infer<typeof VixContextResponseSchema>;

export const MarketOverviewResponseSchema = z.object({
  trade_date_ist: z.string(),
  data_quality: DataQualitySchema,
  session_phase: SessionPhaseSchema,
  nifty: InstrumentIntelligenceResponseSchema,
  banknifty: InstrumentIntelligenceResponseSchema,
  indiavix: VixContextResponseSchema,
  computed_at_utc: z.string(),
});
export type MarketOverviewResponse = z.infer<typeof MarketOverviewResponseSchema>;
