import { ApiClientError } from "@/lib/api-client";

export function isUnauthorized(error: unknown): boolean {
  return error instanceof ApiClientError && (error.status === 401 || error.status === 403);
}

export function errorMessage(error: unknown): string {
  if (error instanceof ApiClientError) {
    if (error.status === 401) return "Sign in to continue.";
    if (error.status === 403) return "Your role does not have permission for this action.";
    return error.message;
  }
  return error instanceof Error ? error.message : "Unexpected error.";
}
