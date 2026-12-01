import { z } from "zod";

export const RoleSchema = z.enum(["owner_admin", "trader", "viewer"]);
export type Role = z.infer<typeof RoleSchema>;

export const InstrumentSchema = z.enum(["NIFTY", "BANKNIFTY", "INDIAVIX"]);
export type Instrument = z.infer<typeof InstrumentSchema>;

export const OptionTypeSchema = z.enum(["CE", "PE"]);
export type OptionType = z.infer<typeof OptionTypeSchema>;

export const SideSchema = z.enum(["BUY"]);
export type Side = z.infer<typeof SideSchema>;

export const ProductTypeSchema = z.enum(["INTRADAY"]);
export type ProductType = z.infer<typeof ProductTypeSchema>;

export const DataQualitySchema = z.enum([
  "valid",
  "delayed",
  "stale",
  "unknown",
  "invalid",
]);
export type DataQuality = z.infer<typeof DataQualitySchema>;

export const FeedStatusSchema = z.enum([
  "connected",
  "degraded",
  "reconnecting",
  "disconnected",
  "halted",
]);
export type FeedStatus = z.infer<typeof FeedStatusSchema>;

export const SessionPhaseSchema = z.enum([
  "pre_open",
  "open",
  "closing",
  "closed",
  "holiday",
]);
export type SessionPhase = z.infer<typeof SessionPhaseSchema>;
