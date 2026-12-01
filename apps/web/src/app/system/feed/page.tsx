"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { ApiClientError, quantApiClient } from "@/lib/api-client";

export default function FeedHealthPage() {
  const queryClient = useQueryClient();
  const meQuery = useQuery({
    queryKey: ["auth-me"],
    queryFn: quantApiClient.getMe,
    retry: false,
  });
  const feedQuery = useQuery({
    queryKey: ["market-feed-status"],
    queryFn: quantApiClient.getFeedStatus,
    refetchInterval: 10_000,
    retry: false,
  });

  const [clientId, setClientId] = useState("");
  const [accessToken, setAccessToken] = useState("");
  const [feedback, setFeedback] = useState<string | null>(null);

  const tokenMutation = useMutation({
    mutationFn: quantApiClient.upsertDhanToken,
    onSuccess: async () => {
      setClientId("");
      setAccessToken("");
      setFeedback("DhanHQ v2 token encrypted and saved in vault (24h TTL).");
      await queryClient.invalidateQueries({ queryKey: ["market-feed-status"] });
    },
    onError: (err) => {
      setFeedback(
        err instanceof ApiClientError
          ? err.message
          : "Failed to store DhanHQ token.",
      );
    },
  });

  function handleSaveToken(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFeedback(null);
    tokenMutation.mutate({
      client_id: clientId,
      access_token: accessToken,
      ttl_hours: 24,
    });
  }

  const isOwner = meQuery.data?.user.role === "owner_admin";
  const feed = feedQuery.data;

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-100">
          DhanHQ v2 Feed Health &amp; Data Quality
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Read-only market data pipeline telemetry (NIFTY, BANKNIFTY, INDIAVIX). Order placement APIs are absent.
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        <Card>
          <CardHeader>
            <CardDescription>WebSocket Feed Status</CardDescription>
            <CardTitle className="text-lg uppercase">
              {feed ? feed.feed_status : "—"}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-slate-400">
            Reconnects: {feed ? feed.reconnect_count : "—"}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardDescription>Data Quality Gate</CardDescription>
            <CardTitle className="text-lg uppercase">
              {feed ? (
                <Badge
                  variant={
                    feed.data_quality === "valid"
                      ? "success"
                      : feed.data_quality === "delayed"
                        ? "warning"
                        : "danger"
                  }
                >
                  {feed.data_quality}
                </Badge>
              ) : (
                "—"
              )}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-slate-400">
            Clock skew:{" "}
            {feed?.clock_skew_ms != null ? `${feed.clock_skew_ms} ms` : "—"}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardDescription>DhanHQ 24h Token Vault</CardDescription>
            <CardTitle className="text-lg">
              {feed ? (
                <Badge
                  variant={
                    feed.dhan_token_configured && !feed.dhan_token_expired
                      ? "success"
                      : "warning"
                  }
                >
                  {feed.dhan_token_configured
                    ? feed.dhan_token_expired
                      ? "Expired"
                      : "Configured"
                    : "Not Configured"}
                </Badge>
              ) : (
                "—"
              )}
            </CardTitle>
          </CardHeader>
          <CardContent className="font-mono text-[11px] text-slate-400">
            Expires UTC: {feed?.dhan_token_expires_at_utc ?? "—"}
          </CardContent>
        </Card>
      </div>

      {isOwner && (
        <Card>
          <CardHeader>
            <CardTitle>Update Encrypted DhanHQ v2 Token (Owner Only)</CardTitle>
            <CardDescription>
              Encrypted at rest with Fernet (AES-CBC + HMAC-SHA256). Tokens are write-only and never returned or sent to LLMs.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSaveToken} className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <input
                  type="text"
                  required
                  placeholder="Dhan Client ID"
                  value={clientId}
                  onChange={(e) => setClientId(e.target.value)}
                  className="rounded-md border border-[var(--border)] bg-[#0c0f15] px-3 py-2 font-mono text-sm text-slate-100"
                />
                <input
                  type="password"
                  required
                  minLength={16}
                  placeholder="DhanHQ v2 Access Token (24h)"
                  value={accessToken}
                  onChange={(e) => setAccessToken(e.target.value)}
                  className="rounded-md border border-[var(--border)] bg-[#0c0f15] px-3 py-2 font-mono text-sm text-slate-100"
                />
              </div>

              <div className="flex items-center justify-between">
                <span className="text-xs text-sky-300">{feedback ?? ""}</span>
                <button
                  type="submit"
                  disabled={tokenMutation.isPending}
                  className="rounded-md bg-sky-500 px-4 py-2 text-sm font-medium text-slate-950 hover:bg-sky-400 disabled:opacity-50"
                >
                  {tokenMutation.isPending ? "Encrypting..." : "Store Encrypted Token"}
                </button>
              </div>
            </form>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
