"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import { useTheme, type Theme } from "@/components/providers/theme-provider";
import { Button } from "@/components/ui/button";
import { PageHeader, Section } from "@/components/ui/page-header";
import { Skeleton } from "@/components/ui/skeleton";
import { Callout, StateMessage } from "@/components/ui/state-message";
import { StatusIndicator, type StatusTone } from "@/components/ui/status-indicator";
import { useToast } from "@/components/ui/toast";
import { ApiClientError, quantApiClient } from "@/lib/api-client";
import { authMeQuery, feedStatusQuery, queryKeys } from "@/lib/queries";
import { cn, formatInr, formatIstDateTime, humanize } from "@/lib/utils";

const THEME_OPTIONS: ReadonlyArray<{ value: Theme; label: string }> = [
  { value: "light", label: "Light" },
  { value: "dark", label: "Dark" },
  { value: "system", label: "System" },
];

export default function SettingsPage() {
  const queryClient = useQueryClient();
  const { notify } = useToast();
  const { theme, setTheme } = useTheme();

  const meQuery = useQuery(authMeQuery());
  const isOwner = meQuery.data?.user.role === "owner_admin";

  const feedQuery = useQuery({
    ...feedStatusQuery(),
    enabled: Boolean(meQuery.data),
  });

  const [displayName, setDisplayName] = useState("");
  const [capitalInr, setCapitalInr] = useState("");
  const [timezone, setTimezone] = useState("Asia/Kolkata");
  const [formError, setFormError] = useState<string | null>(null);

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
      setFormError(null);
      notify("Profile and capital settings saved.", "success");
      await queryClient.invalidateQueries({ queryKey: queryKeys.authMe });
    },
    onError: (err) => {
      const message =
        err instanceof ApiClientError ? err.message : "Failed to save settings.";
      setFormError(message);
      notify(message, "error");
    },
  });

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);
    updateMutation.mutate({
      display_name: displayName,
      initial_capital_inr: capitalInr,
      timezone,
    });
  }

  if (meQuery.isPending) {
    return (
      <div>
        <PageHeader
          title="Settings"
          description="Profile, capital baseline, appearance, and broker connection preferences."
        />
        <div className="space-y-4 border-t border-line py-5">
          <Skeleton className="h-5 w-40" />
          <Skeleton className="h-10 w-full" />
          <Skeleton className="h-10 w-full" />
          <Skeleton className="h-10 w-full" />
        </div>
      </div>
    );
  }

  if (meQuery.isError || !meQuery.data) {
    const isUnauthorized =
      meQuery.error instanceof ApiClientError && meQuery.error.status === 401;
    return (
      <div>
        <PageHeader
          title="Settings"
          description="Profile, capital baseline, appearance, and broker connection preferences."
        />
        <StateMessage
          tone={isUnauthorized ? "signin" : "error"}
          title={isUnauthorized ? "Sign in required" : "Unable to load settings"}
          description={
            isUnauthorized
              ? "Sign in with your owner-provisioned account to manage profile and INR capital settings."
              : meQuery.error instanceof ApiClientError
                ? meQuery.error.message
                : "Could not reach the API."
          }
          action={
            isUnauthorized ? (
              <Link
                href="/login"
                className="inline-flex h-8 items-center rounded-md bg-accent px-3 text-[13px] font-medium text-accent-contrast hover:opacity-90"
              >
                Go to sign in
              </Link>
            ) : (
              <Button size="sm" onClick={() => void meQuery.refetch()}>
                Retry
              </Button>
            )
          }
        />
      </div>
    );
  }

  const { user, profile } = meQuery.data;
  const canMutate = user.role === "owner_admin" || user.role === "trader";

  const feed = feedQuery.data;
  let tokenTone: StatusTone = "neutral";
  let tokenLabel = "Unavailable";
  if (feed) {
    if (feed.dhan_token_configured && !feed.dhan_token_expired) {
      tokenTone = "pos";
      tokenLabel = "Configured";
    } else if (feed.dhan_token_configured && feed.dhan_token_expired) {
      tokenTone = "warn";
      tokenLabel = "Expired";
    } else {
      tokenTone = "warn";
      tokenLabel = "Not configured";
    }
  }

  return (
    <div>
      <PageHeader
        title="Settings"
        description="Per-user profile, capital baseline, appearance, and broker connection preferences."
        meta={
          <>
            <span>{user.email}</span>
            <span>Role: {humanize(user.role)}</span>
            {meQuery.isFetching ? <span>Updating</span> : null}
          </>
        }
      />

      <form onSubmit={handleSubmit}>
        <Section
          id="profile"
          title="Profile"
          description="Account identity and display timezone used across timestamps."
        >
          {!canMutate ? (
            <Callout tone="warning" className="mb-3">
              Viewer accounts are read-only and cannot modify profile or capital settings.
            </Callout>
          ) : null}

          <div className="divide-y divide-line">
            <div className="flex flex-col gap-2 py-3 sm:flex-row sm:items-center sm:justify-between sm:gap-6">
              <div className="min-w-0">
                <label
                  htmlFor="display-name"
                  className="block text-sm font-medium text-ink"
                >
                  Display name
                </label>
                <p className="text-xs text-ink-2">
                  Shown in the workspace header and audit logs.
                </p>
              </div>
              <input
                id="display-name"
                type="text"
                disabled={!canMutate || updateMutation.isPending}
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
                className="h-9 w-full rounded-md border border-line-strong bg-canvas px-3 text-sm text-ink focus:border-accent focus:outline-none disabled:opacity-60 sm:w-72"
              />
            </div>

            <div className="flex flex-col gap-2 py-3 sm:flex-row sm:items-center sm:justify-between sm:gap-6">
              <div className="min-w-0">
                <label
                  htmlFor="timezone"
                  className="block text-sm font-medium text-ink"
                >
                  Display timezone
                </label>
                <p className="text-xs text-ink-2">
                  Storage is always UTC; display converts to this IANA zone (default Asia/Kolkata).
                </p>
              </div>
              <input
                id="timezone"
                type="text"
                disabled={!canMutate || updateMutation.isPending}
                value={timezone}
                onChange={(e) => setTimezone(e.target.value)}
                className="h-9 w-full rounded-md border border-line-strong bg-canvas px-3 font-mono text-sm text-ink focus:border-accent focus:outline-none disabled:opacity-60 sm:w-72"
              />
            </div>
          </div>
        </Section>

        <Section
          id="capital"
          title="Capital"
          description={`Current baseline: ${formatInr(profile.initial_capital_inr)} (stored in exact PostgreSQL NUMERIC(18,2)).`}
        >
          <div className="divide-y divide-line">
            <div className="flex flex-col gap-2 py-3 sm:flex-row sm:items-center sm:justify-between sm:gap-6">
              <div className="min-w-0">
                <label
                  htmlFor="capital-inr"
                  className="block text-sm font-medium text-ink"
                >
                  Initial capital (INR)
                </label>
                <p className="text-xs text-ink-2">
                  Baseline capital used for paper-trading position sizing and drawdown calculations.
                </p>
              </div>
              <input
                id="capital-inr"
                type="text"
                inputMode="decimal"
                disabled={!canMutate || updateMutation.isPending}
                value={capitalInr}
                onChange={(e) => setCapitalInr(e.target.value)}
                className="h-9 w-full rounded-md border border-line-strong bg-canvas px-3 text-right font-mono text-sm tabular-nums text-ink focus:border-accent focus:outline-none disabled:opacity-60 sm:w-72"
              />
            </div>
          </div>

          {formError ? (
            <p role="alert" className="mt-3 text-xs text-neg">
              {formError}
            </p>
          ) : null}

          {canMutate ? (
            <div className="mt-4 flex justify-end">
              <Button
                type="submit"
                variant="primary"
                disabled={updateMutation.isPending}
                className="min-h-10 sm:min-h-8"
              >
                {updateMutation.isPending ? "Saving..." : "Save changes"}
              </Button>
            </div>
          ) : null}
        </Section>
      </form>

      <Section
        id="appearance"
        title="Appearance"
        description="Interface theme preference stored locally in this browser."
      >
        <div className="divide-y divide-line">
          <div className="flex flex-col gap-2 py-3 sm:flex-row sm:items-center sm:justify-between sm:gap-6">
            <div className="min-w-0">
              <p className="text-sm font-medium text-ink">Theme</p>
              <p className="text-xs text-ink-2">
                Switch between light, dark, or your operating system default.
              </p>
            </div>
            <div
              role="group"
              aria-label="Theme"
              className="inline-flex w-full rounded-md border border-line-strong bg-surface p-0.5 sm:w-auto"
            >
              {THEME_OPTIONS.map((option) => {
                const active = theme === option.value;
                return (
                  <button
                    key={option.value}
                    type="button"
                    aria-pressed={active}
                    onClick={() => setTheme(option.value)}
                    className={cn(
                      "flex-1 rounded px-3 py-1.5 text-xs font-medium transition-colors sm:flex-none",
                      active
                        ? "bg-canvas text-ink shadow-xs"
                        : "text-ink-2 hover:text-ink",
                    )}
                  >
                    {option.label}
                  </button>
                );
              })}
            </div>
          </div>
        </div>
      </Section>

      <Section
        id="dhan-connection"
        title="DhanHQ connection"
        description="Read-only market data vault. Tokens are write-only and never echoed back."
      >
        <div className="divide-y divide-line">
          <div className="flex flex-col gap-2 py-3 sm:flex-row sm:items-center sm:justify-between sm:gap-6">
            <div className="min-w-0">
              <p className="text-sm font-medium text-ink">24h access token</p>
              <p className="text-xs text-ink-2">
                {feed?.dhan_token_expires_at_utc
                  ? `Expires ${formatIstDateTime(feed.dhan_token_expires_at_utc)}`
                  : "No active expiry timestamp reported."}
              </p>
            </div>
            <div className="flex items-center gap-3">
              <StatusIndicator tone={tokenTone} label={tokenLabel} />
              {isOwner ? (
                <Link
                  href="/system/feed"
                  className="inline-flex h-8 items-center rounded-md border border-line-strong bg-canvas px-3 text-xs font-medium text-ink hover:bg-hover"
                >
                  Manage token
                </Link>
              ) : null}
            </div>
          </div>
        </div>
      </Section>
    </div>
  );
}
