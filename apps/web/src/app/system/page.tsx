"use client";

import { useQuery } from "@tanstack/react-query";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { quantApiClient } from "@/lib/api-client";

export default function SystemHealthPage() {
  const liveQuery = useQuery({
    queryKey: ["health-live"],
    queryFn: quantApiClient.getLiveness,
  });

  const readyQuery = useQuery({
    queryKey: ["health-ready"],
    queryFn: quantApiClient.getReadiness,
  });

  const infoQuery = useQuery({
    queryKey: ["system-info"],
    queryFn: quantApiClient.getSystemInfo,
  });

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-100">
          System Health &amp; Governance
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Live probes against FastAPI (`/api/v1/health/live`, `/api/v1/health/ready`, `/api/v1/system/info`).
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>API Liveness</CardTitle>
            <CardDescription>/api/v1/health/live</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            {liveQuery.isLoading && <p className="text-slate-400">Checking API liveness...</p>}
            {liveQuery.isError && (
              <Badge variant="danger">Unreachable — start FastAPI on port 8000</Badge>
            )}
            {liveQuery.data && (
              <div className="space-y-1.5 font-mono text-slate-300">
                <div>Status: <Badge variant="success">{liveQuery.data.status}</Badge></div>
                <div>Service: {liveQuery.data.service}</div>
                <div>Version: {liveQuery.data.version}</div>
                <div>Environment: {liveQuery.data.environment}</div>
                <div>UTC: {liveQuery.data.timestamp_utc}</div>
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Dependency Readiness</CardTitle>
            <CardDescription>/api/v1/health/ready</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            {readyQuery.isLoading && <p className="text-slate-400">Checking PostgreSQL &amp; Redis...</p>}
            {readyQuery.isError && (
              <Badge variant="danger">API unreachable</Badge>
            )}
            {readyQuery.data && (
              <div className="space-y-2">
                <div>
                  Overall:{" "}
                  <Badge variant={readyQuery.data.status === "ready" ? "success" : "warning"}>
                    {readyQuery.data.status}
                  </Badge>
                </div>
                {Object.entries(readyQuery.data.dependencies).map(([name, dep]) => (
                  <div
                    key={name}
                    className="flex items-center justify-between rounded-md border border-[var(--border)] bg-[#0c0f15] px-3 py-2 font-mono"
                  >
                    <span className="uppercase text-slate-200">{name}</span>
                    <div className="flex items-center gap-2">
                      {dep.latency_ms != null && (
                        <span className="text-slate-400">{dep.latency_ms} ms</span>
                      )}
                      <Badge variant={dep.status === "up" ? "success" : "danger"}>
                        {dep.status}
                      </Badge>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Enforced Governance Flags</CardTitle>
          <CardDescription>Verified server-side invariants from /api/v1/system/info</CardDescription>
        </CardHeader>
        <CardContent className="text-xs text-slate-300">
          {infoQuery.data ? (
            <div className="grid gap-3 sm:grid-cols-2 md:grid-cols-3">
              <div className="rounded-md border border-[var(--border)] bg-[#0c0f15] p-3">
                <div className="text-slate-400">Live Trading</div>
                <div className="mt-1 font-mono text-emerald-300">
                  {String(infoQuery.data.governance.live_trading_enabled)}
                </div>
              </div>
              <div className="rounded-md border border-[var(--border)] bg-[#0c0f15] p-3">
                <div className="text-slate-400">Order Placement API</div>
                <div className="mt-1 font-mono text-emerald-300">
                  {String(infoQuery.data.governance.order_placement_available)}
                </div>
              </div>
              <div className="rounded-md border border-[var(--border)] bg-[#0c0f15] p-3">
                <div className="text-slate-400">Public Registration</div>
                <div className="mt-1 font-mono text-emerald-300">
                  {String(infoQuery.data.governance.public_registration_enabled)}
                </div>
              </div>
            </div>
          ) : (
            <p className="text-slate-400">
              Start the FastAPI backend to inspect live governance flags.
            </p>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
