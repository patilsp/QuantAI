"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type {
  AlertEventListResponse,
  AlertEventSummary,
  AlertSeverity,
  DeliveryChannel,
  RuleType,
} from "@quant-ai/api-contracts";
import {
  AlertOctagon,
  AlertTriangle,
  Bell,
  Check,
  ChevronRight,
  Info,
  ShieldAlert,
} from "lucide-react";
import Link from "next/link";
import { useMemo, useState, type FormEvent } from "react";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { PageHeader, Section } from "@/components/ui/page-header";
import { Skeleton } from "@/components/ui/skeleton";
import { StateMessage } from "@/components/ui/state-message";
import { useToast } from "@/components/ui/toast";
import { ApiClientError, quantApiClient } from "@/lib/api-client";
import { alertEventsQuery, queryKeys } from "@/lib/queries";
import { cn, formatIstDateTime, humanize } from "@/lib/utils";

type EventStatusFilter = "all" | "needs_attention" | "acknowledged" | "suppressed";

function isNeedsAttention(ev: AlertEventSummary): boolean {
  return (
    !ev.acknowledged_at &&
    ev.status !== "suppressed" &&
    ev.status !== "resolved" &&
    ev.status !== "expired"
  );
}

function severityMeta(severity: AlertSeverity): {
  label: string;
  variant: "danger" | "warning" | "default" | "neutral";
  Icon: typeof AlertOctagon;
} {
  switch (severity) {
    case "critical":
      return { label: "Critical", variant: "danger", Icon: AlertOctagon };
    case "high":
      return { label: "High", variant: "warning", Icon: ShieldAlert };
    case "medium":
      return { label: "Medium", variant: "default", Icon: AlertTriangle };
    case "info":
      return { label: "Info", variant: "neutral", Icon: Info };
  }
}

function statusVariant(status: string): "danger" | "warning" | "success" | "neutral" {
  if (status === "fired") return "danger";
  if (status === "active") return "warning";
  if (status === "resolved") return "success";
  return "neutral";
}

function dataQualityVariant(quality: string): "success" | "warning" | "danger" | "neutral" {
  const normalized = quality.toLowerCase();
  if (normalized === "fresh" || normalized === "ok" || normalized === "good") return "success";
  if (normalized.includes("stale") || normalized.includes("degraded")) return "warning";
  if (normalized.includes("missing") || normalized.includes("error")) return "danger";
  return "neutral";
}

export default function SmartAlertsPage() {
  const queryClient = useQueryClient();
  const { notify } = useToast();

  const rulesQuery = useQuery({
    queryKey: ["alert-rules"],
    queryFn: quantApiClient.listAlertRules,
    retry: false,
  });
  const eventsQuery = useQuery(alertEventsQuery());

  const [statusFilter, setStatusFilter] = useState<EventStatusFilter>("all");
  const [name, setName] = useState("");
  const [ruleType, setRuleType] = useState<RuleType>("price");
  const [instrument, setInstrument] = useState<"NIFTY" | "BANKNIFTY" | "INDIAVIX">("NIFTY");
  const [threshold, setThreshold] = useState("24500");
  const [severity, setSeverity] = useState<AlertSeverity>("high");
  const [enableTelegram, setEnableTelegram] = useState(false);
  const [browserPerm, setBrowserPerm] = useState<string>(() => {
    if (typeof window === "undefined" || !("Notification" in window)) return "default";
    return Notification.permission;
  });
  const [feedback, setFeedback] = useState<string | null>(null);

  const createMutation = useMutation({
    mutationFn: quantApiClient.createAlertRule,
    onSuccess: async () => {
      setName("");
      setFeedback("Alert rule created.");
      notify("Alert rule created.", "success");
      await queryClient.invalidateQueries({ queryKey: ["alert-rules"] });
    },
    onError: (err) => {
      const message =
        err instanceof ApiClientError ? err.message : "Failed to create alert rule.";
      setFeedback(message);
      notify(message, "error");
    },
  });

  const ackMutation = useMutation({
    mutationFn: quantApiClient.acknowledgeAlertEvent,
    onMutate: async (eventId: string) => {
      await queryClient.cancelQueries({ queryKey: queryKeys.alertEvents });
      const previous = queryClient.getQueryData<AlertEventListResponse>(
        queryKeys.alertEvents,
      );
      if (previous) {
        const nowIso = new Date().toISOString();
        queryClient.setQueryData<AlertEventListResponse>(queryKeys.alertEvents, {
          ...previous,
          items: previous.items.map((ev) =>
            ev.id === eventId ? { ...ev, acknowledged_at: nowIso } : ev,
          ),
        });
      }
      return { previous };
    },
    onError: (err, _eventId, context) => {
      if (context?.previous) {
        queryClient.setQueryData(queryKeys.alertEvents, context.previous);
      }
      notify(
        err instanceof ApiClientError ? err.message : "Failed to acknowledge alert.",
        "error",
      );
    },
    onSuccess: () => {
      notify("Alert acknowledged.", "success");
    },
    onSettled: async () => {
      await queryClient.invalidateQueries({ queryKey: queryKeys.alertEvents });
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

    const channels: DeliveryChannel[] = enableTelegram
      ? ["in_app", "browser", "telegram"]
      : ["in_app", "browser"];

    createMutation.mutate({
      name,
      rule_type: ruleType,
      instrument: ruleType === "system_health" ? null : instrument,
      condition_json: condition,
      severity,
      channels,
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

  const events = useMemo(() => eventsQuery.data?.items ?? [], [eventsQuery.data?.items]);
  const rules = rulesQuery.data?.items ?? [];

  const counts = useMemo(() => {
    let needsAttention = 0;
    let acknowledged = 0;
    let suppressed = 0;
    for (const ev of events) {
      if (isNeedsAttention(ev)) needsAttention += 1;
      if (ev.acknowledged_at) acknowledged += 1;
      if (ev.status === "suppressed") suppressed += 1;
    }
    return {
      all: events.length,
      needs_attention: needsAttention,
      acknowledged,
      suppressed,
    };
  }, [events]);

  const filteredEvents = useMemo(() => {
    if (statusFilter === "all") return events;
    if (statusFilter === "needs_attention") return events.filter(isNeedsAttention);
    if (statusFilter === "acknowledged") return events.filter((ev) => Boolean(ev.acknowledged_at));
    return events.filter((ev) => ev.status === "suppressed");
  }, [events, statusFilter]);

  const isAuthError =
    (rulesQuery.isError &&
      rulesQuery.error instanceof ApiClientError &&
      rulesQuery.error.status === 401) ||
    (eventsQuery.isError &&
      eventsQuery.error instanceof ApiClientError &&
      eventsQuery.error.status === 401);

  const isUpdating =
    (eventsQuery.isFetching && !eventsQuery.isPending) ||
    (rulesQuery.isFetching && !rulesQuery.isPending);

  const filterTabs: Array<{ id: EventStatusFilter; label: string; count: number }> = [
    { id: "all", label: "All", count: counts.all },
    { id: "needs_attention", label: "Needs attention", count: counts.needs_attention },
    { id: "acknowledged", label: "Acknowledged", count: counts.acknowledged },
    { id: "suppressed", label: "Suppressed", count: counts.suppressed },
  ];

  return (
    <div>
      <PageHeader
        title="Alerts"
        description="Deterministic alerts with cooldown deduplication and automatic stale-data suppression."
        meta={isUpdating ? <span>Updating</span> : undefined}
      />

      {isAuthError ? (
        <Section title="Sign in">
          <StateMessage
            tone="signin"
            title="Sign in required"
            description="Sign in to manage per-user price, technical, volatility, and high-impact news alerts with stale-data suppression."
            action={
              <Link
                href="/login"
                className={cn(buttonVariants({ variant: "primary", size: "sm" }))}
              >
                Sign in
              </Link>
            }
          />
        </Section>
      ) : (
        <>
          <Section
            title="Alert events"
            description="Acknowledge updates immediately and rolls back if the server rejects the request."
            action={
              <div
                role="tablist"
                aria-label="Filter alert events by status"
                className="flex flex-wrap items-center gap-1"
              >
                {filterTabs.map((tab) => {
                  const active = statusFilter === tab.id;
                  return (
                    <button
                      key={tab.id}
                      type="button"
                      role="tab"
                      aria-selected={active}
                      onClick={() => setStatusFilter(tab.id)}
                      className={cn(
                        "inline-flex h-7 items-center gap-1.5 rounded-md px-2.5 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent",
                        active
                          ? "bg-selected text-ink"
                          : "text-ink-2 hover:bg-hover hover:text-ink",
                      )}
                    >
                      <span>{tab.label}</span>
                      <span className="tabular-nums text-ink-muted">{tab.count}</span>
                    </button>
                  );
                })}
              </div>
            }
          >
            {eventsQuery.isPending ? (
              <div className="space-y-2" aria-label="Loading alert events">
                {Array.from({ length: 4 }).map((_, index) => (
                  <Skeleton key={index} className="h-10 w-full" />
                ))}
              </div>
            ) : eventsQuery.isError ? (
              <StateMessage
                tone="error"
                title="Could not load alert events"
                description={
                  eventsQuery.error instanceof ApiClientError
                    ? eventsQuery.error.message
                    : "The alert events endpoint did not respond."
                }
                action={
                  <Button size="sm" onClick={() => void eventsQuery.refetch()}>
                    Retry
                  </Button>
                }
              />
            ) : filteredEvents.length === 0 ? (
              <StateMessage
                tone="empty"
                title={
                  statusFilter === "all"
                    ? "No alert events yet"
                    : `No ${filterTabs.find((t) => t.id === statusFilter)?.label.toLowerCase()} events`
                }
                description={
                  statusFilter === "all"
                    ? "Triggered and suppressed alert events will appear here."
                    : "Try switching the status filter to view other alert events."
                }
              />
            ) : (
              <div className="overflow-x-auto rounded-md border border-line">
                <table className="w-full min-w-[680px] border-collapse text-left text-sm">
                  <thead className="sticky top-0 border-b border-line bg-surface text-xs text-ink-muted">
                    <tr>
                      <th scope="col" className="px-3 py-2 font-medium">
                        Title
                      </th>
                      <th scope="col" className="px-3 py-2 font-medium">
                        Severity
                      </th>
                      <th scope="col" className="px-3 py-2 font-medium">
                        Status
                      </th>
                      <th scope="col" className="px-3 py-2 font-medium">
                        Data quality
                      </th>
                      <th scope="col" className="px-3 py-2 font-medium">
                        Occurred (IST)
                      </th>
                      <th scope="col" className="px-3 py-2 text-right font-medium">
                        Action
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line">
                    {filteredEvents.map((ev) => {
                      const sev = severityMeta(ev.severity);
                      const SevIcon = sev.Icon;
                      return (
                        <tr key={ev.id} className="hover:bg-hover/60">
                          <td className="px-3 py-2.5 font-medium text-ink">{ev.title}</td>
                          <td className="px-3 py-2.5">
                            <Badge variant={sev.variant}>
                              <SevIcon aria-hidden="true" className="h-3 w-3 shrink-0" />
                              <span>{sev.label}</span>
                            </Badge>
                          </td>
                          <td className="px-3 py-2.5">
                            <Badge variant={statusVariant(ev.status)}>
                              {humanize(ev.status)}
                            </Badge>
                          </td>
                          <td className="px-3 py-2.5">
                            <Badge variant={dataQualityVariant(ev.data_quality)}>
                              {humanize(ev.data_quality)}
                            </Badge>
                          </td>
                          <td className="whitespace-nowrap px-3 py-2.5 text-xs tabular-nums text-ink-2">
                            {formatIstDateTime(ev.occurred_at)}
                          </td>
                          <td className="whitespace-nowrap px-3 py-2.5 text-right">
                            {ev.acknowledged_at ? (
                              <span
                                className="inline-flex items-center gap-1 text-xs text-ink-muted"
                                title={`Acknowledged ${formatIstDateTime(ev.acknowledged_at)}`}
                              >
                                <Check aria-hidden="true" className="h-3.5 w-3.5 text-pos" />
                                <span>Acknowledged</span>
                              </span>
                            ) : (
                              <Button
                                size="sm"
                                variant="secondary"
                                onClick={() => ackMutation.mutate(ev.id)}
                                disabled={
                                  ackMutation.isPending && ackMutation.variables === ev.id
                                }
                              >
                                Acknowledge
                              </Button>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </Section>

          <Section
            title="Rules & delivery"
            description="Manage deterministic alert rules and notification channels."
          >
            <div className="space-y-3">
              <details className="group rounded-md border border-line bg-canvas">
                <summary className="flex cursor-pointer list-none items-center justify-between gap-2 px-4 py-3 text-sm font-medium text-ink hover:bg-hover/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent">
                  <span className="inline-flex items-center gap-2">
                    <ChevronRight
                      aria-hidden="true"
                      className="h-4 w-4 text-ink-muted transition-transform group-open:rotate-90"
                    />
                    Create alert rule
                  </span>
                  <span className="text-xs font-normal text-ink-muted">
                    Cooldown minimum 60s
                  </span>
                </summary>

                <form
                  onSubmit={handleCreateRule}
                  className="grid gap-3 border-t border-line p-4 sm:grid-cols-2 lg:grid-cols-4"
                >
                  <div className="space-y-1">
                    <label htmlFor="rule-name" className="block text-xs text-ink-muted">
                      Rule name
                    </label>
                    <input
                      id="rule-name"
                      type="text"
                      required
                      minLength={2}
                      maxLength={120}
                      placeholder="e.g. NIFTY > 24600"
                      value={name}
                      onChange={(e) => setName(e.target.value)}
                      className="h-9 w-full rounded-md border border-line-strong bg-canvas px-3 text-sm text-ink placeholder:text-ink-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                    />
                  </div>

                  <div className="space-y-1">
                    <label htmlFor="rule-type" className="block text-xs text-ink-muted">
                      Rule type
                    </label>
                    <select
                      id="rule-type"
                      value={ruleType}
                      onChange={(e) => setRuleType(e.target.value as RuleType)}
                      className="h-9 w-full rounded-md border border-line-strong bg-canvas px-3 text-sm text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                    >
                      <option value="price">Price</option>
                      <option value="technical">Technical (OR 15m)</option>
                      <option value="volatility">Volatility (VIX)</option>
                      <option value="news">High-Impact News</option>
                      <option value="system_health">System Feed Health</option>
                    </select>
                  </div>

                  <div className="space-y-1">
                    <label htmlFor="rule-instrument" className="block text-xs text-ink-muted">
                      Instrument
                    </label>
                    <select
                      id="rule-instrument"
                      value={instrument}
                      disabled={ruleType === "system_health"}
                      onChange={(e) =>
                        setInstrument(
                          e.target.value as "NIFTY" | "BANKNIFTY" | "INDIAVIX",
                        )
                      }
                      className="h-9 w-full rounded-md border border-line-strong bg-canvas px-3 text-sm text-ink disabled:opacity-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                    >
                      <option value="NIFTY">NIFTY</option>
                      <option value="BANKNIFTY">BANKNIFTY</option>
                      <option value="INDIAVIX">INDIAVIX</option>
                    </select>
                  </div>

                  <div className="grid grid-cols-2 gap-2">
                    <div className="space-y-1">
                      <label htmlFor="rule-threshold" className="block text-xs text-ink-muted">
                        Threshold
                      </label>
                      <input
                        id="rule-threshold"
                        type="text"
                        value={threshold}
                        disabled={ruleType !== "price" && ruleType !== "volatility"}
                        onChange={(e) => setThreshold(e.target.value)}
                        placeholder="24500"
                        className="h-9 w-full rounded-md border border-line-strong bg-canvas px-3 font-mono text-sm tabular-nums text-ink disabled:opacity-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                      />
                    </div>
                    <div className="space-y-1">
                      <label htmlFor="rule-severity" className="block text-xs text-ink-muted">
                        Severity
                      </label>
                      <select
                        id="rule-severity"
                        value={severity}
                        onChange={(e) => setSeverity(e.target.value as AlertSeverity)}
                        className="h-9 w-full rounded-md border border-line-strong bg-canvas px-2 text-sm text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                      >
                        <option value="critical">Critical</option>
                        <option value="high">High</option>
                        <option value="medium">Medium</option>
                        <option value="info">Info</option>
                      </select>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-3 pt-1 sm:col-span-2 lg:col-span-4">
                    <label className="inline-flex items-center gap-2 text-xs text-ink-2">
                      <input
                        type="checkbox"
                        checked={enableTelegram}
                        onChange={(e) => setEnableTelegram(e.target.checked)}
                        className="h-4 w-4 rounded border-line-strong accent-accent"
                      />
                      Include Telegram delivery channel
                    </label>

                    <div className="flex items-center gap-3">
                      {feedback ? (
                        <span className="text-xs text-ink-2" role="status">
                          {feedback}
                        </span>
                      ) : null}
                      <Button
                        type="submit"
                        variant="primary"
                        disabled={createMutation.isPending}
                      >
                        {createMutation.isPending ? "Creating..." : "Create rule"}
                      </Button>
                    </div>
                  </div>
                </form>
              </details>

              <details className="group rounded-md border border-line bg-canvas">
                <summary className="flex cursor-pointer list-none items-center justify-between gap-2 px-4 py-3 text-sm font-medium text-ink hover:bg-hover/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent">
                  <span className="inline-flex items-center gap-2">
                    <ChevronRight
                      aria-hidden="true"
                      className="h-4 w-4 text-ink-muted transition-transform group-open:rotate-90"
                    />
                    Active rules
                  </span>
                  <span className="tabular-nums text-xs font-normal text-ink-muted">
                    {rules.length}
                  </span>
                </summary>

                <div className="border-t border-line p-4">
                  {rulesQuery.isPending ? (
                    <div className="space-y-2">
                      <Skeleton className="h-9 w-full" />
                      <Skeleton className="h-9 w-full" />
                    </div>
                  ) : rulesQuery.isError ? (
                    <StateMessage
                      tone="error"
                      title="Could not load alert rules"
                      description={
                        rulesQuery.error instanceof ApiClientError
                          ? rulesQuery.error.message
                          : "The alert rules endpoint did not respond."
                      }
                      action={
                        <Button size="sm" onClick={() => void rulesQuery.refetch()}>
                          Retry
                        </Button>
                      }
                    />
                  ) : rules.length === 0 ? (
                    <StateMessage
                      tone="empty"
                      title="No alert rules configured"
                      description="Expand Create alert rule above to add a deterministic price, technical, volatility, or news rule."
                    />
                  ) : (
                    <div className="overflow-x-auto">
                      <table className="w-full min-w-[540px] border-collapse text-left text-xs">
                        <thead className="border-b border-line text-ink-muted">
                          <tr>
                            <th scope="col" className="pb-2 pr-3 font-medium">
                              Name
                            </th>
                            <th scope="col" className="pb-2 pr-3 font-medium">
                              Type
                            </th>
                            <th scope="col" className="pb-2 pr-3 font-medium">
                              Instrument
                            </th>
                            <th scope="col" className="pb-2 pr-3 font-medium">
                              Channels
                            </th>
                            <th scope="col" className="pb-2 pr-3 font-medium">
                              Cooldown
                            </th>
                            <th scope="col" className="pb-2 text-right font-medium">
                              Severity
                            </th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-line">
                          {rules.map((rule) => {
                            const sev = severityMeta(rule.severity);
                            const SevIcon = sev.Icon;
                            return (
                              <tr key={rule.id}>
                                <td className="py-2 pr-3 font-medium text-ink">
                                  {rule.name}
                                </td>
                                <td className="py-2 pr-3 text-ink-2">
                                  {humanize(rule.rule_type)}
                                </td>
                                <td className="py-2 pr-3 text-ink-2">
                                  {rule.instrument ?? "System"}
                                </td>
                                <td className="py-2 pr-3 text-ink-2">
                                  {rule.channels.map(humanize).join(", ")}
                                </td>
                                <td className="py-2 pr-3 tabular-nums text-ink-2">
                                  {rule.cooldown_seconds}s
                                </td>
                                <td className="py-2 text-right">
                                  <Badge variant={rule.enabled ? sev.variant : "neutral"}>
                                    <SevIcon aria-hidden="true" className="h-3 w-3 shrink-0" />
                                    <span>
                                      {rule.enabled ? sev.label : `${sev.label} (paused)`}
                                    </span>
                                  </Badge>
                                </td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              </details>

              <details className="group rounded-md border border-line bg-canvas">
                <summary className="flex cursor-pointer list-none items-center justify-between gap-2 px-4 py-3 text-sm font-medium text-ink hover:bg-hover/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent">
                  <span className="inline-flex items-center gap-2">
                    <ChevronRight
                      aria-hidden="true"
                      className="h-4 w-4 text-ink-muted transition-transform group-open:rotate-90"
                    />
                    Browser &amp; Telegram notifications
                  </span>
                  <span className="text-xs font-normal text-ink-muted">
                    Browser: {humanize(browserPerm)}
                  </span>
                </summary>

                <div className="space-y-3 border-t border-line p-4 text-xs text-ink-2">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <p className="font-medium text-ink">Browser notifications</p>
                      <p className="mt-0.5 text-ink-muted">
                        Current permission: {humanize(browserPerm)}.
                      </p>
                    </div>
                    <Button size="sm" onClick={() => void requestBrowserNotifications()}>
                      <Bell aria-hidden="true" className="h-3.5 w-3.5" />
                      Request permission
                    </Button>
                  </div>

                  <div className="border-t border-line pt-3">
                    <p className="font-medium text-ink">Telegram delivery</p>
                    <p className="mt-0.5 text-ink-muted">
                      Enable &ldquo;Include Telegram delivery channel&rdquo; when creating a rule to route fired alerts to Telegram. Bot token and chat ID are configured on the server environment; no separate web configuration endpoint is exposed yet.
                    </p>
                  </div>
                </div>
              </details>
            </div>
          </Section>
        </>
      )}
    </div>
  );
}
