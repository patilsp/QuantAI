import { z } from "zod";
import { OptionTypeSchema } from "./enums";

export const StrategyMetadataViewSchema = z.object({
  name: z.string(),
  version: z.string(),
  description: z.string(),
  allowed_instruments: z.array(z.string()),
  default_params: z.record(z.unknown()),
});

export const StrategyListResponseSchema = z.object({
  strategies: z.array(StrategyMetadataViewSchema),
});

export const ResearchDatasetViewSchema = z.object({
  id: z.string().uuid(),
  name: z.string(),
  instrument: z.string(),
  granularity: z.string(),
  storage_uri: z.string(),
  from_utc: z.string().datetime(),
  to_utc: z.string().datetime(),
  manifest_sha256: z.string(),
  row_count: z.number().int(),
  created_at: z.string().datetime(),
});

export const DatasetListResponseSchema = z.object({
  datasets: z.array(ResearchDatasetViewSchema),
});

export const CreateExperimentRequestSchema = z.object({
  strategy_name: z.string().min(2).max(80),
  dataset_id: z.string().uuid(),
  params_json: z.record(z.unknown()).default({}),
  run_walk_forward: z.boolean().default(true),
  walk_forward_folds: z.number().int().min(1).max(10).default(3),
  execute_now: z.boolean().default(true),
});

export const BacktestTradeViewSchema = z.object({
  id: z.number().int(),
  instrument: z.string(),
  option_type: OptionTypeSchema,
  strike_price: z.string(),
  expiry_date: z.string(),
  side: z.literal("BUY"),
  qty: z.number().int(),
  entry_price: z.string(),
  exit_price: z.string(),
  gross_pnl: z.string(),
  costs_inr: z.string(),
  net_pnl: z.string(),
  entry_ts: z.string().datetime(),
  exit_ts: z.string().datetime(),
});

export const ResearchExperimentViewSchema = z.object({
  id: z.string().uuid(),
  user_id: z.string().uuid(),
  strategy_name: z.string(),
  strategy_version: z.string(),
  git_commit_sha: z.string(),
  dataset_id: z.string().uuid(),
  params_json: z.record(z.unknown()),
  cost_model_json: z.record(z.unknown()),
  status: z.string(),
  metrics_json: z.record(z.unknown()).nullable(),
  walk_forward_json: z.record(z.unknown()).nullable(),
  error_message: z.string().nullable(),
  started_at: z.string().datetime(),
  completed_at: z.string().datetime().nullable(),
});

export const ExperimentListResponseSchema = z.object({
  experiments: z.array(ResearchExperimentViewSchema),
});

export const ExperimentDetailResponseSchema = z.object({
  experiment: ResearchExperimentViewSchema,
  trades: z.array(BacktestTradeViewSchema),
});

export type StrategyListResponse = z.infer<typeof StrategyListResponseSchema>;
export type DatasetListResponse = z.infer<typeof DatasetListResponseSchema>;
export type CreateExperimentRequest = z.infer<typeof CreateExperimentRequestSchema>;
export type ExperimentListResponse = z.infer<typeof ExperimentListResponseSchema>;
export type ExperimentDetailResponse = z.infer<typeof ExperimentDetailResponseSchema>;
