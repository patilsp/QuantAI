import { z } from "zod";
import { RoleSchema } from "./enums";

export const UserStatusSchema = z.enum(["active", "suspended", "invited"]);
export type UserStatus = z.infer<typeof UserStatusSchema>;

export const UserSummarySchema = z.object({
  id: z.string().uuid(),
  email: z.string().email(),
  display_name: z.string(),
  role: RoleSchema,
  status: UserStatusSchema,
  created_at: z.string(),
});
export type UserSummary = z.infer<typeof UserSummarySchema>;

export const ProfileSummarySchema = z.object({
  initial_capital_inr: z.union([z.string(), z.number()]),
  timezone: z.string(),
  updated_at: z.string(),
});
export type ProfileSummary = z.infer<typeof ProfileSummarySchema>;

export const LoginRequestSchema = z.object({
  email: z.string().email(),
  password: z.string().min(1),
});
export type LoginRequest = z.infer<typeof LoginRequestSchema>;

export const LoginResponseSchema = z.object({
  user: UserSummarySchema,
  session_expires_at: z.string(),
});
export type LoginResponse = z.infer<typeof LoginResponseSchema>;

export const MeResponseSchema = z.object({
  user: UserSummarySchema,
  profile: ProfileSummarySchema,
  session_expires_at: z.string(),
});
export type MeResponse = z.infer<typeof MeResponseSchema>;

export const LogoutResponseSchema = z.object({
  status: z.literal("logged_out"),
});
export type LogoutResponse = z.infer<typeof LogoutResponseSchema>;

export const ProfileUpdateRequestSchema = z.object({
  display_name: z.string().min(1).max(120).optional(),
  timezone: z.string().min(2).max(64).optional(),
  initial_capital_inr: z.union([z.string(), z.number()]).optional(),
});
export type ProfileUpdateRequest = z.infer<typeof ProfileUpdateRequestSchema>;

export const AdminCreateUserRequestSchema = z.object({
  email: z.string().email(),
  display_name: z.string().min(1).max(120),
  role: RoleSchema,
  initial_password: z.string().min(12),
  initial_capital_inr: z.union([z.string(), z.number()]).optional(),
});
export type AdminCreateUserRequest = z.infer<typeof AdminCreateUserRequestSchema>;

export const AdminUpdateUserRequestSchema = z.object({
  role: RoleSchema.optional(),
  status: UserStatusSchema.optional(),
});
export type AdminUpdateUserRequest = z.infer<typeof AdminUpdateUserRequestSchema>;

export const AdminUserListResponseSchema = z.object({
  items: z.array(UserSummarySchema),
  next_cursor: z.string().nullable().optional(),
});
export type AdminUserListResponse = z.infer<typeof AdminUserListResponseSchema>;
