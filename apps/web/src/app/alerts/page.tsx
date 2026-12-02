"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { AlertSeverity, RuleType } from "@quant-ai/api-contracts";
import Link from "next/link";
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

export default function SmartAlertsPage() {
  const queryClient = useQueryClient();
  const rulesQuery = useQuery({
    queryKey: ["alert-rules"],
    queryFn: quantApiClient.listAlertRules,
    retry: false,
  });
  const eventsQuery = useQuery({
    queryKey: ["alert-events"],
    queryFn: quantApiClient.listAlertEvents,
    refetchInterval: 15_000,
    retry: false,
  });

  const [name, setName] = useState("");
  const [ruleType, setRuleType] = useState<RuleType>("price");
  const [instrument, setInstrument] = useState<"NIFTY" | "BANKNIFTY" | "INDIAVIX">("NIFTY");
  const [threshold, setThreshold] = useState("24500");
  const [severity, setSeverity] = useState<AlertSeverity>("high");
  const [browserPerm, setBrowserPerm] = useState<string>("default");
  const [feedback, setFeedback] = useState<string | null>(null);

  const createMutation = useMutation({
    mutationFn: quantApiClient.createAlertRule,
    onSuccess: async () => {
      setName("");
      setFeedback("Alert rule created.");
      await queryClient.invalidateQueries({ queryKey: ["alert-rules"] });
    },
    onError: (err) => {
      setFeedback(
        err instanceof ApiClientError ? err.message : "Failed to create alert rule.",
      );
    },
  });

  const ackMutation = useMutation({
    mutationFn: quantApiClient.acknowledgeAlertEvent,
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["alert-events"] });
    },
  });

  function handleCreateRule(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFeedback(null);
    const condition =
      ruleType === "price" || ruleType === "volatility"
        ? { operator: "above", threshold }
        : ruleType === "technical"
          ? { signal: "or_15m_above" }
          : ruleType === "news"
            ? { min_impact: "high" }
            : {};

    createMutation.mutate({
      name,
      rule_type: ruleType,
      instrument: ruleType === "system_health" ? null : instrument,
      condition_json: condition,
      severity,
      channels: ["in_app", "browser"],
      cooldown_seconds: 300,
    });
  }

  async function requestBrowserNotifications() {
    if (typeof window === "undefined" || !("Notification" in window)) {
      setBrowserPerm("unsupported");
      return;
    }
    const result = await Notification.requestPermission();
    setBrowserPerm(result);
  }

  if (rulesQuery.isLoading) {
    return <p className="text-sm text-slate-400">Loading Smart Alerts...</p>;
  }

  if (rulesQuery.isError) {
    return (
      <div className="mx-auto max-w-4xl space-y-4">
        <div className="flex items-center justify-between">
          <h1 className="text-2xl font-semibold tracking-tight text-slate-100">
            Smart Alerts
          </h1>
          <Badge variant="warning">Sign-In Required</Badge>
        </div>
        <Card>
          <CardHeader>
            <CardTitle>Deterministic Alert Engine</CardTitle>
            <CardDescription>
              Sign in to manage per-user price, technical, volatility, and high-impact news alerts with stale-data suppression.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Link
              href="/login"
              className="inline-flex rounded-md bg-sky-500 px-3.5 py-2 text-xs font-medium text-slate-950 hover:bg-sky-400"
            >
              Sign In
            </Link>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-100">
            Smart Alerts
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Deterministic alerts with cooldown deduplication and automatic stale-data suppression.
          </p>
        </div>
        <button
          type="button"
          onClick={requestBrowserNotifications}
          className="rounded-md border border-[var(--border)] bg-[#0c0f15] px-3 py-1.5 text-xs text-slate-200 hover:border-sky-500/50"
        >
          Browser Notifications: {browserPerm}
        </button>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Create Alert Rule</CardTitle>
          <CardDescription>
            Per-user isolated rule (owner_admin / trader). Cooldown minimum 60s.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleCreateRule} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <input
              type="text"
              required
              placeholder="Rule name (e.g. NIFTY > 24600)"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="rounded-md border border-[var(--border)] bg-[#0c0f15] px-3 py-2 text-sm text-slate-100"
            />
            <select
              value={ruleType}
              onChange={(e) => setRuleType(e.target.value as RuleType)}
              className="rounded-md border border-[var(--border)] bg-[#0c0f15] px-3 py-2 text-sm text-slate-100"
            >
              <option value="price">Price</option>
              <option value="technical">Technical (OR 15m)</option>
              <option value="volatility">Volatility (VIX)</option>
              <option value="news">High-Impact News</option>
              <option value="system_health">System Feed Health</option>
            </select>
            <select
              value={instrument}
              onChange={(e) =>
                setInstrument(e.target.value as "NIFTY" | "BANKNIFTY" | "INDIAVIX")
              }
              className="rounded-md border border-[var(--border)] bg-[#0c0f15] px-3 py-2 text-sm text-slate-100"
            >
              <option value="NIFTY">NIFTY</option>
              <option value="BANKNIFTY">BANKNIFTY</option>
              <option value="INDIAVIX">INDIAVIX</option>
            </select>
            <div className="flex gap-2">
              <input
                type="text"
                value={threshold}
                onChange={(e) => setThreshold(e.target.value)}
                placeholder="Threshold"
                className="w-full rounded-md border border-[var(--border)] bg-[#0c0f15] px-3 py-2 font-mono text-sm text-slate-100"
              />
              <select
                value={severity}
                onChange={(e) => setSeverity(e.target.value as AlertSeverity)}
                className="rounded-md border border-[var(--border)] bg-[#0c0f15] px-2 py-2 text-xs text-slate-100"
              >
                <option value="critical">critical</option>
                <option value="high">high</option>
                <option value="medium">medium</option>
                <option value="info">info</option>
              </select>
            </div>
            <div className="sm:col-span-2 lg:col-span-4 flex items-center justify-between">
              <span className="text-xs text-sky-300">{feedback ?? ""}</span>
              <button
                type="submit"
                disabled={createMutation.isPending}
                className="rounded-md bg-sky-500 px-4 py-2 text-sm font-medium text-slate-950 hover:bg-sky-400 disabled:opacity-50"
              >
                Create Rule
              </button>
            </div>
          </form>
        </CardContent>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Active Rules ({rulesQuery.data?.items.length ?? 0})</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            {rulesQuery.data?.items.map((rule) => (
              <div
                key={rule.id}
                className="flex items-center justify-between rounded-md border border-[var(--border)] bg-[#0c0f15] px-3 py-2.5"
              >
                <div>
                  <div className="font-medium text-slate-100">{rule.name}</div>
                  <div className="text-slate-400">
                    {rule.rule_type} · {rule.instrument ?? "SYSTEM"} · cooldown {rule.cooldown_seconds}s
                  </div>
                </div>
                <Badge variant={rule.enabled ? "success" : "neutral"}>
                  {rule.severity}
                </Badge>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Recent Alert Events ({eventsQuery.data?.items.length ?? 0})</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            {eventsQuery.data?.items.map((ev) => (
              <div
                key={ev.id}
                className="flex items-center justify-between gap-2 rounded-md border border-[var(--border)] bg-[#0c0f15] px-3 py-2.5"
              >
                <div>
                  <div className="font-medium text-slate-100">{ev.title}</div>
                  <div className="text-slate-400">
                    status: {ev.status} · quality: {ev.data_quality}
                  </div>
                </div>
                {ev.acknowledged_at ? (
                  <Badge variant="neutral">Acked</Badge>
                ) : (
                  <button
                    type="button"
                    onClick={() => ackMutation.mutate(ev.id)}
                    className="rounded border border-sky-500/40 px-2 py-1 text-[11px] text-sky-300 hover:bg-sky-500/10"
                  >
                    Acknowledge
                  </button>
                )}
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
