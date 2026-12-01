"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { ApiClientError, quantApiClient } from "@/lib/api-client";
import { formatInr } from "@/lib/utils";

export default function SettingsPage() {
  const queryClient = useQueryClient();
  const meQuery = useQuery({
    queryKey: ["auth-me"],
    queryFn: quantApiClient.getMe,
    retry: false,
  });

  const [displayName, setDisplayName] = useState("");
  const [capitalInr, setCapitalInr] = useState("");
  const [timezone, setTimezone] = useState("Asia/Kolkata");
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  useEffect(() => {
    if (meQuery.data) {
      setDisplayName(meQuery.data.user.display_name);
      setCapitalInr(String(meQuery.data.profile.initial_capital_inr));
      setTimezone(meQuery.data.profile.timezone);
    }
  }, [meQuery.data]);

  const updateMutation = useMutation({
    mutationFn: quantApiClient.updateProfile,
    onSuccess: async () => {
      setStatusMessage("Profile and capital configuration saved.");
      await queryClient.invalidateQueries({ queryKey: ["auth-me"] });
    },
    onError: (err) => {
      setStatusMessage(
        err instanceof ApiClientError ? err.message : "Failed to save settings.",
      );
    },
  });

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setStatusMessage(null);
    updateMutation.mutate({
      display_name: displayName,
      initial_capital_inr: capitalInr,
      timezone,
    });
  }

  if (meQuery.isLoading) {
    return <p className="text-sm text-slate-400">Loading profile...</p>;
  }

  if (meQuery.isError || !meQuery.data) {
    return (
      <div className="mx-auto max-w-2xl">
        <Card>
          <CardHeader>
            <CardTitle>Authentication Required</CardTitle>
            <CardDescription>
              Sign in with your owner-provisioned account to manage profile and INR capital settings.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Link
              href="/login"
              className="inline-flex rounded-md bg-sky-500 px-4 py-2 text-sm font-medium text-slate-950 hover:bg-sky-400"
            >
              Go to Sign In
            </Link>
          </CardContent>
        </Card>
      </div>
    );
  }

  const { user, profile } = meQuery.data;
  const canMutate = user.role === "owner_admin" || user.role === "trader";

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-100">
            Profile &amp; Capital Settings
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Per-user isolated configuration stored in exact PostgreSQL NUMERIC(18,2).
          </p>
        </div>
        <Badge variant="default">{user.role}</Badge>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Account &amp; Capital Configuration</CardTitle>
          <CardDescription>
            Current configured baseline: {formatInr(profile.initial_capital_inr)}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <label
                  htmlFor="display-name"
                  className="block text-xs font-medium text-slate-300"
                >
                  Display Name
                </label>
                <input
                  id="display-name"
                  type="text"
                  disabled={!canMutate}
                  value={displayName}
                  onChange={(e) => setDisplayName(e.target.value)}
                  className="w-full rounded-md border border-[var(--border)] bg-[#0c0f15] px-3 py-2 text-sm text-slate-100 disabled:opacity-60"
                />
              </div>

              <div className="space-y-1.5">
                <label
                  htmlFor="capital-inr"
                  className="block text-xs font-medium text-slate-300"
                >
                  Initial Capital (INR)
                </label>
                <input
                  id="capital-inr"
                  type="text"
                  inputMode="decimal"
                  disabled={!canMutate}
                  value={capitalInr}
                  onChange={(e) => setCapitalInr(e.target.value)}
                  className="w-full rounded-md border border-[var(--border)] bg-[#0c0f15] px-3 py-2 font-mono text-sm text-slate-100 disabled:opacity-60"
                />
              </div>
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="timezone"
                className="block text-xs font-medium text-slate-300"
              >
                Display Timezone
              </label>
              <input
                id="timezone"
                type="text"
                disabled={!canMutate}
                value={timezone}
                onChange={(e) => setTimezone(e.target.value)}
                className="w-full rounded-md border border-[var(--border)] bg-[#0c0f15] px-3 py-2 font-mono text-sm text-slate-100 disabled:opacity-60"
              />
            </div>

            {!canMutate && (
              <p className="text-xs text-amber-300">
                Viewer accounts are read-only and cannot modify capital or profile settings.
              </p>
            )}

            {statusMessage && (
              <p className="text-xs text-sky-300">{statusMessage}</p>
            )}

            {canMutate && (
              <button
                type="submit"
                disabled={updateMutation.isPending}
                className="rounded-md bg-sky-500 px-4 py-2 text-sm font-medium text-slate-950 hover:bg-sky-400 disabled:opacity-50"
              >
                {updateMutation.isPending ? "Saving..." : "Save Configuration"}
              </button>
            )}
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
