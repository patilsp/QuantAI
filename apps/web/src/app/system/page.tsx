"use client";

import { useQuery } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { PageHeader, Section } from "@/components/ui/page-header";
import { Skeleton } from "@/components/ui/skeleton";
import { StateMessage } from "@/components/ui/state-message";
import { StatusIndicator, type StatusTone } from "@/components/ui/status-indicator";
import { ApiClientError, quantApiClient } from "@/lib/api-client";
import { queryKeys, systemInfoQuery } from "@/lib/queries";
import { formatIstDateTime, formatNumber, humanize } from "@/lib/utils";

function mapDependencyState(status: string): { tone: StatusTone; label: string } {
  const normalized = status.toLowerCase();
  if (normalized === "up" || normalized === "ok" || normalized === "ready" || normalized === "connected") {
    return { tone: "pos", label: "Connected" };
  }
  if (normalized === "delayed" || normalized === "degraded") {
    return { tone: "warn", label: "Delayed" };
  }
  if (normalized === "stale") {
    return { tone: "warn", label: "Stale" };
  }
  if (normalized === "down" || normalized === "disconnected") {
    return { tone: "neg", label: "Disconnected" };
  }
  return { tone: "neutral", label: "Unavailable" };
}

export default function SystemHealthPage() {
  const liveQuery = useQuery({
    queryKey: ["health-live"],
    queryFn: quantApiClient.getLiveness,
    retry: false,
  });

  const readyQuery = useQuery({
    queryKey: queryKeys.healthReady,
    queryFn: quantApiClient.getReadiness,
    retry: false,
  });

  const infoQuery = useQuery({
    ...systemInfoQuery(),
    retry: false,
  });

  const isUpdating =
    (liveQuery.isFetching && !liveQuery.isPending) ||
    (readyQuery.isFetching && !readyQuery.isPending) ||
    (infoQuery.isFetching && !infoQuery.isPending);

  function handleRefresh() {
    void liveQuery.refetch();
    void readyQuery.refetch();
    void infoQuery.refetch();
  }

  const dependencyEntries = readyQuery.data
    ? Object.entries(readyQuery.data.dependencies)
    : [];

  return (
    <div>
      <PageHeader
        title="System health"
        description="Operational probes for FastAPI liveness, dependency readiness, and server-enforced governance invariants."
        meta={isUpdating ? <span>Updating</span> : undefined}
        actions={
          <Button size="sm" onClick={handleRefresh} disabled={isUpdating}>
            Refresh
          </Button>
        }
      />

      <Section
        id="service-status"
        title="Service & dependency status"
        description="Live probe results from /api/v1/health/live and /api/v1/health/ready."
      >
        {liveQuery.isPending && readyQuery.isPending ? (
          <div className="space-y-2">
            <Skeleton className="h-8 w-full" />
            <Skeleton className="h-8 w-full" />
            <Skeleton className="h-8 w-full" />
          </div>
        ) : liveQuery.isError && readyQuery.isError ? (
          <StateMessage
            tone="unavailable"
            title="API unreachable"
            description={
              liveQuery.error instanceof ApiClientError
                ? liveQuery.error.message
                : "Start the FastAPI backend on port 8000 to inspect live probes."
            }
            action={
              <Button size="sm" onClick={handleRefresh}>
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
                      Component
                    </th>
                    <th scope="col" className="py-2 pr-4 font-medium">
                      State
                    </th>
                    <th scope="col" className="py-2 pr-4 text-right font-medium">
                      Latency
                    </th>
                    <th scope="col" className="py-2 font-medium">
                      Notes
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  <tr className="hover:bg-hover/50">
                    <td className="py-2.5 pr-4 font-medium text-ink">
                      FastAPI liveness
                    </td>
                    <td className="py-2.5 pr-4">
                      {liveQuery.isError ? (
                        <StatusIndicator tone="neg" label="Disconnected" />
                      ) : liveQuery.data ? (
                        <StatusIndicator
                          {...mapDependencyState(liveQuery.data.status)}
                        />
                      ) : (
                        <StatusIndicator tone="neutral" label="Unavailable" />
                      )}
                    </td>
                    <td className="py-2.5 pr-4 text-right font-mono text-xs tabular-nums text-ink-2">
                      —
                    </td>
                    <td className="py-2.5 text-xs text-ink-2">
                      {liveQuery.data
                        ? `${liveQuery.data.service} v${liveQuery.data.version} (${liveQuery.data.environment})`
                        : "Probe did not respond"}
                    </td>
                  </tr>

                  <tr className="hover:bg-hover/50">
                    <td className="py-2.5 pr-4 font-medium text-ink">
                      Overall readiness
                    </td>
                    <td className="py-2.5 pr-4">
                      {readyQuery.isError ? (
                        <StatusIndicator tone="neg" label="Disconnected" />
                      ) : readyQuery.data ? (
                        <StatusIndicator
                          {...mapDependencyState(readyQuery.data.status)}
                        />
                      ) : (
                        <StatusIndicator tone="neutral" label="Unavailable" />
                      )}
                    </td>
                    <td className="py-2.5 pr-4 text-right font-mono text-xs tabular-nums text-ink-2">
                      —
                    </td>
                    <td className="py-2.5 text-xs text-ink-2">
                      {readyQuery.data
                        ? `Status: ${humanize(readyQuery.data.status)}`
                        : "Readiness probe unavailable"}
                    </td>
                  </tr>

                  {dependencyEntries.map(([name, dep]) => {
                    const mapped = mapDependencyState(dep.status);
                    return (
                      <tr key={name} className="hover:bg-hover/50">
                        <td className="py-2.5 pr-4 font-medium text-ink">
                          {humanize(name)}
                        </td>
                        <td className="py-2.5 pr-4">
                          <StatusIndicator tone={mapped.tone} label={mapped.label} />
                        </td>
                        <td className="py-2.5 pr-4 text-right font-mono text-xs tabular-nums text-ink-2">
                          {dep.latency_ms != null
                            ? `${formatNumber(dep.latency_ms, 1)} ms`
                            : "—"}
                        </td>
                        <td className="py-2.5 text-xs text-ink-2">
                          {dep.error ?? `Raw state: ${dep.status}`}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            {liveQuery.data ? (
              <details className="rounded-md border border-line px-3 py-2 text-xs text-ink-2">
                <summary className="cursor-pointer font-medium text-ink">
                  Probe diagnostics
                </summary>
                <dl className="mt-2 grid gap-x-6 gap-y-1.5 sm:grid-cols-2">
                  <div>
                    <dt className="text-ink-muted">Service</dt>
                    <dd className="font-mono text-ink">{liveQuery.data.service}</dd>
                  </div>
                  <div>
                    <dt className="text-ink-muted">Version</dt>
                    <dd className="font-mono text-ink">{liveQuery.data.version}</dd>
                  </div>
                  <div>
                    <dt className="text-ink-muted">Environment</dt>
                    <dd className="font-mono text-ink">{liveQuery.data.environment}</dd>
                  </div>
                  <div>
                    <dt className="text-ink-muted">Timestamp (IST)</dt>
                    <dd className="font-mono tabular-nums text-ink">
                      {formatIstDateTime(liveQuery.data.timestamp_utc)}
                    </dd>
                  </div>
                  <div className="sm:col-span-2">
                    <dt className="text-ink-muted">Timestamp (UTC)</dt>
                    <dd className="font-mono tabular-nums text-ink">
                      {liveQuery.data.timestamp_utc}
                    </dd>
                  </div>
                </dl>
              </details>
            ) : null}
          </div>
        )}
      </Section>

      <Section
        id="governance"
        title="Enforced governance invariants"
        description="Verified server-side flags from /api/v1/system/info."
      >
        {infoQuery.isPending ? (
          <div className="space-y-2">
            <Skeleton className="h-8 w-full" />
            <Skeleton className="h-8 w-full" />
          </div>
        ) : infoQuery.isError || !infoQuery.data ? (
          <StateMessage
            tone="unavailable"
            title="Governance info unavailable"
            description="Start the FastAPI backend to inspect live governance flags."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-sm">
              <thead>
                <tr className="border-b border-line text-xs font-medium text-ink-2">
                  <th scope="col" className="py-2 pr-4 font-medium">
                    Control
                  </th>
                  <th scope="col" className="py-2 pr-4 font-medium">
                    State
                  </th>
                  <th scope="col" className="py-2 font-medium">
                    Server value
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                <tr className="hover:bg-hover/50">
                  <td className="py-2.5 pr-4 font-medium text-ink">Live trading</td>
                  <td className="py-2.5 pr-4">
                    <StatusIndicator
                      tone={infoQuery.data.governance.live_trading_enabled ? "neg" : "pos"}
                      label={infoQuery.data.governance.live_trading_enabled ? "Enabled" : "Disabled"}
                    />
                  </td>
                  <td className="py-2.5 font-mono text-xs text-ink-2">
                    {String(infoQuery.data.governance.live_trading_enabled)}
                  </td>
                </tr>
                <tr className="hover:bg-hover/50">
                  <td className="py-2.5 pr-4 font-medium text-ink">
                    Order placement API
                  </td>
                  <td className="py-2.5 pr-4">
                    <StatusIndicator
                      tone={infoQuery.data.governance.order_placement_available ? "neg" : "pos"}
                      label={infoQuery.data.governance.order_placement_available ? "Present" : "Absent"}
                    />
                  </td>
                  <td className="py-2.5 font-mono text-xs text-ink-2">
                    {String(infoQuery.data.governance.order_placement_available)}
                  </td>
                </tr>
                <tr className="hover:bg-hover/50">
                  <td className="py-2.5 pr-4 font-medium text-ink">
                    Public registration
                  </td>
                  <td className="py-2.5 pr-4">
                    <StatusIndicator
                      tone={infoQuery.data.governance.public_registration_enabled ? "warn" : "pos"}
                      label={infoQuery.data.governance.public_registration_enabled ? "Enabled" : "Disabled"}
                    />
                  </td>
                  <td className="py-2.5 font-mono text-xs text-ink-2">
                    {String(infoQuery.data.governance.public_registration_enabled)}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        )}
      </Section>
    </div>
  );
}
