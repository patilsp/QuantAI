import { z } from "zod";

export const ErrorDetailSchema = z.object({
  code: z.string(),
  message: z.string(),
  details: z.record(z.unknown()).default({}),
  request_id: z.string(),
  occurred_at: z.string(),
});

export const ErrorEnvelopeSchema = z.object({
  error: ErrorDetailSchema,
});

export type ErrorEnvelope = z.infer<typeof ErrorEnvelopeSchema>;
