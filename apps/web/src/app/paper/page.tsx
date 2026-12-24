"use client";

import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ShieldAlert, ShieldCheck } from "lucide-react";
import { useMemo, useState, type FormEvent } from "react";
import type { PaperEntryResponse, PaperPositionView, RiskProfileView } from "@quant-ai/api-contracts";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { PageHeader, Section } from "@/components/ui/page-header";
import { Skeleton } from "@/components/ui/skeleton";
import { Callout, StateMessage } from "@/components/ui/state-message";
import { useToast } from "@/components/ui/toast";
import { usePublishSelection, type AssistantSelection } from "@/components/providers/workspace-provider";
import { ApiClientError, quantApiClient } from "@/lib/api-client";
import { paperPerformanceQuery, paperPositionsQuery, queryKeys } from "@/lib/queries";
import { cn, formatIstDateTime, formatNumber, toNumber } from "@/lib/utils";

const RISK_PROFILE_KEY = ["risk-profile"] as const;

function isUnauthorized(error: unknown): boolean {
  return error instanceof ApiClientError && error.status === 401;
}

function formatSignedInr(value: string | number | null | undefined): string {
  const numeric = toNumber(value);
  if (numeric === null) return "\u2014";
  const sign = numeric > 0 ? "+" : numeric < 0 ? "\u2212" : "";
  return `${sign}\u20B9${formatNumber(Math.abs(numeric), 2)}`;
}

function formatInrDecimal(value: string | number | null | undefined): string {
  const numeric = toNumber(value);
  if (numeric === null) return "\u2014";
  return `\u20B9${formatNumber(numeric, 2)}`;
}

function pnlTone(value: string | number | null | undefined): string {
  const numeric = toNumber(value);
  if (numeric === null || numeric === 0) return "text-ink";
  return numeric > 0 ? "text-pos" : "text-neg";
}

function positionLabel(pos: PaperPositionView): string {
  const strike = toNumber(pos.strike_price);
  const strikeStr = strike !== null ? strike.toFixed(0) : pos.strike_price;
  return `${pos.instrument} ${strikeStr} ${pos.option_type} (${pos.expiry_date})`;
}

interface RiskEditState {
  allocated_capital_inr: string;
  max_daily_loss_inr: string;
  max_risk_per_trade_inr: string;
  max_deployment_pct: string;
  max_trades_per_day: string;
  max_concurrent_positions: string;
  max_consecutive_losses: string;
}

function riskEditFromProfile(profile: RiskProfileView): RiskEditState {
  return {
    allocated_capital_inr: profile.allocated_capital_inr,
    max_daily_loss_inr: profile.max_daily_loss_inr,
    max_risk_per_trade_inr: profile.max_risk_per_trade_inr,
    max_deployment_pct: profile.max_deployment_pct,
    max_trades_per_day: String(profile.max_trades_per_day),
    max_concurrent_positions: String(profile.max_concurrent_positions),
    max_consecutive_losses: String(profile.max_consecutive_losses),
  };
}

export default function PaperTradingPage() {
  const queryClient = useQueryClient();
  const { notify } = useToast();

  // Entry form state
  const [instrument, setInstrument] = useState<"NIFTY" | "BANKNIFTY">("NIFTY");
  const [optionType, setOptionType] = useState<"CE" | "PE">("CE");
  const [strikePrice, setStrikePrice] = useState("24500");
  const [expiryDate, setExpiryDate] = useState("2026-12-10");
  const [qty, setQty] = useState("75");
  const [refPrice, setRefPrice] = useState("120");
  const [stopLoss, setStopLoss] = useState("105");
  const [entryError, setEntryError] = useState<string | null>(null);
  const [lastEntryResult, setLastEntryResult] = useState<PaperEntryResponse | null>(null);

  // Close position state
  const [closingId, setClosingId] = useState<string | null>(null);
  const [closeError, setCloseError] = useState<string | null>(null);

  // Risk profile edit state
  const [editingRisk, setEditingRisk] = useState(false);
  const [riskForm, setRiskForm] = useState<RiskEditState | null>(null);
  const [riskError, setRiskError] = useState<string | null>(null);

  // Selected position for assistant context
  const [selectedPositionId, setSelectedPositionId] = useState<string | null>(null);

  const profileQuery = useQuery({
    queryKey: RISK_PROFILE_KEY,
    queryFn: quantApiClient.getRiskProfile,
    retry: false,
  });
  const positionsQuery = useQuery(paperPositionsQuery());
  const perfQuery = useQuery(paperPerformanceQuery());

  const profile = profileQuery.data;
  const perf = perfQuery.data;
  const positions = useMemo(() => positionsQuery.data?.positions ?? [], [positionsQuery.data]);

  const openPositions = useMemo(
    () => positions.filter((pos) => pos.status === "open"),
    [positions],
  );
  const closedPositions = useMemo(
    () => positions.filter((pos) => pos.status !== "open"),
    [positions],
  );

  const selectedPosition = useMemo(
    () => positions.find((pos) => pos.id === selectedPositionId) ?? null,
    [positions, selectedPositionId],
  );

  const selectedId = selectedPosition?.id ?? null;
  const selectedLabel = selectedPosition ? positionLabel(selectedPosition) : null;

  const publishedSelection = useMemo<AssistantSelection | null>(() => {
    if (!selectedId || !selectedLabel) return null;
    return { kind: "paper_position", id: selectedId, label: selectedLabel };
  }, [selectedId, selectedLabel]);

  usePublishSelection(publishedSelection);

  const haltMutation = useMutation({
    mutationFn: (manual_halt: boolean) => quantApiClient.updateRiskProfile({ manual_halt }),
    onMutate: () => {
      setRiskError(null);
    },
    onSuccess: (updated) => {
      notify(
        updated.manual_halt
          ? "Manual halt activated — new simulated entries are blocked."
          : "Manual halt cleared — Risk Guardian is active.",
        "success",
      );
      void queryClient.invalidateQueries({ queryKey: RISK_PROFILE_KEY });
      void queryClient.invalidateQueries({ queryKey: queryKeys.paperPerformance });
    },
    onError: (err: Error) => {
      setRiskError(err.message);
      notify(err.message, "error");
    },
  });

  const updateRiskMutation = useMutation({
    mutationFn: (payload: Record<string, unknown>) => quantApiClient.updateRiskProfile(payload),
    onMutate: () => {
      setRiskError(null);
    },
    onSuccess: () => {
      setEditingRisk(false);
      setRiskForm(null);
      notify("Risk profile updated.", "success");
      void queryClient.invalidateQueries({ queryKey: RISK_PROFILE_KEY });
      void queryClient.invalidateQueries({ queryKey: queryKeys.paperPerformance });
    },
    onError: (err: Error) => {
      setRiskError(err.message);
      notify(err.message, "error");
    },
  });

  const entryMutation = useMutation({
    mutationFn: () =>
      quantApiClient.submitPaperEntry(
        {
          instrument,
          option_type: optionType,
          strike_price: Number(strikePrice),
          expiry_date: expiryDate,
          qty: Number(qty),
          reference_price: Number(refPrice),
          stop_loss_price: stopLoss.trim() ? Number(stopLoss) : null,
        },
        `paper-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
      ),
    onMutate: () => {
      setEntryError(null);
    },
    onSuccess: (res) => {
      setLastEntryResult(res);
      notify(
        `Simulated BUY filled @ \u20B9${formatNumber(res.order.fill_price, 2)} (Risk Guardian: ${res.risk_decision}).`,
        "success",
      );
      void queryClient.invalidateQueries({ queryKey: queryKeys.paperPositions });
      void queryClient.invalidateQueries({ queryKey: queryKeys.paperPerformance });
    },
    onError: (err: Error) => {
      setEntryError(err.message);
      notify(err.message, "error");
    },
  });

  const closeMutation = useMutation({
    mutationFn: ({ id, exitPrice }: { id: string; exitPrice: number }) =>
      quantApiClient.closePaperPosition(id, exitPrice),
    onMutate: ({ id }) => {
      setClosingId(id);
      setCloseError(null);
    },
    onSuccess: (pos) => {
      notify(
        `Closed ${positionLabel(pos)}: Realised P&L ${formatSignedInr(pos.realized_pnl_inr)}.`,
        "success",
      );
      void queryClient.invalidateQueries({ queryKey: queryKeys.paperPositions });
      void queryClient.invalidateQueries({ queryKey: queryKeys.paperPerformance });
    },
    onError: (err: Error) => {
      setCloseError(err.message);
      notify(err.message, "error");
    },
    onSettled: () => {
      setClosingId(null);
    },
  });

  function handleEntrySubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    entryMutation.mutate();
  }

  function handleRiskSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!riskForm) return;
    updateRiskMutation.mutate({
      allocated_capital_inr: Number(riskForm.allocated_capital_inr),
      max_daily_loss_inr: Number(riskForm.max_daily_loss_inr),
      max_risk_per_trade_inr: Number(riskForm.max_risk_per_trade_inr),
      max_deployment_pct: Number(riskForm.max_deployment_pct),
      max_trades_per_day: Number(riskForm.max_trades_per_day),
      max_concurrent_positions: Number(riskForm.max_concurrent_positions),
      max_consecutive_losses: Number(riskForm.max_consecutive_losses),
    });
  }

  const unauthorized =
    isUnauthorized(profileQuery.error) ||
    isUnauthorized(positionsQuery.error) ||
    isUnauthorized(perfQuery.error);

  const isBackgroundRefreshing =
    (!perfQuery.isPending && perfQuery.isFetching) ||
    (!positionsQuery.isPending && positionsQuery.isFetching);

  const isHalted = profile?.manual_halt ?? perf?.manual_halt ?? false;

  if (unauthorized) {
    return (
      <div>
        <PageHeader
          title="Paper trading"
          description="Simulated intraday CE/PE BUY desk with NSE cost/slippage modelling and 15:15 IST auto-square-off."
        />
        <Callout tone="warning" className="mb-5">
          Simulated paper trading — no real orders are placed.
        </Callout>
        <StateMessage
          tone="signin"
          title="Sign in required"
          description="Sign in to view simulated paper positions, performance, and Risk Guardian settings."
          action={
            <Link
              href="/login"
              className="inline-flex h-8 items-center rounded-md bg-accent px-3 text-[13px] font-medium text-accent-contrast hover:opacity-90"
            >
              Sign in
            </Link>
          }
        />
      </div>
    );
  }

  return (
    <div>
      <PageHeader
        title="Paper trading"
        description="Risk-controlled intraday CE/PE BUY simulation with NSE cost/slippage and 15:15 IST auto-square-off."
        meta={
          isBackgroundRefreshing ? (
            <span className="text-ink-muted">Updating</span>
          ) : null
        }
        actions={
          <Button
            variant={isHalted ? "danger" : "secondary"}
            size="md"
            disabled={haltMutation.isPending || profileQuery.isPending}
            onClick={() => haltMutation.mutate(!isHalted)}
            className="min-h-[44px] sm:min-h-0"
          >
            {isHalted ? (
              <ShieldAlert aria-hidden="true" className="h-4 w-4" />
            ) : (
              <ShieldCheck aria-hidden="true" className="h-4 w-4" />
            )}
            {haltMutation.isPending
              ? isHalted
                ? "Resuming\u2026"
                : "Halting\u2026"
              : isHalted
                ? "Resume from manual halt"
                : "Activate manual halt"}
          </Button>
        }
      />

      <div className="space-y-2 pb-5">
        <Callout tone="warning">
          Simulated paper trading — no real orders are placed. Every simulated entry is gated by
          deterministic Risk Guardian rules before acceptance.
        </Callout>

        {isHalted ? (
          <Callout tone="danger">
            Manual halt is active. New simulated paper entries are blocked by the Risk Guardian
            until resumed.
          </Callout>
        ) : null}
      </div>

      {/* Performance summary line */}
      <Section
        id="paper-summary"
        title="Performance summary"
        description="Intraday simulated capital allocation, deployment, and realised P&L net of modelled NSE costs."
      >
        {perfQuery.isPending ? (
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-4 lg:grid-cols-7">
            {Array.from({ length: 7 }).map((_, i) => (
              <div key={i} className="space-y-1.5">
                <Skeleton className="h-3 w-16" />
                <Skeleton className="h-5 w-24" />
              </div>
            ))}
          </div>
        ) : perfQuery.isError ? (
          <StateMessage
            tone="error"
            title="Could not load performance summary"
            description={perfQuery.error.message}
            action={
              <Button size="sm" onClick={() => void perfQuery.refetch()}>
                Retry
              </Button>
            }
          />
        ) : (
          <dl className="grid grid-cols-2 gap-x-6 gap-y-4 sm:grid-cols-4 lg:grid-cols-7">
            <div>
              <dt className="text-xs text-ink-muted">Allocated</dt>
              <dd className="mt-0.5 text-sm font-semibold tabular-nums text-ink">
                {formatInrDecimal(perf?.allocated_capital_inr)}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-ink-muted">Deployed</dt>
              <dd className="mt-0.5 text-sm font-semibold tabular-nums text-ink">
                {formatInrDecimal(perf?.currently_deployed_inr)}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-ink-muted">Utilisation</dt>
              <dd className="mt-0.5 text-sm font-semibold tabular-nums text-ink">
                {perf?.capital_utilization_pct !== undefined
                  ? `${formatNumber(perf.capital_utilization_pct, 1)}%`
                  : "\u2014"}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-ink-muted">Realised P&amp;L</dt>
              <dd
                className={cn(
                  "mt-0.5 text-sm font-semibold tabular-nums",
                  pnlTone(perf?.realized_pnl_inr),
                )}
              >
                {formatSignedInr(perf?.realized_pnl_inr)}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-ink-muted">NSE costs</dt>
              <dd className="mt-0.5 text-sm font-semibold tabular-nums text-ink">
                {formatInrDecimal(perf?.total_costs_inr)}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-ink-muted">Win rate</dt>
              <dd className="mt-0.5 text-sm font-semibold tabular-nums text-ink">
                {perf?.win_rate_pct !== null && perf?.win_rate_pct !== undefined
                  ? `${formatNumber(perf.win_rate_pct, 1)}%`
                  : "\u2014"}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-ink-muted">Expectancy</dt>
              <dd
                className={cn(
                  "mt-0.5 text-sm font-semibold tabular-nums",
                  pnlTone(perf?.expectancy_inr),
                )}
              >
                {formatSignedInr(perf?.expectancy_inr)}
              </dd>
            </div>
          </dl>
        )}
      </Section>

      {/* Open positions */}
      <Section
        id="open-positions"
        title="Open positions"
        description="Active intraday simulated option positions. Click a row to attach it as assistant context."
        action={
          <span className="tabular-nums text-ink-muted">{openPositions.length} open</span>
        }
      >
        {closeError ? (
          <div role="alert" className="mb-3">
            <Callout tone="danger">{closeError}</Callout>
          </div>
        ) : null}

        {positionsQuery.isPending ? (
          <div className="space-y-2">
            <Skeleton className="h-8 w-full" />
            <Skeleton className="h-8 w-full" />
          </div>
        ) : positionsQuery.isError ? (
          <StateMessage
            tone="error"
            title="Could not load paper positions"
            description={positionsQuery.error.message}
            action={
              <Button size="sm" onClick={() => void positionsQuery.refetch()}>
                Retry
              </Button>
            }
          />
        ) : openPositions.length === 0 ? (
          <StateMessage
            tone="empty"
            title="No open paper positions"
            description="Submit a simulated BUY entry below to open an intraday position."
          />
        ) : (
          <div className="overflow-x-auto rounded-md border border-line">
            <table className="w-full border-collapse text-left text-sm">
              <thead className="sticky top-0 border-b border-line bg-surface text-xs text-ink-muted">
                <tr>
                  <th scope="col" className="px-3 py-2 font-medium">Contract</th>
                  <th scope="col" className="px-3 py-2 text-right font-medium">Qty</th>
                  <th scope="col" className="px-3 py-2 text-right font-medium">Entry (\u20B9)</th>
                  <th scope="col" className="px-3 py-2 text-right font-medium">Stop loss (\u20B9)</th>
                  <th scope="col" className="px-3 py-2 font-medium">Opened (IST)</th>
                  <th scope="col" className="px-3 py-2 font-medium">Status</th>
                  <th scope="col" className="px-3 py-2 text-right font-medium">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {openPositions.map((pos) => {
                  const isSelected = selectedPositionId === pos.id;
                  const isClosing = closingId === pos.id && closeMutation.isPending;
                  return (
                    <tr
                      key={pos.id}
                      onClick={() =>
                        setSelectedPositionId((prev) => (prev === pos.id ? null : pos.id))
                      }
                      aria-selected={isSelected}
                      className={cn(
                        "cursor-pointer transition-colors hover:bg-hover",
                        isSelected && "bg-selected",
                      )}
                    >
                      <td className="whitespace-nowrap px-3 py-2 font-medium text-ink">
                        {positionLabel(pos)}
                      </td>
                      <td className="whitespace-nowrap px-3 py-2 text-right tabular-nums text-ink">
                        {pos.qty}
                      </td>
                      <td className="whitespace-nowrap px-3 py-2 text-right tabular-nums text-ink">
                        {formatNumber(pos.avg_entry_price, 2)}
                      </td>
                      <td className="whitespace-nowrap px-3 py-2 text-right tabular-nums text-ink-2">
                        {formatNumber(pos.stop_loss_price, 2)}
                      </td>
                      <td className="whitespace-nowrap px-3 py-2 text-xs tabular-nums text-ink-2">
                        {formatIstDateTime(pos.opened_at)}
                      </td>
                      <td className="whitespace-nowrap px-3 py-2">
                        <Badge variant="warning">Open</Badge>
                      </td>
                      <td
                        className="whitespace-nowrap px-3 py-2 text-right"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <Button
                          variant="secondary"
                          size="sm"
                          disabled={isClosing}
                          onClick={() =>
                            closeMutation.mutate({
                              id: pos.id,
                              exitPrice: Number(pos.avg_entry_price),
                            })
                          }
                        >
                          {isClosing ? "Closing\u2026" : "Close @ entry"}
                        </Button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Section>

      {/* Closed trades / history */}
      <Section
        id="closed-positions"
        title="Closed trades"
        description="Completed simulated trades with realised P&L net of modelled NSE costs."
        action={
          <span className="tabular-nums text-ink-muted">{closedPositions.length} closed</span>
        }
      >
        {positionsQuery.isPending ? (
          <Skeleton className="h-8 w-full" />
        ) : positionsQuery.isError ? null : closedPositions.length === 0 ? (
          <StateMessage
            tone="empty"
            title="No closed trades yet"
            description="Closed simulated positions and their net realised P&L appear here."
          />
        ) : (
          <div className="overflow-x-auto rounded-md border border-line">
            <table className="w-full border-collapse text-left text-sm">
              <thead className="sticky top-0 border-b border-line bg-surface text-xs text-ink-muted">
                <tr>
                  <th scope="col" className="px-3 py-2 font-medium">Contract</th>
                  <th scope="col" className="px-3 py-2 text-right font-medium">Qty</th>
                  <th scope="col" className="px-3 py-2 text-right font-medium">Entry (\u20B9)</th>
                  <th scope="col" className="px-3 py-2 text-right font-medium">Exit (\u20B9)</th>
                  <th scope="col" className="px-3 py-2 text-right font-medium">Costs (\u20B9)</th>
                  <th scope="col" className="px-3 py-2 text-right font-medium">Net P&amp;L</th>
                  <th scope="col" className="px-3 py-2 font-medium">Closed (IST)</th>
                  <th scope="col" className="px-3 py-2 font-medium">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {closedPositions.map((pos) => {
                  const isSelected = selectedPositionId === pos.id;
                  return (
                    <tr
                      key={pos.id}
                      onClick={() =>
                        setSelectedPositionId((prev) => (prev === pos.id ? null : pos.id))
                      }
                      aria-selected={isSelected}
                      className={cn(
                        "cursor-pointer transition-colors hover:bg-hover",
                        isSelected && "bg-selected",
                      )}
                    >
                      <td className="whitespace-nowrap px-3 py-2 font-medium text-ink">
                        {positionLabel(pos)}
                      </td>
                      <td className="whitespace-nowrap px-3 py-2 text-right tabular-nums text-ink">
                        {pos.qty}
                      </td>
                      <td className="whitespace-nowrap px-3 py-2 text-right tabular-nums text-ink">
                        {formatNumber(pos.avg_entry_price, 2)}
                      </td>
                      <td className="whitespace-nowrap px-3 py-2 text-right tabular-nums text-ink">
                        {formatNumber(pos.exit_price, 2)}
                      </td>
                      <td className="whitespace-nowrap px-3 py-2 text-right tabular-nums text-ink-2">
                        {formatNumber(pos.costs_inr, 2)}
                      </td>
                      <td
                        className={cn(
                          "whitespace-nowrap px-3 py-2 text-right font-medium tabular-nums",
                          pnlTone(pos.realized_pnl_inr),
                        )}
                      >
                        {formatSignedInr(pos.realized_pnl_inr)}
                      </td>
                      <td className="whitespace-nowrap px-3 py-2 text-xs tabular-nums text-ink-2">
                        {formatIstDateTime(pos.closed_at)}
                      </td>
                      <td className="whitespace-nowrap px-3 py-2">
                        <Badge variant="neutral">{pos.status}</Badge>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Section>

      {/* Simulated BUY entry form */}
      <Section
        id="paper-entry"
        title="Simulated BUY entry"
        description="Intraday option buying only. Evaluated by the deterministic Risk Guardian before fill."
      >
        <form
          onSubmit={handleEntrySubmit}
          className="space-y-4 rounded-md border border-line bg-surface/40 p-4"
        >
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 md:grid-cols-4 lg:grid-cols-7">
            <div className="space-y-1">
              <label htmlFor="paper-instrument" className="block text-xs font-medium text-ink-2">
                Instrument
              </label>
              <select
                id="paper-instrument"
                value={instrument}
                onChange={(e) => setInstrument(e.target.value as "NIFTY" | "BANKNIFTY")}
                className="h-9 w-full rounded-md border border-line-strong bg-canvas px-2.5 text-sm text-ink"
              >
                <option value="NIFTY">NIFTY</option>
                <option value="BANKNIFTY">BANKNIFTY</option>
              </select>
            </div>

            <div className="space-y-1">
              <label htmlFor="paper-option-type" className="block text-xs font-medium text-ink-2">
                Option (BUY)
              </label>
              <select
                id="paper-option-type"
                value={optionType}
                onChange={(e) => setOptionType(e.target.value as "CE" | "PE")}
                className="h-9 w-full rounded-md border border-line-strong bg-canvas px-2.5 text-sm text-ink"
              >
                <option value="CE">CE (BUY)</option>
                <option value="PE">PE (BUY)</option>
              </select>
            </div>

            <div className="space-y-1">
              <label htmlFor="paper-strike" className="block text-xs font-medium text-ink-2">
                Strike
              </label>
              <input
                id="paper-strike"
                type="number"
                step="any"
                required
                value={strikePrice}
                onChange={(e) => setStrikePrice(e.target.value)}
                className="h-9 w-full rounded-md border border-line-strong bg-canvas px-2.5 text-sm tabular-nums text-ink"
              />
            </div>

            <div className="space-y-1">
              <label htmlFor="paper-expiry" className="block text-xs font-medium text-ink-2">
                Expiry
              </label>
              <input
                id="paper-expiry"
                type="text"
                required
                placeholder="YYYY-MM-DD"
                value={expiryDate}
                onChange={(e) => setExpiryDate(e.target.value)}
                className="h-9 w-full rounded-md border border-line-strong bg-canvas px-2.5 text-sm tabular-nums text-ink"
              />
            </div>

            <div className="space-y-1">
              <label htmlFor="paper-qty" className="block text-xs font-medium text-ink-2">
                Qty
              </label>
              <input
                id="paper-qty"
                type="number"
                min={1}
                step={1}
                required
                value={qty}
                onChange={(e) => setQty(e.target.value)}
                className="h-9 w-full rounded-md border border-line-strong bg-canvas px-2.5 text-sm tabular-nums text-ink"
              />
            </div>

            <div className="space-y-1">
              <label htmlFor="paper-ltp" className="block text-xs font-medium text-ink-2">
                Reference LTP (\u20B9)
              </label>
              <input
                id="paper-ltp"
                type="number"
                step="any"
                min={0.05}
                required
                value={refPrice}
                onChange={(e) => setRefPrice(e.target.value)}
                className="h-9 w-full rounded-md border border-line-strong bg-canvas px-2.5 text-sm tabular-nums text-ink"
              />
            </div>

            <div className="space-y-1">
              <label htmlFor="paper-sl" className="block text-xs font-medium text-ink-2">
                Stop loss (\u20B9)
              </label>
              <input
                id="paper-sl"
                type="number"
                step="any"
                value={stopLoss}
                onChange={(e) => setStopLoss(e.target.value)}
                placeholder="Optional"
                className="h-9 w-full rounded-md border border-line-strong bg-canvas px-2.5 text-sm tabular-nums text-ink"
              />
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <Button
              type="submit"
              variant="primary"
              size="md"
              disabled={entryMutation.isPending}
              className="min-h-[44px] sm:min-h-0"
            >
              {entryMutation.isPending ? "Evaluating Risk Gate\u2026" : "Submit paper BUY"}
            </Button>
            <span className="text-xs text-ink-muted">
              Side: BUY &middot; Product: INTRADAY &middot; Simulated only
            </span>
          </div>

          {entryError ? (
            <div role="alert">
              <Callout tone="danger">
                <span className="font-medium">Risk Guardian / entry rejected: </span>
                {entryError}
              </Callout>
            </div>
          ) : null}

          {lastEntryResult ? (
            <div role="status">
              <Callout tone="info">
                <span className="font-medium text-ink">
                  Risk Guardian decision: {lastEntryResult.risk_decision}
                </span>{" "}
                &mdash; Filled {lastEntryResult.order.instrument}{" "}
                {formatNumber(lastEntryResult.order.strike_price, 0)}{" "}
                {lastEntryResult.order.option_type} BUY &times; {lastEntryResult.order.qty} @{" "}
                {formatInrDecimal(lastEntryResult.order.fill_price)} (costs{" "}
                {formatInrDecimal(lastEntryResult.order.costs_inr)}).
              </Callout>
            </div>
          ) : null}
        </form>
      </Section>

      {/* Risk profile section */}
      <Section
        id="risk-profile"
        title="Risk Guardian profile"
        description="Deterministic risk limits enforced before every simulated paper entry."
        action={
          profile && !editingRisk ? (
            <Button
              variant="secondary"
              size="sm"
              onClick={() => {
                setRiskForm(riskEditFromProfile(profile));
                setRiskError(null);
                setEditingRisk(true);
              }}
            >
              Edit limits
            </Button>
          ) : null
        }
      >
        {riskError ? (
          <div role="alert" className="mb-3">
            <Callout tone="danger">{riskError}</Callout>
          </div>
        ) : null}

        {profileQuery.isPending ? (
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
            {Array.from({ length: 4 }).map((_, i) => (
              <Skeleton key={i} className="h-10 w-full" />
            ))}
          </div>
        ) : profileQuery.isError ? (
          <StateMessage
            tone="error"
            title="Could not load Risk Guardian profile"
            description={profileQuery.error.message}
            action={
              <Button size="sm" onClick={() => void profileQuery.refetch()}>
                Retry
              </Button>
            }
          />
        ) : editingRisk && riskForm ? (
          <form
            onSubmit={handleRiskSubmit}
            className="space-y-4 rounded-md border border-line bg-surface/40 p-4"
          >
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <div className="space-y-1">
                <label htmlFor="risk-capital" className="block text-xs font-medium text-ink-2">
                  Allocated capital (\u20B9)
                </label>
                <input
                  id="risk-capital"
                  type="number"
                  step="any"
                  required
                  value={riskForm.allocated_capital_inr}
                  onChange={(e) =>
                    setRiskForm({ ...riskForm, allocated_capital_inr: e.target.value })
                  }
                  className="h-9 w-full rounded-md border border-line-strong bg-canvas px-2.5 text-sm tabular-nums text-ink"
                />
              </div>
              <div className="space-y-1">
                <label htmlFor="risk-daily-loss" className="block text-xs font-medium text-ink-2">
                  Max daily loss (\u20B9)
                </label>
                <input
                  id="risk-daily-loss"
                  type="number"
                  step="any"
                  required
                  value={riskForm.max_daily_loss_inr}
                  onChange={(e) =>
                    setRiskForm({ ...riskForm, max_daily_loss_inr: e.target.value })
                  }
                  className="h-9 w-full rounded-md border border-line-strong bg-canvas px-2.5 text-sm tabular-nums text-ink"
                />
              </div>
              <div className="space-y-1">
                <label htmlFor="risk-per-trade" className="block text-xs font-medium text-ink-2">
                  Max risk / trade (\u20B9)
                </label>
                <input
                  id="risk-per-trade"
                  type="number"
                  step="any"
                  required
                  value={riskForm.max_risk_per_trade_inr}
                  onChange={(e) =>
                    setRiskForm({ ...riskForm, max_risk_per_trade_inr: e.target.value })
                  }
                  className="h-9 w-full rounded-md border border-line-strong bg-canvas px-2.5 text-sm tabular-nums text-ink"
                />
              </div>
              <div className="space-y-1">
                <label htmlFor="risk-deploy-pct" className="block text-xs font-medium text-ink-2">
                  Max deployment (%)
                </label>
                <input
                  id="risk-deploy-pct"
                  type="number"
                  step="any"
                  required
                  value={riskForm.max_deployment_pct}
                  onChange={(e) =>
                    setRiskForm({ ...riskForm, max_deployment_pct: e.target.value })
                  }
                  className="h-9 w-full rounded-md border border-line-strong bg-canvas px-2.5 text-sm tabular-nums text-ink"
                />
              </div>
              <div className="space-y-1">
                <label htmlFor="risk-max-trades" className="block text-xs font-medium text-ink-2">
                  Max trades / day
                </label>
                <input
                  id="risk-max-trades"
                  type="number"
                  min={1}
                  step={1}
                  required
                  value={riskForm.max_trades_per_day}
                  onChange={(e) =>
                    setRiskForm({ ...riskForm, max_trades_per_day: e.target.value })
                  }
                  className="h-9 w-full rounded-md border border-line-strong bg-canvas px-2.5 text-sm tabular-nums text-ink"
                />
              </div>
              <div className="space-y-1">
                <label htmlFor="risk-concurrent" className="block text-xs font-medium text-ink-2">
                  Max concurrent positions
                </label>
                <input
                  id="risk-concurrent"
                  type="number"
                  min={1}
                  step={1}
                  required
                  value={riskForm.max_concurrent_positions}
                  onChange={(e) =>
                    setRiskForm({ ...riskForm, max_concurrent_positions: e.target.value })
                  }
                  className="h-9 w-full rounded-md border border-line-strong bg-canvas px-2.5 text-sm tabular-nums text-ink"
                />
              </div>
              <div className="space-y-1">
                <label htmlFor="risk-consec" className="block text-xs font-medium text-ink-2">
                  Max consecutive losses
                </label>
                <input
                  id="risk-consec"
                  type="number"
                  min={1}
                  step={1}
                  required
                  value={riskForm.max_consecutive_losses}
                  onChange={(e) =>
                    setRiskForm({ ...riskForm, max_consecutive_losses: e.target.value })
                  }
                  className="h-9 w-full rounded-md border border-line-strong bg-canvas px-2.5 text-sm tabular-nums text-ink"
                />
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <Button
                type="submit"
                variant="primary"
                size="sm"
                disabled={updateRiskMutation.isPending}
              >
                {updateRiskMutation.isPending ? "Saving\u2026" : "Save limits"}
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                disabled={updateRiskMutation.isPending}
                onClick={() => {
                  setEditingRisk(false);
                  setRiskForm(null);
                  setRiskError(null);
                }}
              >
                Cancel
              </Button>
            </div>
          </form>
        ) : profile ? (
          <dl className="grid grid-cols-2 gap-x-6 gap-y-4 sm:grid-cols-4">
            <div>
              <dt className="text-xs text-ink-muted">Status</dt>
              <dd className="mt-0.5 text-sm font-medium text-ink">
                <Badge variant={profile.manual_halt ? "danger" : "success"}>
                  {profile.manual_halt ? "Halted" : "Active"}
                </Badge>
              </dd>
            </div>
            <div>
              <dt className="text-xs text-ink-muted">Max daily loss</dt>
              <dd className="mt-0.5 text-sm font-medium tabular-nums text-ink">
                {formatInrDecimal(profile.max_daily_loss_inr)}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-ink-muted">Max risk / trade</dt>
              <dd className="mt-0.5 text-sm font-medium tabular-nums text-ink">
                {formatInrDecimal(profile.max_risk_per_trade_inr)}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-ink-muted">Max deployment</dt>
              <dd className="mt-0.5 text-sm font-medium tabular-nums text-ink">
                {formatNumber(profile.max_deployment_pct, 1)}%
              </dd>
            </div>
            <div>
              <dt className="text-xs text-ink-muted">Max trades / day</dt>
              <dd className="mt-0.5 text-sm font-medium tabular-nums text-ink">
                {profile.max_trades_per_day}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-ink-muted">Max concurrent</dt>
              <dd className="mt-0.5 text-sm font-medium tabular-nums text-ink">
                {profile.max_concurrent_positions}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-ink-muted">Max consecutive losses</dt>
              <dd className="mt-0.5 text-sm font-medium tabular-nums text-ink">
                {profile.max_consecutive_losses}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-ink-muted">Updated</dt>
              <dd className="mt-0.5 text-xs tabular-nums text-ink-2">
                {formatIstDateTime(profile.updated_at)}
              </dd>
            </div>
          </dl>
        ) : null}
      </Section>
    </div>
  );
}
