"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { PageHeader, Section } from "@/components/ui/page-header";
import { Skeleton } from "@/components/ui/skeleton";
import { StateMessage } from "@/components/ui/state-message";
import { StatusIndicator, type StatusTone } from "@/components/ui/status-indicator";
import { useToast } from "@/components/ui/toast";
import { ApiClientError, quantApiClient } from "@/lib/api-client";
import { authMeQuery, feedStatusQuery, queryKeys } from "@/lib/queries";
import { formatIstDateTime, formatNumber, humanize } from "@/lib/utils";

function mapFeedState(status: string | undefined): { tone: StatusTone; label: string } {
  if (!status) return { tone: "neutral", label: "Unavailable" };
  const normalized = status.toLowerCase();
  if (normalized === "connected" || normalized === "live" || normalized === "valid") {
    return { tone: "pos", label: "Connected" };
  }
  if (normalized === "delayed" || normalized === "degraded") {
    return { tone: "warn", label: "Delayed" };
  }
  if (normalized === "stale") {
    return { tone: "warn", label: "Stale" };
  }
  if (normalized === "disconnected" || normalized === "closed" || normalized === "error") {
    return { tone: "neg", label: "Disconnected" };
  }
  return { tone: "neutral", label: humanize(status) };
}

function mapQualityState(quality: string | undefined): { tone: StatusTone; label: string } {
  if (!quality) return { tone: "neutral", label: "Unavailable" };
  const normalized = quality.toLowerCase();
  if (normalized === "valid") return { tone: "pos", label: "Valid" };
  if (normalized === "delayed") return { tone: "warn", label: "Delayed" };
  if (normalized === "stale") return { tone: "warn", label: "Stale" };
  if (normalized === "disconnected") return { tone: "neg", label: "Disconnected" };
  return { tone: "neg", label: humanize(quality) };
}

export default function FeedHealthPage() {
  const queryClient = useQueryClient();
  const { notify } = useToast();

  const meQuery = useQuery(authMeQuery());
  const feedQuery = useQuery(feedStatusQuery());

  const [clientId, setClientId] = useState("");
  const [accessToken, setAccessToken] = useState("");
  const [formError, setFormError] = useState<string | null>(null);

  const tokenMutation = useMutation({
    mutationFn: quantApiClient.upsertDhanToken,
    onSuccess: async () => {
      setClientId("");
      setAccessToken("");
      setFormError(null);
      notify("DhanHQ v2 token encrypted and stored in vault (24h TTL).", "success");
      await queryClient.invalidateQueries({ queryKey: queryKeys.feedStatus });
    },
    onError: (err) => {
      const message =
        err instanceof ApiClientError
          ? err.message
          : "Failed to store DhanHQ token.";
      setFormError(message);
      notify(message, "error");
    },
  });

  const syncMutation = useMutation({
    mutationFn: () => quantApiClient.triggerDhanSync({}),
    onSuccess: async (res) => {
      const note = res.candles_skipped_reason
        ? ` (candles skipped: ${humanize(res.candles_skipped_reason)})`
        : `, ${res.candles_synced} candles synced`;
      notify(
        `Sync complete: ${res.instruments_inserted} new instruments (${res.instruments_parsed} parsed)${note}.`,
        "success",
      );
      await queryClient.invalidateQueries({ queryKey: queryKeys.feedStatus });
      await queryClient.invalidateQueries({ queryKey: queryKeys.marketOverview });
    },
    onError: (err) => {
      notify(
        err instanceof ApiClientError ? err.message : "On-demand sync failed.",
        "error",
      );
    },
  });

  function handleSaveToken(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);
    tokenMutation.mutate({
      client_id: clientId,
      access_token: accessToken,
      ttl_hours: 24,
    });
  }

  const isOwner = meQuery.data?.user.role === "owner_admin";
  const feed = feedQuery.data;
  const feedState = mapFeedState(feed?.feed_status);
  const qualityState = mapQualityState(feed?.data_quality);

  let tokenState: { tone: StatusTone; label: string } = {
    tone: "neutral",
    label: "Unavailable",
  };
  if (feed) {
    if (feed.dhan_token_configured && !feed.dhan_token_expired) {
      tokenState = { tone: "pos", label: "Configured" };
    } else if (feed.dhan_token_configured && feed.dhan_token_expired) {
      tokenState = { tone: "warn", label: "Expired" };
    } else {
      tokenState = { tone: "warn", label: "Not configured" };
    }
  }

  return (
    <div>
      <PageHeader
        title="Market feed"
        description="Read-only DhanHQ v2 market data pipeline telemetry (NIFTY, BANKNIFTY, INDIAVIX). Order placement APIs are absent."
        meta={
          feedQuery.isFetching && !feedQuery.isPending ? (
            <span>Updating</span>
          ) : undefined
        }
        actions={
          <>
            {isOwner ? (
              <Button
                size="sm"
                variant="primary"
                onClick={() => syncMutation.mutate()}
                disabled={syncMutation.isPending}
              >
                {syncMutation.isPending ? "Syncing..." : "Sync now"}
              </Button>
            ) : null}
            <Button
              size="sm"
              onClick={() => void feedQuery.refetch()}
              disabled={feedQuery.isFetching}
            >
              Refresh
            </Button>
          </>
        }
      />

      <Section
        id="feed-telemetry"
        title="Pipeline telemetry"
        description="Live WebSocket transport, data quality gate, and 24h token vault status."
      >
        {feedQuery.isPending ? (
          <div className="space-y-2">
            <Skeleton className="h-8 w-full" />
            <Skeleton className="h-8 w-full" />
            <Skeleton className="h-8 w-full" />
          </div>
        ) : feedQuery.isError ? (
          <StateMessage
            tone="unavailable"
            title="Feed telemetry unavailable"
            description={
              feedQuery.error instanceof ApiClientError
                ? feedQuery.error.message
                : "Could not reach /api/v1/market/feed/status."
            }
            action={
              <Button size="sm" onClick={() => void feedQuery.refetch()}>
                Retry
              </Button>
            }
          />
        ) : (
          <div className="space-y-4">
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left text-sm">
                <thead>
                  <tr className="border-b border-line text-xs font-medium text-ink-2">
                    <th scope="col" className="py-2 pr-4 font-medium">
                      Check
                    </th>
                    <th scope="col" className="py-2 pr-4 font-medium">
                      State
                    </th>
                    <th scope="col" className="py-2 pr-4 text-right font-medium">
                      Metric
                    </th>
                    <th scope="col" className="py-2 font-medium">
                      Details
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  <tr className="hover:bg-hover/50">
                    <td className="py-2.5 pr-4 font-medium text-ink">
                      WebSocket feed
                    </td>
                    <td className="py-2.5 pr-4">
                      <StatusIndicator tone={feedState.tone} label={feedState.label} />
                    </td>
                    <td className="py-2.5 pr-4 text-right font-mono text-xs tabular-nums text-ink-2">
                      {feed ? `${feed.reconnect_count} reconnects` : "—"}
                    </td>
                    <td className="py-2.5 text-xs text-ink-2">
                      {feed ? `Raw status: ${feed.feed_status}` : "—"}
                    </td>
                  </tr>

                  <tr className="hover:bg-hover/50">
                    <td className="py-2.5 pr-4 font-medium text-ink">
                      Data quality gate
                    </td>
                    <td className="py-2.5 pr-4">
                      <StatusIndicator tone={qualityState.tone} label={qualityState.label} />
                    </td>
                    <td className="py-2.5 pr-4 text-right font-mono text-xs tabular-nums text-ink-2">
                      {feed?.clock_skew_ms != null
                        ? `${formatNumber(feed.clock_skew_ms, 0)} ms skew`
                        : "—"}
                    </td>
                    <td className="py-2.5 text-xs text-ink-2">
                      {feed ? `Quality: ${feed.data_quality}` : "—"}
                    </td>
                  </tr>

                  <tr className="hover:bg-hover/50">
                    <td className="py-2.5 pr-4 font-medium text-ink">
                      DhanHQ 24h token vault
                    </td>
                    <td className="py-2.5 pr-4">
                      <StatusIndicator tone={tokenState.tone} label={tokenState.label} />
                    </td>
                    <td className="py-2.5 pr-4 text-right font-mono text-xs tabular-nums text-ink-2">
                      {feed?.dhan_token_expires_at_utc
                        ? formatIstDateTime(feed.dhan_token_expires_at_utc)
                        : "—"}
                    </td>
                    <td className="py-2.5 text-xs text-ink-2">
                      Write-only Fernet vault (never echoed)
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>

            {feed ? (
              <details className="rounded-md border border-line px-3 py-2 text-xs text-ink-2">
                <summary className="cursor-pointer font-medium text-ink">
                  Feed diagnostics
                </summary>
                <dl className="mt-2 grid gap-x-6 gap-y-1.5 sm:grid-cols-2">
                  <div>
                    <dt className="text-ink-muted">Feed status</dt>
                    <dd className="font-mono text-ink">{feed.feed_status}</dd>
                  </div>
                  <div>
                    <dt className="text-ink-muted">Data quality</dt>
                    <dd className="font-mono text-ink">{feed.data_quality}</dd>
                  </div>
                  <div>
                    <dt className="text-ink-muted">Reconnect count</dt>
                    <dd className="font-mono tabular-nums text-ink">
                      {feed.reconnect_count}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-ink-muted">Clock skew</dt>
                    <dd className="font-mono tabular-nums text-ink">
                      {feed.clock_skew_ms != null ? `${feed.clock_skew_ms} ms` : "—"}
                    </dd>
                  </div>
                  <div className="sm:col-span-2">
                    <dt className="text-ink-muted">Token expiry (UTC)</dt>
                    <dd className="font-mono tabular-nums text-ink">
                      {feed.dhan_token_expires_at_utc ?? "—"}
                    </dd>
                  </div>
                </dl>
              </details>
            ) : null}
          </div>
        )}
      </Section>

      {isOwner ? (
        <Section
          id="dhan-token-vault"
          title="Update encrypted DhanHQ v2 token"
          description="Owner-only. Encrypted at rest with Fernet (AES-CBC + HMAC-SHA256). Tokens are write-only and never returned or sent to LLMs."
        >
          <form onSubmit={handleSaveToken} className="space-y-4">
            <div className="divide-y divide-line">
              <div className="flex flex-col gap-2 py-3 sm:flex-row sm:items-center sm:justify-between sm:gap-6">
                <div className="min-w-0">
                  <label
                    htmlFor="dhan-client-id"
                    className="block text-sm font-medium text-ink"
                  >
                    Dhan Client ID
                  </label>
                  <p className="text-xs text-ink-2">
                    Broker client identifier associated with the 24h token.
                  </p>
                </div>
                <input
                  id="dhan-client-id"
                  type="text"
                  required
                  placeholder="Dhan Client ID"
                  value={clientId}
                  onChange={(e) => setClientId(e.target.value)}
                  disabled={tokenMutation.isPending}
                  className="h-9 w-full rounded-md border border-line-strong bg-canvas px-3 font-mono text-sm text-ink focus:border-accent focus:outline-none disabled:opacity-60 sm:w-72"
                />
              </div>

              <div className="flex flex-col gap-2 py-3 sm:flex-row sm:items-center sm:justify-between sm:gap-6">
                <div className="min-w-0">
                  <label
                    htmlFor="dhan-access-token"
                    className="block text-sm font-medium text-ink"
                  >
                    DhanHQ v2 Access Token (24h)
                  </label>
                  <p className="text-xs text-ink-2">
                    Minimum 16 characters. Cleared from the input immediately after storage.
                  </p>
                </div>
                <input
                  id="dhan-access-token"
                  type="password"
                  required
                  minLength={16}
                  placeholder="Paste 24h access token"
                  value={accessToken}
                  onChange={(e) => setAccessToken(e.target.value)}
                  disabled={tokenMutation.isPending}
                  className="h-9 w-full rounded-md border border-line-strong bg-canvas px-3 font-mono text-sm text-ink focus:border-accent focus:outline-none disabled:opacity-60 sm:w-72"
                />
              </div>
            </div>

            {formError ? (
              <p role="alert" className="text-xs text-neg">
                {formError}
              </p>
            ) : null}

            <div className="flex justify-end">
              <Button
                type="submit"
                variant="primary"
                disabled={tokenMutation.isPending}
                className="min-h-10 sm:min-h-8"
              >
                {tokenMutation.isPending ? "Encrypting..." : "Store encrypted token"}
              </Button>
            </div>
          </form>
        </Section>
      ) : null}
    </div>
  );
}
