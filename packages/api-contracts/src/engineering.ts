import { z } from "zod";

export const EngineeringTaskViewSchema = z.object({
  id: z.string().uuid(),
  task_type: z.enum([
    "ci_diagnosis",
    "dep_update",
    "doc_drift",
    "issue_triage",
    "release_prep",
  ]),
  status: z.enum([
    "queued",
    "running",
    "awaiting_approval",
    "approved",
    "rejected",
    "completed",
    "failed",
  ]),
  github_issue_url: z.string().nullable(),
  github_pr_url: z.string().nullable(),
  summary: z.string(),
  verification_output_json: z.record(z.unknown()),
  approved_by: z.string().uuid().nullable(),
  created_at: z.string().datetime(),
  updated_at: z.string().datetime(),
});

export const EngineeringTaskListResponseSchema = z.object({
  tasks: z.array(EngineeringTaskViewSchema),
});

export type EngineeringTaskView = z.infer<typeof EngineeringTaskViewSchema>;
export type EngineeringTaskListResponse = z.infer<typeof EngineeringTaskListResponseSchema>;
