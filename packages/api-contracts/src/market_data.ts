import { z } from "zod";
import {
  DataQualitySchema,
  FeedStatusSchema,
  InstrumentSchema,
  OptionTypeSchema,
  SessionPhaseSchema,
} from "./enums";

export const DhanTokenStoreRequestSchema = z.object({
  client_id: z.string().min(2).max(64),
  access_token: z.string().min(16).max(2048),
  ttl_hours: z.number().int().min(1).max(24).default(24),
});
export type DhanTokenStoreRequest = z.infer<typeof DhanTokenStoreRequestSchema>;

export const DhanTokenStatusResponseSchema = z.object({
  provider: z.literal("dhanhq_v2"),
  configured: z.boolean(),
  expires_at_utc: z.string().nullable().optional(),
  is_expired: z.boolean(),
});
export type DhanTokenStatusResponse = z.infer<typeof DhanTokenStatusResponseSchema>;

export const DhanSyncRequestSchema = z.object({
  sync_instruments: z.boolean().default(true),
  sync_candles: z.boolean().default(true),
  lookback_days: z.number().int().min(1).max(30).default(3),
});
export type DhanSyncRequest = z.infer<typeof DhanSyncRequestSchema>;

export const DhanSyncResponseSchema = z.object({
  instruments_parsed: z.number().int(),
  instruments_inserted: z.number().int(),
  candles_synced: z.number().int(),
  candles_skipped_reason: z.string().nullable().optional(),
  synced_at_utc: z.string(),
});
export type DhanSyncResponse = z.infer<typeof DhanSyncResponseSchema>;

export const FeedStatusResponseSchema = z.object({
  feed_status: FeedStatusSchema,
  data_quality: DataQualitySchema,
  session_phase: SessionPhaseSchema,
  clock_skew_ms: z.number().int().nullable().optional(),
  reconnect_count: z.number().int(),
  last_event_utc: z.string().nullable().optional(),
  dhan_token_configured: z.boolean(),
  dhan_token_expires_at_utc: z.string().nullable().optional(),
  dhan_token_expired: z.boolean(),
});
export type FeedStatusResponse = z.infer<typeof FeedStatusResponseSchema>;

export const InstrumentSummarySchema = z.object({
  id: z.string().uuid(),
  exchange: z.string(),
  segment: z.string(),
  security_id: z.string(),
  underlying: InstrumentSchema,
  instrument_type: z.string(),
  trading_symbol: z.string(),
  expiry_date: z.string().nullable().optional(),
  strike_price: z.union([z.string(), z.number()]).nullable().optional(),
  option_type: OptionTypeSchema.nullable().optional(),
  lot_size: z.number().int().nullable().optional(),
  tick_size: z.union([z.string(), z.number()]).nullable().optional(),
  valid_from: z.string(),
});
export type InstrumentSummary = z.infer<typeof InstrumentSummarySchema>;

export const InstrumentListResponseSchema = z.object({
  items: z.array(InstrumentSummarySchema),
  next_cursor: z.string().nullable().optional(),
});
export type InstrumentListResponse = z.infer<typeof InstrumentListResponseSchema>;

export const CandleItemSchema = z.object({
  instrument_id: z.string().uuid(),
  timeframe: z.enum(["1m", "5m", "15m", "1d"]),
  open: z.union([z.string(), z.number()]),
  high: z.union([z.string(), z.number()]),
  low: z.union([z.string(), z.number()]),
  close: z.union([z.string(), z.number()]),
  volume: z.number().int().nullable().optional(),
  open_interest: z.number().int().nullable().optional(),
  candle_exchange_ts: z.string(),
  received_ts: z.string(),
  source: z.string(),
  schema_version: z.number().int(),
});
export type CandleItem = z.infer<typeof CandleItemSchema>;

export const CandleListResponseSchema = z.object({
  instrument_id: z.string().uuid(),
  timeframe: z.enum(["1m", "5m", "15m", "1d"]),
  data_quality: DataQualitySchema,
  items: z.array(CandleItemSchema),
});
export type CandleListResponse = z.infer<typeof CandleListResponseSchema>;
