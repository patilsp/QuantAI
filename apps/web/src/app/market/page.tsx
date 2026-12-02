"use client";

import { useQuery } from "@tanstack/react-query";
import type { InstrumentIntelligenceResponse } from "@quant-ai/api-contracts";
import Link from "next/link";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { quantApiClient } from "@/lib/api-client";

function fmtNum(val: string | number | null | undefined, digits = 2): string {
  if (val === null || val === undefined) {
    return "—";
  }
  const num = typeof val === "string" ? Number(val) : val;
  if (Number.isNaN(num)) {
    return "—";
  }
  return num.toLocaleString("en-IN", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

function trendBadgeVariant(
  direction: string,
): "success" | "danger" | "warning" | "neutral" {
  if (direction === "bullish" || direction === "aligned_bullish" || direction === "above") {
    return "success";
  }
  if (direction === "bearish" || direction === "aligned_bearish" || direction === "below") {
    return "danger";
  }
  if (direction === "mixed" || direction === "neutral" || direction === "inside") {
    return "warning";
  }
  return "neutral";
}

function IndexIntelligenceCard({
  data,
}: {
  data: InstrumentIntelligenceResponse;
}) {
  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between gap-2">
          <div>
            <CardTitle className="text-lg">{data.instrument}</CardTitle>
            <CardDescription>
              Spot &amp; deterministic intraday structure ({data.trade_date_ist})
            </CardDescription>
          </div>
          <Badge variant={trendBadgeVariant(data.mtf_consensus)}>
            MTF: {data.mtf_consensus.replace("_", " ")}
          </Badge>
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex items-baseline justify-between rounded-lg border border-[var(--border)] bg-[#0c0f15] px-4 py-3">
          <div>
            <div className="text-[11px] uppercase tracking-wider text-slate-400">
              Spot Close
            </div>
            <div className="font-mono text-2xl font-semibold text-slate-100">
              {fmtNum(data.spot_close)}
            </div>
          </div>
          <div className="text-right font-mono text-sm">
            <div className="text-slate-300">{fmtNum(data.day_change)}</div>
            <div className="text-xs text-slate-400">
              {data.day_change_pct != null ? `${fmtNum(data.day_change_pct)}%` : "—"}
            </div>
          </div>
        </div>

        <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-3">
          <div className="rounded-md border border-[var(--border)] bg-[#0c0f15] p-2.5">
            <div className="text-slate-400">Session VWAP</div>
            <div className="mt-1 font-mono text-slate-100">
              {fmtNum(data.session_vwap)}
            </div>
            {data.vwap_reason && (
              <div className="mt-0.5 text-[10px] text-slate-500">
                {data.vwap_reason}
              </div>
            )}
          </div>

          <div className="rounded-md border border-[var(--border)] bg-[#0c0f15] p-2.5">
            <div className="text-slate-400">OR 15m (H / L)</div>
            <div className="mt-1 font-mono text-slate-100">
              {fmtNum(data.or_15m_high)} / {fmtNum(data.or_15m_low)}
            </div>
            <Badge
              className="mt-1"
              variant={trendBadgeVariant(data.or_15m_state)}
            >
              {data.or_15m_state}
            </Badge>
          </div>

          <div className="rounded-md border border-[var(--border)] bg-[#0c0f15] p-2.5">
            <div className="text-slate-400">PDH / PDL / PDC</div>
            <div className="mt-1 font-mono text-[11px] text-slate-200">
              H {fmtNum(data.prev_day_high)}
              <br />L {fmtNum(data.prev_day_low)}
              <br />C {fmtNum(data.prev_day_close)}
            </div>
          </div>

          <div className="rounded-md border border-[var(--border)] bg-[#0c0f15] p-2.5">
            <div className="text-slate-400">EMA 9 / 21</div>
            <div className="mt-1 font-mono text-slate-100">
              {fmtNum(data.ema_9)} / {fmtNum(data.ema_21)}
            </div>
          </div>

          <div className="rounded-md border border-[var(--border)] bg-[#0c0f15] p-2.5">
            <div className="text-slate-400">ATR (14)</div>
            <div className="mt-1 font-mono text-slate-100">
              {fmtNum(data.atr_14)}
            </div>
          </div>

          <div className="rounded-md border border-[var(--border)] bg-[#0c0f15] p-2.5">
            <div className="text-slate-400">RSI (14)</div>
            <div className="mt-1 font-mono text-slate-100">
              {fmtNum(data.rsi_14)}
            </div>
          </div>
        </div>

        <div>
          <div className="mb-2 text-xs font-medium text-slate-400">
            Multi-Timeframe Alignment
          </div>
          <div className="grid grid-cols-4 gap-2">
            {data.mtf_timeframes.map((tf) => (
              <div
                key={tf.timeframe}
                className="rounded-md border border-[var(--border)] bg-[#0c0f15] p-2 text-center"
              >
                <div className="font-mono text-xs text-slate-300">
                  {tf.timeframe}
                </div>
                <Badge
                  className="mt-1"
                  variant={trendBadgeVariant(tf.direction)}
                >
                  {tf.direction === "insufficient_data" ? "n/a" : tf.direction}
                </Badge>
              </div>
            ))}
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

export default function MarketIntelligencePage() {
  const overviewQuery = useQuery({
    queryKey: ["intelligence-overview"],
    queryFn: quantApiClient.getMarketOverview,
    refetchInterval: 15_000,
    retry: false,
  });

  if (overviewQuery.isLoading) {
    return (
      <p className="text-sm text-slate-400">
        Loading NIFTY, BANKNIFTY, and INDIAVIX intelligence...
      </p>
    );
  }

  if (overviewQuery.isError || !overviewQuery.data) {
    return (
      <div className="mx-auto max-w-4xl space-y-4">
        <div className="flex items-center justify-between">
          <h1 className="text-2xl font-semibold tracking-tight text-slate-100">
            Market Intelligence
          </h1>
          <Badge variant="warning">Sign-In / Live Feed Required</Badge>
        </div>
        <Card>
          <CardHeader>
            <CardTitle>NIFTY, BANKNIFTY &amp; INDIAVIX Desk</CardTitle>
            <CardDescription>
              Sign in and ensure the FastAPI backend is reachable to inspect live deterministic indicators. No values are fabricated offline.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex gap-3 text-sm">
            <Link
              href="/login"
              className="rounded-md bg-sky-500 px-3.5 py-2 text-xs font-medium text-slate-950 hover:bg-sky-400"
            >
              Sign In
            </Link>
            <Link
              href="/system/feed"
              className="rounded-md border border-[var(--border)] px-3.5 py-2 text-xs text-slate-200 hover:border-slate-500"
            >
              Feed Health
            </Link>
          </CardContent>
        </Card>
      </div>
    );
  }

  const { nifty, banknifty, indiavix, data_quality, session_phase } =
    overviewQuery.data;

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-100">
            Market Intelligence
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Deterministic VWAP, Opening Range, PDH/PDL/PDC, EMA/ATR/RSI, and Multi-Timeframe structure.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Badge variant="neutral">Session: {session_phase}</Badge>
          <Badge
            variant={
              data_quality === "valid"
                ? "success"
                : data_quality === "delayed"
                  ? "warning"
                  : "danger"
            }
          >
            Data Quality: {data_quality}
          </Badge>
        </div>
      </div>

      {data_quality !== "valid" && (
        <div
          role="alert"
          className="rounded-lg border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-xs text-amber-200"
        >
          Market feed data quality is currently <strong>{data_quality}</strong>.
          Verify DhanHQ feed connectivity in{" "}
          <Link href="/system/feed" className="underline">
            Feed Health
          </Link>{" "}
          before relying on intraday levels.
        </div>
      )}

      <Card>
        <CardHeader className="pb-2">
          <div className="flex items-center justify-between">
            <div>
              <CardTitle>INDIAVIX (Volatility Context Only)</CardTitle>
              <CardDescription>
                Non-tradeable volatility regime reference
              </CardDescription>
            </div>
            <Badge variant="default">Regime: {indiavix.regime}</Badge>
          </div>
        </CardHeader>
        <CardContent className="flex flex-wrap items-center gap-6 font-mono text-sm">
          <div>
            <span className="text-xs text-slate-400">Spot: </span>
            <span className="text-lg font-semibold text-slate-100">
              {fmtNum(indiavix.spot_close)}
            </span>
          </div>
          <div>
            <span className="text-xs text-slate-400">Prev Close: </span>
            <span className="text-slate-300">
              {fmtNum(indiavix.prev_day_close)}
            </span>
          </div>
          <div>
            <span className="text-xs text-slate-400">Change: </span>
            <span className="text-slate-300">
              {fmtNum(indiavix.day_change)} (
              {indiavix.day_change_pct != null
                ? `${fmtNum(indiavix.day_change_pct)}%`
                : "—"}
              )
            </span>
          </div>
        </CardContent>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <IndexIntelligenceCard data={nifty} />
        <IndexIntelligenceCard data={banknifty} />
      </div>
    </div>
  );
}
