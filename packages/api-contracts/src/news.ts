import { z } from "zod";

export const SourceTierSchema = z.enum(["official", "tier1_wire", "secondary"]);
export type SourceTier = z.infer<typeof SourceTierSchema>;

export const ImpactLevelSchema = z.enum(["high", "medium", "low", "unknown"]);
export type ImpactLevel = z.infer<typeof ImpactLevelSchema>;

export const VerificationStatusSchema = z.enum([
  "verified_official",
  "corroborated",
  "unverified",
]);
export type VerificationStatus = z.infer<typeof VerificationStatusSchema>;

export const NewsSourceSummarySchema = z.object({
  id: z.string().uuid(),
  name: z.string(),
  source_tier: SourceTierSchema,
  base_url: z.string().url(),
  enabled: z.boolean(),
  poll_interval_sec: z.number().int(),
});
export type NewsSourceSummary = z.infer<typeof NewsSourceSummarySchema>;

export const NewsSourceListResponseSchema = z.object({
  items: z.array(NewsSourceSummarySchema),
});
export type NewsSourceListResponse = z.infer<typeof NewsSourceListResponseSchema>;

export const NewsItemSummarySchema = z.object({
  id: z.string().uuid(),
  source_id: z.string().uuid(),
  source_name: z.string(),
  source_tier: SourceTierSchema,
  title: z.string(),
  source_url: z.string().url(),
  published_ts: z.string().nullable().optional(),
  received_ts: z.string(),
  instruments: z.array(z.string()),
  category: z.string(),
  impact_level: ImpactLevelSchema,
  verification_status: VerificationStatusSchema,
  corroboration_count: z.number().int(),
  ai_summary: z.string().nullable().optional(),
  ai_model: z.string().nullable().optional(),
});
export type NewsItemSummary = z.infer<typeof NewsItemSummarySchema>;

export const NewsItemListResponseSchema = z.object({
  items: z.array(NewsItemSummarySchema),
  next_cursor: z.string().nullable().optional(),
});
export type NewsItemListResponse = z.infer<typeof NewsItemListResponseSchema>;


export const NewsSyncResponseSchema = z.object({
  sources_polled: z.number().int(),
  items_inserted: z.number().int(),
  items_deduplicated: z.number().int(),
  failed_sources: z.array(z.string()),
  synced_at_utc: z.string(),
});
export type NewsSyncResponse = z.infer<typeof NewsSyncResponseSchema>;
