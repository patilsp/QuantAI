"use client";

import { useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import type {
  InstrumentIntelligenceResponse,
  VixContextResponse,
} from "@quant-ai/api-contracts";
import {
  useWorkspace,
  type WorkspaceInstrument,
} from "@/components/providers/workspace-provider";
import { IntradayRangeBar } from "@/components/market/intraday-range-bar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { PageHeader, Section } from "@/components/ui/page-header";
import { Skeleton } from "@/components/ui/skeleton";
import { Callout, StateMessage } from "@/components/ui/state-message";
import { ApiClientError } from "@/lib/api-client";
import { marketOverviewQuery } from "@/lib/queries";
import {
  cn,
  formatIstDateTime,
  formatIstTime,
  formatNumber,
  formatSignedPercent,
  humanize,
  toNumber,
} from "@/lib/utils";

function useInstrumentSelection(): {
  instrument: WorkspaceInstrument;
  setInstrument: (next: WorkspaceInstrument) => void;
} {
  const [fallback, setFallback] = useState<WorkspaceInstrument>("NIFTY");
  try {
    const ws = useWorkspace();
    return { instrument: ws.instrument, setInstrument: ws.setInstrument };
  } catch {
    return { instrument: fallback, setInstrument: setFallback };
  }
}

function trendBadgeVariant(
  direction: string,
): "success" | "danger" | "warning" | "neutral" {
  if (
    direction === "bullish" ||
    direction === "aligned_bullish" ||
    direction === "above"
  ) {
    return "success";
  }
  if (
    direction === "bearish" ||
    direction === "aligned_bearish" ||
    direction === "below"
  ) {
    return "danger";
  }
  if (direction === "mixed" || direction === "neutral" || direction === "inside") {
    return "warning";
  }
  return "neutral";
}

function qualityBadgeVariant(
  quality: string,
): "success" | "warning" | "danger" | "neutral" {
  if (quality === "valid") return "success";
  if (quality === "delayed") return "warning";
  if (quality === "stale" || quality === "unavailable") return "danger";
  return "neutral";
}

function vixRegimeVariant(
  regime: VixContextResponse["regime"],
): "success" | "warning" | "danger" | "neutral" {
  if (regime === "low" || regime === "normal") return "success";
  if (regime === "elevated") return "warning";
  if (regime === "high") return "danger";
  return "neutral";
}

function signedColorClass(value: string | number | null | undefined): string {
  const n = toNumber(value);
  if (n === null || n === 0) return "text-ink-2";
  return n > 0 ? "text-pos" : "text-neg";
}

function formatSignedNumber(
  value: string | number | null | undefined,
  digits = 2,
): string {
  const n = toNumber(value);
  if (n === null) return "—";
  const sign = n > 0 ? "+" : n < 0 ? "\u2212" : "";
  return `${sign}${formatNumber(Math.abs(n), digits)}`;
}

function MetricCell({
  label,
  value,
  sub,
}: {
  label: string;
  value: React.ReactNode;
  sub?: React.ReactNode;
}) {
  return (
    <div className="min-w-0 py-2">
      <div className="text-xs text-ink-muted">{label}</div>
      <div className="mt-1 text-base font-semibold tabular-nums text-ink">
        {value}
      </div>
      {sub ? <div className="mt-0.5 text-xs text-ink-2">{sub}</div> : null}
    </div>
  );
}

export default function MarketIntelligencePage() {
  const { instrument, setInstrument } = useInstrumentSelection();
  const overviewQuery = useQuery(marketOverviewQuery());

  if (overviewQuery.isPending) {
    return (
      <div>
        <PageHeader
          title="Market Intelligence"
          description="Loading NIFTY, BANKNIFTY, and INDIAVIX intelligence..."
        />
        <div className="space-y-6 border-t border-line py-5">
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
            <Skeleton className="h-14 w-full" />
            <Skeleton className="h-14 w-full" />
            <Skeleton className="h-14 w-full" />
            <Skeleton className="h-14 w-full" />
          </div>
          <Skeleton className="h-40 w-full" />
          <Skeleton className="h-32 w-full" />
        </div>
      </div>
    );
  }

  if (overviewQuery.isError || !overviewQuery.data) {
    const isUnauthorized =
      overviewQuery.error instanceof ApiClientError &&
      overviewQuery.error.status === 401;

    return (
      <div>
        <PageHeader
          title="Market Intelligence"
          description="Deterministic intraday structure for NIFTY, BANKNIFTY, and INDIAVIX."
        />
        <div className="border-t border-line py-5">
          {isUnauthorized ? (
            <StateMessage
              tone="signin"
              title="Sign in required"
              description="Sign in to inspect live deterministic market intelligence. No values are fabricated offline."
              action={
                <Link
                  href="/login"
                  className="inline-flex h-8 items-center rounded-md bg-accent px-3 text-[13px] font-medium text-accent-contrast hover:opacity-90"
                >
                  Sign in
                </Link>
              }
            />
          ) : (
            <StateMessage
              tone="error"
              title="Market intelligence unavailable"
              description={
                overviewQuery.error instanceof Error
                  ? overviewQuery.error.message
                  : "Ensure the FastAPI backend is reachable. No values are fabricated offline."
              }
              action={
                <div className="flex flex-wrap items-center gap-2">
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => void overviewQuery.refetch()}
                  >
                    Retry
                  </Button>
                  <Link
                    href="/system/feed"
                    className="inline-flex h-7 items-center rounded-md border border-line-strong px-2.5 text-[13px] font-medium text-ink hover:bg-hover"
                  >
                    Feed Health
                  </Link>
                </div>
              }
            />
          )}
        </div>
      </div>
    );
  }

  const { nifty, banknifty, indiavix, data_quality, session_phase, computed_at_utc } =
    overviewQuery.data;

  const focused: InstrumentIntelligenceResponse =
    instrument === "BANKNIFTY" ? banknifty : nifty;
  const secondary: InstrumentIntelligenceResponse =
    instrument === "BANKNIFTY" ? nifty : banknifty;

  return (
    <div>
      <PageHeader
        title="Market Intelligence"
        description="Deterministic VWAP, Opening Range, PDH/PDL/PDC, EMA/ATR/RSI, multi-timeframe trend, and recent swings."
        meta={
          <>
            <span>Session: {humanize(session_phase)}</span>
            <span>Updated: {formatIstDateTime(computed_at_utc)}</span>
            {overviewQuery.isFetching ? (
              <span className="text-ink-muted">Updating…</span>
            ) : null}
          </>
        }
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <div
              role="group"
              aria-label="Select primary instrument"
              className="inline-flex rounded-md border border-line bg-surface p-0.5"
            >
              {(["NIFTY", "BANKNIFTY"] as const).map((sym) => (
                <button
                  key={sym}
                  type="button"
                  aria-pressed={instrument === sym}
                  onClick={() => setInstrument(sym)}
                  className={cn(
                    "min-h-[32px] rounded px-3 text-xs font-medium transition-colors sm:min-h-[28px]",
                    instrument === sym
                      ? "bg-accent text-accent-contrast"
                      : "text-ink-2 hover:bg-hover hover:text-ink",
                  )}
                >
                  {sym}
                </button>
              ))}
            </div>
            <Badge variant={qualityBadgeVariant(data_quality)}>
              Data: {humanize(data_quality)}
            </Badge>
          </div>
        }
      />

      {data_quality !== "valid" ? (
        <Callout
          tone={data_quality === "delayed" ? "warning" : "danger"}
          className="mb-5"
        >
          Market feed data quality is currently <strong>{humanize(data_quality)}</strong>.
          Verify DhanHQ feed connectivity in{" "}
          <Link href="/system/feed" className="underline">
            Feed Health
          </Link>{" "}
          before relying on intraday levels.
        </Callout>
      ) : null}

      {/* Focused instrument headline + core intraday structure */}
      <Section
        id="focused-instrument"
        title={focused.instrument}
        description={`Trade date ${focused.trade_date_ist} · Computed ${formatIstTime(focused.computed_at_utc)}`}
        action={
          <Badge variant={trendBadgeVariant(focused.mtf_consensus)}>
            MTF: {humanize(focused.mtf_consensus)}
          </Badge>
        }
      >
        <div className="flex flex-wrap items-baseline justify-between gap-4 border-b border-line pb-4">
          <div>
            <div className="text-xs text-ink-muted">Spot Close</div>
            <div className="mt-0.5 text-3xl font-semibold tabular-nums tracking-tight text-ink">
              {formatNumber(focused.spot_close)}
            </div>
          </div>
          <div className="text-right tabular-nums">
            <div className={cn("text-base font-medium", signedColorClass(focused.day_change))}>
              {formatSignedNumber(focused.day_change)}
            </div>
            <div className={cn("text-xs", signedColorClass(focused.day_change_pct))}>
              {formatSignedPercent(focused.day_change_pct)}
            </div>
          </div>
        </div>

        <div className="mt-4">
          <IntradayRangeBar data={focused} />
        </div>

        <div className="mt-3 grid grid-cols-2 gap-x-6 gap-y-2 sm:grid-cols-3 lg:grid-cols-6">
          <MetricCell
            label="Session VWAP"
            value={
              focused.session_vwap != null
                ? formatNumber(focused.session_vwap)
                : "Unavailable"
            }
            sub={
              focused.session_vwap == null && focused.vwap_reason
                ? humanize(focused.vwap_reason)
                : undefined
            }
          />
          <MetricCell
            label="Opening Range (15m)"
            value={
              <span>
                {formatNumber(focused.or_15m_high)} / {formatNumber(focused.or_15m_low)}
              </span>
            }
            sub={
              <Badge
                className="mt-0.5"
                variant={trendBadgeVariant(focused.or_15m_state)}
              >
                {humanize(focused.or_15m_state)}
              </Badge>
            }
          />
          <MetricCell
            label="Prev Day (H / L / C)"
            value={formatNumber(focused.prev_day_close)}
            sub={
              <span className="tabular-nums">
                H {formatNumber(focused.prev_day_high)} · L{" "}
                {formatNumber(focused.prev_day_low)}
              </span>
            }
          />
          <MetricCell
            label="EMA 9 / 21"
            value={
              <span>
                {formatNumber(focused.ema_9)} / {formatNumber(focused.ema_21)}
              </span>
            }
          />
          <MetricCell
            label="RSI (14)"
            value={formatNumber(focused.rsi_14)}
          />
          <MetricCell
            label="ATR (14)"
            value={formatNumber(focused.atr_14)}
          />
        </div>
      </Section>

      {/* Multi-timeframe trend table */}
      <Section
        id="mtf-trend"
        title="Multi-Timeframe Trend"
        description={`Directional alignment across timeframes for ${focused.instrument}.`}
      >
        {focused.mtf_timeframes.length === 0 ? (
          <StateMessage
            tone="empty"
            title="No timeframe breakdown available"
            description="Waiting for sufficient intraday candles to compute multi-timeframe alignment."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-sm">
              <thead>
                <tr className="border-b border-line text-xs text-ink-muted">
                  <th scope="col" className="py-2 pr-4 text-left font-medium">
                    Timeframe
                  </th>
                  <th scope="col" className="py-2 px-4 text-left font-medium">
                    Direction
                  </th>
                  <th scope="col" className="py-2 px-4 text-right font-medium">
                    Last Close
                  </th>
                  <th scope="col" className="py-2 px-4 text-right font-medium">
                    EMA Fast
                  </th>
                  <th scope="col" className="py-2 pl-4 text-right font-medium">
                    EMA Slow
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {focused.mtf_timeframes.map((tf) => (
                  <tr key={tf.timeframe} className="hover:bg-hover/60">
                    <th
                      scope="row"
                      className="py-2 pr-4 text-left font-mono text-xs font-medium text-ink"
                    >
                      {tf.timeframe}
                    </th>
                    <td className="py-2 px-4">
                      <Badge variant={trendBadgeVariant(tf.direction)}>
                        {tf.direction === "insufficient_data"
                          ? "Insufficient data"
                          : humanize(tf.direction)}
                      </Badge>
                    </td>
                    <td className="py-2 px-4 text-right tabular-nums text-ink">
                      {formatNumber(tf.last_close)}
                    </td>
                    <td className="py-2 px-4 text-right tabular-nums text-ink-2">
                      {formatNumber(tf.ema_fast)}
                    </td>
                    <td className="py-2 pl-4 text-right tabular-nums text-ink-2">
                      {formatNumber(tf.ema_slow)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Section>

      {/* Recent swings */}
      <Section
        id="recent-swings"
        title="Recent Swings"
        description={`Detected intraday swing highs and lows for ${focused.instrument}.`}
      >
        {focused.recent_swings.length === 0 ? (
          <StateMessage
            tone="empty"
            title="No recent swings recorded"
            description="Swing points appear once sufficient intraday price structure forms."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-sm">
              <thead>
                <tr className="border-b border-line text-xs text-ink-muted">
                  <th scope="col" className="py-2 pr-4 text-left font-medium">
                    Time (IST)
                  </th>
                  <th scope="col" className="py-2 px-4 text-left font-medium">
                    Type
                  </th>
                  <th scope="col" className="py-2 pl-4 text-right font-medium">
                    Price
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {focused.recent_swings.map((swing) => (
                  <tr
                    key={`${swing.exchange_ts}-${swing.kind}`}
                    className="hover:bg-hover/60"
                  >
                    <td className="py-2 pr-4 tabular-nums text-xs text-ink-2">
                      {formatIstTime(swing.exchange_ts)}
                    </td>
                    <td className="py-2 px-4">
                      <Badge
                        variant={
                          swing.kind === "swing_high" ? "success" : "danger"
                        }
                      >
                        {swing.kind === "swing_high" ? "Swing High" : "Swing Low"}
                      </Badge>
                    </td>
                    <td className="py-2 pl-4 text-right font-medium tabular-nums text-ink">
                      {formatNumber(swing.price)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Section>

      {/* Compact market context: other index + INDIAVIX */}
      <Section
        id="market-context"
        title="Market Context"
        description="Secondary index reference and INDIAVIX volatility regime (context only, non-tradeable)."
      >
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-sm">
            <thead>
              <tr className="border-b border-line text-xs text-ink-muted">
                <th scope="col" className="py-2 pr-4 text-left font-medium">
                  Instrument
                </th>
                <th scope="col" className="py-2 px-4 text-right font-medium">
                  Spot
                </th>
                <th scope="col" className="py-2 px-4 text-right font-medium">
                  Change
                </th>
                <th scope="col" className="py-2 px-4 text-left font-medium">
                  State / Regime
                </th>
                <th scope="col" className="py-2 pl-4 text-right font-medium">
                  Action
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              <tr className="hover:bg-hover/60">
                <th
                  scope="row"
                  className="py-2.5 pr-4 text-left text-sm font-medium text-ink"
                >
                  {secondary.instrument}
                </th>
                <td className="py-2.5 px-4 text-right font-medium tabular-nums text-ink">
                  {formatNumber(secondary.spot_close)}
                </td>
                <td
                  className={cn(
                    "py-2.5 px-4 text-right tabular-nums text-xs",
                    signedColorClass(secondary.day_change_pct),
                  )}
                >
                  {formatSignedNumber(secondary.day_change)} (
                  {formatSignedPercent(secondary.day_change_pct)})
                </td>
                <td className="py-2.5 px-4">
                  <Badge variant={trendBadgeVariant(secondary.mtf_consensus)}>
                    MTF: {humanize(secondary.mtf_consensus)}
                  </Badge>
                </td>
                <td className="py-2.5 pl-4 text-right">
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() =>
                      setInstrument(secondary.instrument as WorkspaceInstrument)
                    }
                  >
                    Focus {secondary.instrument}
                  </Button>
                </td>
              </tr>

              <tr className="hover:bg-hover/60">
                <th
                  scope="row"
                  className="py-2.5 pr-4 text-left text-sm font-medium text-ink"
                >
                  INDIAVIX{" "}
                  <span className="ml-1 text-xs font-normal text-ink-muted">
                    (context only)
                  </span>
                </th>
                <td className="py-2.5 px-4 text-right font-medium tabular-nums text-ink">
                  {formatNumber(indiavix.spot_close)}
                </td>
                <td
                  className={cn(
                    "py-2.5 px-4 text-right tabular-nums text-xs",
                    signedColorClass(indiavix.day_change_pct),
                  )}
                >
                  {formatSignedNumber(indiavix.day_change)} (
                  {formatSignedPercent(indiavix.day_change_pct)})
                </td>
                <td className="py-2.5 px-4">
                  <Badge variant={vixRegimeVariant(indiavix.regime)}>
                    Regime: {humanize(indiavix.regime)}
                  </Badge>
                </td>
                <td className="py-2.5 pl-4 text-right text-xs tabular-nums text-ink-muted">
                  Prev {formatNumber(indiavix.prev_day_close)}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </Section>
    </div>
  );
}
