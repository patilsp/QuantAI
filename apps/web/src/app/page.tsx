"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Separator } from "@/components/ui/separator";
import { quantApiClient } from "@/lib/api-client";
import { formatInr } from "@/lib/utils";

const ROADMAP_MODULES = [
  {
    name: "Market Intelligence",
    phase: "Phase 2",
    href: "/market",
    detail: "DhanHQ v2 read-only feed, versioned instrument master, immutable Parquet archival.",
  },
  {
    name: "News Intelligence",
    phase: "Phase 3",
    href: "/news",
    detail: "Deduplicated NSE/RBI/SEBI & macro news ingestion with source provenance.",
  },
  {
    name: "Smart Alerts",
    phase: "Phase 3",
    href: "/alerts",
    detail: "Deterministic alert engine with cooldowns and stale-data suppression.",
  },
  {
    name: "Options Analytics",
    phase: "Phase 4",
    href: "/analytics",
    detail: "Pure NumPy/Polars/SciPy Greeks, IV skew, OI shifts, PCR, and liquidity checks.",
  },
];

export default function CommandCenterPage() {
  const systemQuery = useQuery({
    queryKey: ["system-info"],
    queryFn: quantApiClient.getSystemInfo,
  });

  const readinessQuery = useQuery({
    queryKey: ["health-ready"],
    queryFn: quantApiClient.getReadiness,
  });

  const systemInfo = systemQuery.data;
  const readiness = readinessQuery.data;

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-100">
            Command Center
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Phase 0 starter shell — verified system governance, health diagnostics, and roadmap staging.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Badge variant={systemInfo ? "success" : "neutral"}>
            API: {systemInfo ? `v${systemInfo.version}` : systemQuery.isLoading ? "Connecting..." : "Offline"}
          </Badge>
          <Badge
            variant={
              readiness?.status === "ready"
                ? "success"
                : readiness?.status === "degraded"
                  ? "warning"
                  : "neutral"
            }
          >
            Dependencies: {readiness?.status ?? "Unchecked"}
          </Badge>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-4">
        <Card>
          <CardHeader>
            <CardDescription>Configured Capital</CardDescription>
            <CardTitle className="font-mono text-xl">
              {systemInfo ? formatInr(systemInfo.initial_capital_inr) : "—"}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-slate-400">
            Environment-configured baseline from API (never hardcoded).
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardDescription>Tradeable Instruments</CardDescription>
            <CardTitle className="text-xl">
              {systemInfo ? systemInfo.allowed_instruments.join(" / ") : "—"}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-slate-400">
            Intraday options buying (CE / PE) only.
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardDescription>NSE Session Phase</CardDescription>
            <CardTitle className="text-xl uppercase">
              {systemInfo ? systemInfo.market_session_phase.replace("_", " ") : "—"}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-slate-400">
            Computed in Asia/Kolkata from UTC server clock.
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardDescription>Execution Guardrail</CardDescription>
            <CardTitle className="text-xl text-amber-300">Manual Only</CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-slate-400">
            Live order placement APIs are absent by design.
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Module Rollout Status</CardTitle>
          <CardDescription>
            No market data or backtest results are fabricated in Phase 0. Modules activate as each phase completes.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-4 md:grid-cols-2">
            {ROADMAP_MODULES.map((mod) => (
              <Link
                key={mod.name}
                href={mod.href}
                className="group rounded-lg border border-[var(--border)] bg-[#0c0f15] p-4 transition-colors hover:border-sky-500/40"
              >
                <div className="flex items-center justify-between">
                  <span className="text-sm font-medium text-slate-100 group-hover:text-sky-300">
                    {mod.name}
                  </span>
                  <Badge variant="neutral">{mod.phase}</Badge>
                </div>
                <p className="mt-2 text-xs leading-relaxed text-slate-400">
                  {mod.detail}
                </p>
              </Link>
            ))}
          </div>

          <Separator />

          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-400">
            <span>
              Inspect live PostgreSQL, Redis, and governance status in{" "}
              <Link href="/system" className="text-sky-400 hover:underline">
                System Health
              </Link>
              .
            </span>
            <span>Broker scope: DhanHQ API v2 (read-only planned)</span>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
