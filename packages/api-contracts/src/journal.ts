import { z } from "zod";

export const JournalEntryViewSchema = z.object({
  id: z.string().uuid(),
  paper_position_id: z.string().uuid().nullable(),
  execution_mode: z.enum(["paper", "manual_live_log"]),
  setup_tag: z.string(),
  rationale: z.string(),
  post_trade_notes: z.string().nullable(),
  emotion_tag: z.string().nullable(),
  created_at: z.string().datetime(),
  updated_at: z.string().datetime(),
});

export const JournalListResponseSchema = z.object({
  entries: z.array(JournalEntryViewSchema),
});

export type JournalEntryView = z.infer<typeof JournalEntryViewSchema>;
export type JournalListResponse = z.infer<typeof JournalListResponseSchema>;
