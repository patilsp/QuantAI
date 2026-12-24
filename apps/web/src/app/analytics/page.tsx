"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { OptionChainTable } from "@/components/options/option-chain-table";
import {
  usePublishSelection,
  useWorkspace,
  type AssistantSelection,
  type WorkspaceInstrument,
} from "@/components/providers/workspace-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { PageHeader, Section } from "@/components/ui/page-header";
import { Skeleton } from "@/components/ui/skeleton";
import { Callout, StateMessage } from "@/components/ui/state-message";
import { ApiClientError, quantApiClient } from "@/lib/api-client";
import { cn, formatIstTime, formatNumber, humanize } from "@/lib/utils";

function SummaryStat({
  label,
  value,
  sub,
}: {
  label: string;
  value: React.ReactNode;
  sub?: React.ReactNode;
}) {
  return (
    <div className="min-w-0 py-1.5">
      <div className="text-xs text-ink-muted">{label}</div>
      <div className="mt-0.5 text-lg font-semibold tabular-nums text-ink">
        {value}
      </div>
      {sub ? <div className="mt-0.5 text-xs text-ink-2">{sub}</div> : null}
    </div>
  );
}

export default function OptionsAnalyticsPage() {
  const { instrument, setInstrument } = useWorkspace();
  const [selectedExpiry, setSelectedExpiry] = useState<string>("");
  const [candidateType, setCandidateType] = useState<"CE" | "PE">("CE");

  const underlying: WorkspaceInstrument = instrument;

  const expiriesQuery = useQuery({
    queryKey: ["options-expiries", underlying],
    queryFn: () => quantApiClient.getOptionExpiries(underlying),
    retry: false,
  });

  const activeExpiry =
    selectedExpiry || expiriesQuery.data?.expiries[0] || undefined;

  const selection = useMemo<AssistantSelection>(
    () => ({
      kind: "option_chain",
      underlying,
      expiry: activeExpiry ?? null,
    }),
    [underlying, activeExpiry],
  );
  usePublishSelection(selection);

  const chainQuery = useQuery({
    queryKey: ["options-chain", underlying, activeExpiry ?? "latest"],
    queryFn: () => quantApiClient.getOptionChain(underlying, activeExpiry),
    refetchInterval: 15_000,
    retry: false,
  });

  const candidatesQuery = useQuery({
    queryKey: [
      "options-candidates",
      underlying,
      candidateType,
      activeExpiry ?? "latest",
    ],
    queryFn: () =>
      quantApiClient.getOptionBuyCandidates(
        underlying,
        candidateType,
        activeExpiry,
      ),
    refetchInterval: 15_000,
    retry: false,
  });

  const chain = chainQuery.data;
  const candidates = candidatesQuery.data?.candidates ?? [];
  const expiries = expiriesQuery.data?.expiries ?? [];

  const isUnauthorized =
    (chainQuery.error instanceof ApiClientError &&
      chainQuery.error.status === 401) ||
    (expiriesQuery.error instanceof ApiClientError &&
      expiriesQuery.error.status === 401);

  const isRefreshing =
    (chainQuery.isFetching && !chainQuery.isPending) ||
    (candidatesQuery.isFetching && !candidatesQuery.isPending);

  const expiryRiskTone = chain?.expiry_risk?.is_past_square_off_cutoff
    ? "danger"
    : chain?.expiry_risk?.is_expiry_day || chain?.expiry_risk?.gamma_risk_elevated
      ? "warning"
      : "info";

  return (
    <div>
      <PageHeader
        title="Options Intelligence"
        description="Deterministic NIFTY & BANKNIFTY intraday CE/PE buying analytics — Black-Scholes Greeks, OI walls, Max Pain, and liquidity-filtered contract selection."
        meta={
          <>
            <span>Underlying: {underlying}</span>
            {chain?.snapshot_exchange_ts ? (
              <span>Snapshot: {formatIstTime(chain.snapshot_exchange_ts)}</span>
            ) : null}
            {isRefreshing ? (
              <span className="text-ink-muted">Updating…</span>
            ) : null}
          </>
        }
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <div
              role="group"
              aria-label="Select underlying"
              className="inline-flex rounded-md border border-line bg-surface p-0.5"
            >
              {(["NIFTY", "BANKNIFTY"] as const).map((sym) => (
                <button
                  key={sym}
                  type="button"
                  aria-pressed={underlying === sym}
                  onClick={() => {
                    setInstrument(sym);
                    setSelectedExpiry("");
                  }}
                  className={cn(
                    "min-h-[32px] rounded px-3 text-xs font-medium transition-colors sm:min-h-[28px]",
                    underlying === sym
                      ? "bg-accent text-accent-contrast"
                      : "text-ink-2 hover:bg-hover hover:text-ink",
                  )}
                >
                  {sym}
                </button>
              ))}
            </div>

            <label className="sr-only" htmlFor="expiry-select">
              Select Expiry
            </label>
            <select
              id="expiry-select"
              aria-label="Select Expiry"
              value={activeExpiry ?? ""}
              onChange={(e) => setSelectedExpiry(e.target.value)}
              className="h-8 rounded-md border border-line-strong bg-canvas px-2.5 text-xs text-ink"
            >
              {expiries.length === 0 ? (
                <option value="">Latest Available Expiry</option>
              ) : (
                expiries.map((exp) => (
                  <option key={exp} value={exp}>
                    Expiry: {exp}
                  </option>
                ))
              )}
            </select>

            {chain?.expiry_risk?.is_expiry_day ? (
              <Badge variant="warning">0DTE Expiry Day</Badge>
            ) : null}
          </div>
        }
      />

      {chain?.expiry_risk ? (
        <Callout tone={expiryRiskTone} className="mb-5">
          <strong>Expiry context:</strong> {chain.expiry_risk.note}
          {chain.expiry_risk.is_past_square_off_cutoff
            ? " Past intraday square-off cutoff."
            : null}
          {chain.expiry_risk.gamma_risk_elevated
            ? " Elevated gamma risk."
            : null}
        </Callout>
      ) : null}

      {isUnauthorized ? (
        <div className="border-t border-line py-5">
          <StateMessage
            tone="signin"
            title="Sign in required"
            description="Sign in to inspect live option chain analytics and buy-side candidates."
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
      ) : chainQuery.isError ? (
        <div className="border-t border-line py-5">
          <StateMessage
            tone="error"
            title="Failed to load option chain"
            description={
              chainQuery.error instanceof Error
                ? chainQuery.error.message
                : "Verify backend connectivity and try again."
            }
            action={
              <Button
                variant="secondary"
                size="sm"
                onClick={() => void chainQuery.refetch()}
              >
                Retry
              </Button>
            }
          />
        </div>
      ) : (
        <>
          {/* Summary metrics */}
          <Section
            id="chain-summary"
            title="Chain Summary"
            description="Key deterministic levels derived from the active option chain snapshot."
            action={
              chain ? (
                <Badge
                  variant={
                    chain.data_quality === "valid"
                      ? "success"
                      : chain.data_quality === "delayed"
                        ? "warning"
                        : "danger"
                  }
                >
                  Quality: {humanize(chain.data_quality)}
                </Badge>
              ) : null
            }
          >
            {chainQuery.isPending ? (
              <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-5">
                <Skeleton className="h-14 w-full" />
                <Skeleton className="h-14 w-full" />
                <Skeleton className="h-14 w-full" />
                <Skeleton className="h-14 w-full" />
                <Skeleton className="h-14 w-full" />
              </div>
            ) : (
              <div className="grid grid-cols-2 gap-x-6 gap-y-2 sm:grid-cols-3 lg:grid-cols-5">
                <SummaryStat
                  label="Spot / ATM Strike"
                  value={formatNumber(chain?.spot_price, 2)}
                  sub={`ATM ${formatNumber(chain?.atm_strike, 0)}`}
                />
                <SummaryStat
                  label="ATM Straddle / Implied Move"
                  value={formatNumber(chain?.atm_straddle_price, 2)}
                  sub={
                    chain?.implied_move_pct
                      ? `±${Number(chain.implied_move_pct).toFixed(2)}%`
                      : "—"
                  }
                />
                <SummaryStat
                  label="PCR (OI / Vol)"
                  value={formatNumber(chain?.pcr_oi, 2)}
                  sub={`Vol PCR ${formatNumber(chain?.pcr_volume, 2)}`}
                />
                <SummaryStat
                  label="Call / Put OI Walls"
                  value={
                    <span>
                      {formatNumber(chain?.call_oi_wall, 0)} /{" "}
                      {formatNumber(chain?.put_oi_wall, 0)}
                    </span>
                  }
                  sub="Resistance / Support OI"
                />
                <SummaryStat
                  label="Max Pain"
                  value={formatNumber(chain?.max_pain_strike, 0)}
                  sub={`Expiry ${chain?.expiry_date ?? "—"}`}
                />
              </div>
            )}
          </Section>

          {/* Intraday Buy-Side Contract Candidates */}
          <Section
            id="buy-candidates"
            title="Intraday Buy-Side Contract Candidates (BUY Only)"
            description="Filtered by liquidity (OI, volume, bid-ask spread cap) and target delta band."
            action={
              <div
                role="group"
                aria-label="Option type for candidates"
                className="inline-flex rounded-md border border-line bg-surface p-0.5"
              >
                {(["CE", "PE"] as const).map((t) => (
                  <button
                    key={t}
                    type="button"
                    aria-pressed={candidateType === t}
                    onClick={() => setCandidateType(t)}
                    className={cn(
                      "rounded px-2.5 py-1 text-xs font-medium transition-colors",
                      candidateType === t
                        ? "bg-accent text-accent-contrast"
                        : "text-ink-2 hover:bg-hover hover:text-ink",
                    )}
                  >
                    {t} BUY
                  </button>
                ))}
              </div>
            }
          >
            {candidatesQuery.isPending ? (
              <div className="space-y-2">
                <Skeleton className="h-9 w-full" />
                <Skeleton className="h-9 w-full" />
              </div>
            ) : candidates.length === 0 ? (
              <StateMessage
                tone="empty"
                title={`No liquid ${candidateType} buy candidates`}
                description="No contracts passed the liquidity and delta-band filters for the current snapshot."
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-sm">
                  <thead>
                    <tr className="border-b border-line text-xs text-ink-muted">
                      <th scope="col" className="py-2 pr-4 text-left font-medium">
                        Contract
                      </th>
                      <th scope="col" className="py-2 px-3 text-left font-medium">
                        Bucket
                      </th>
                      <th scope="col" className="py-2 px-3 text-right font-medium">
                        LTP (₹)
                      </th>
                      <th scope="col" className="py-2 px-3 text-right font-medium">
                        Spread %
                      </th>
                      <th scope="col" className="py-2 px-3 text-right font-medium">
                        Delta
                      </th>
                      <th scope="col" className="py-2 px-3 text-right font-medium">
                        OI
                      </th>
                      <th scope="col" className="py-2 pl-3 text-right font-medium">
                        Score
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line tabular-nums">
                    {candidates.map((c) => (
                      <tr
                        key={`${c.strike_price}-${c.option_type}`}
                        className="hover:bg-hover/60"
                      >
                        <th
                          scope="row"
                          className="py-2 pr-4 text-left font-mono text-xs font-semibold text-ink"
                        >
                          {underlying} {Number(c.strike_price).toFixed(0)}{" "}
                          {c.option_type}
                        </th>
                        <td className="py-2 px-3 text-xs text-ink-2">
                          {humanize(c.moneyness_bucket)}
                        </td>
                        <td className="py-2 px-3 text-right font-medium text-ink">
                          ₹{Number(c.ltp).toFixed(2)}
                        </td>
                        <td className="py-2 px-3 text-right text-ink-2">
                          {Number(c.spread_pct).toFixed(2)}%
                        </td>
                        <td className="py-2 px-3 text-right text-ink-2">
                          {c.delta ? Number(c.delta).toFixed(2) : "—"}
                        </td>
                        <td className="py-2 px-3 text-right text-ink-2">
                          {c.oi.toLocaleString("en-IN")}
                        </td>
                        <td className="py-2 pl-3 text-right">
                          <Badge variant="success">Score {c.score}</Badge>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Section>

          {/* Option Chain Matrix */}
          <Section
            id="option-chain-matrix"
            title="Option Chain Matrix"
            description="Calls (CE) left · Strike center · Puts (PE) right. Missing quotes remain null (—)."
          >
            {chainQuery.isPending ? (
              <div className="space-y-2">
                <Skeleton className="h-8 w-full" />
                <Skeleton className="h-64 w-full" />
              </div>
            ) : (
              <OptionChainTable
                quotes={chain?.quotes ?? []}
                atmStrike={chain?.atm_strike ?? null}
              />
            )}
          </Section>
        </>
      )}
    </div>
  );
}
