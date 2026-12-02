"use client";

import { useQuery } from "@tanstack/react-query";
import { BarChart3, ShieldCheck } from "lucide-react";
import { useState } from "react";
import { OptionChainTable } from "@/components/options/option-chain-table";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { quantApiClient } from "@/lib/api-client";

export default function OptionsAnalyticsPage() {
  const [underlying, setUnderlying] = useState<"NIFTY" | "BANKNIFTY">("NIFTY");
  const [selectedExpiry, setSelectedExpiry] = useState<string>("");
  const [candidateType, setCandidateType] = useState<"CE" | "PE">("CE");

  const expiriesQuery = useQuery({
    queryKey: ["options-expiries", underlying],
    queryFn: () => quantApiClient.getOptionExpiries(underlying),
    retry: false,
  });

  const activeExpiry = selectedExpiry || expiriesQuery.data?.expiries[0] || undefined;

  const chainQuery = useQuery({
    queryKey: ["options-chain", underlying, activeExpiry ?? "latest"],
    queryFn: () => quantApiClient.getOptionChain(underlying, activeExpiry),
    refetchInterval: 15_000,
    retry: false,
  });

  const candidatesQuery = useQuery({
    queryKey: ["options-candidates", underlying, candidateType, activeExpiry ?? "latest"],
    queryFn: () =>
      quantApiClient.getOptionBuyCandidates(underlying, candidateType, activeExpiry),
    refetchInterval: 15_000,
    retry: false,
  });

  const chain = chainQuery.data;
  const candidates = candidatesQuery.data?.candidates ?? [];
  const expiries = expiriesQuery.data?.expiries ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-semibold tracking-tight text-slate-100">
            <BarChart3 className="h-6 w-6 text-sky-400" />
            Options Intelligence
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Deterministic NIFTY &amp; BANKNIFTY intraday CE/PE buying analytics — Black-Scholes
            Greeks, OI walls, Max Pain, and liquidity-filtered contract selection.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {chain?.expiry_risk?.is_expiry_day && (
            <Badge variant="warning">0DTE Expiry Day</Badge>
          )}
          <Badge variant="default">Phase 7 Live</Badge>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <div className="inline-flex rounded-lg border border-slate-800 bg-slate-900 p-1">
          {(["NIFTY", "BANKNIFTY"] as const).map((sym) => (
            <button
              key={sym}
              type="button"
              onClick={() => {
                setUnderlying(sym);
                setSelectedExpiry("");
              }}
              className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
                underlying === sym
                  ? "bg-sky-600 text-white"
                  : "text-slate-400 hover:text-slate-100"
              }`}
            >
              {sym}
            </button>
          ))}
        </div>

        <select
          aria-label="Select Expiry"
          value={activeExpiry ?? ""}
          onChange={(e) => setSelectedExpiry(e.target.value)}
          className="rounded-md border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-slate-100"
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

        {chain?.expiry_risk && (
          <span className="text-xs text-slate-400">{chain.expiry_risk.note}</span>
        )}
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Spot / ATM Strike</CardDescription>
            <CardTitle className="font-mono text-xl">
              {chain?.spot_price ? Number(chain.spot_price).toFixed(2) : "—"}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-slate-400">
            ATM: {chain?.atm_strike ? Number(chain.atm_strike).toFixed(0) : "—"}
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>ATM Straddle / Move</CardDescription>
            <CardTitle className="font-mono text-xl">
              {chain?.atm_straddle_price ? Number(chain.atm_straddle_price).toFixed(2) : "—"}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-slate-400">
            Implied: {chain?.implied_move_pct ? `±${Number(chain.implied_move_pct).toFixed(2)}%` : "—"}
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>PCR (OI / Vol)</CardDescription>
            <CardTitle className="font-mono text-xl">
              {chain?.pcr_oi ? Number(chain.pcr_oi).toFixed(2) : "—"}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-slate-400">
            Vol PCR: {chain?.pcr_volume ? Number(chain.pcr_volume).toFixed(2) : "—"}
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Call / Put OI Walls</CardDescription>
            <CardTitle className="font-mono text-xl">
              {chain?.call_oi_wall ? Number(chain.call_oi_wall).toFixed(0) : "—"} /{" "}
              {chain?.put_oi_wall ? Number(chain.put_oi_wall).toFixed(0) : "—"}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-slate-400">Resistance / Support OI</CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Max Pain</CardDescription>
            <CardTitle className="font-mono text-xl">
              {chain?.max_pain_strike ? Number(chain.max_pain_strike).toFixed(0) : "—"}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-slate-400">
            Quality: {chain?.data_quality ?? "unavailable"}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
          <div>
            <CardTitle className="flex items-center gap-2 text-base">
              <ShieldCheck className="h-4 w-4 text-emerald-400" />
              Intraday Buy-Side Contract Candidates (BUY Only)
            </CardTitle>
            <CardDescription>
              Filtered by liquidity (OI, volume, bid-ask spread cap) and target delta band.
            </CardDescription>
          </div>
          <div className="inline-flex rounded-lg border border-slate-800 bg-slate-900 p-1">
            {(["CE", "PE"] as const).map((t) => (
              <button
                key={t}
                type="button"
                onClick={() => setCandidateType(t)}
                className={`rounded-md px-3 py-1 text-xs font-medium ${
                  candidateType === t
                    ? "bg-sky-600 text-white"
                    : "text-slate-400 hover:text-slate-100"
                }`}
              >
                {t} BUY
              </button>
            ))}
          </div>
        </CardHeader>
        <CardContent>
          {candidates.length === 0 ? (
            <p className="text-sm text-slate-400">
              No liquid {candidateType} buy candidates available for the current snapshot.
            </p>
          ) : (
            <div className="grid gap-3 md:grid-cols-3">
              {candidates.map((c) => (
                <div
                  key={`${c.strike_price}-${c.option_type}`}
                  className="rounded-lg border border-slate-800 bg-slate-900/60 p-3 space-y-1.5"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-sm font-semibold text-slate-100">
                      {underlying} {Number(c.strike_price).toFixed(0)} {c.option_type}
                    </span>
                    <Badge variant="success">Score {c.score}</Badge>
                  </div>
                  <div className="flex items-center justify-between text-xs text-slate-400">
                    <span>Bucket: {c.moneyness_bucket}</span>
                    <span>LTP: ₹{Number(c.ltp).toFixed(2)}</span>
                  </div>
                  <div className="flex items-center justify-between text-xs text-slate-400">
                    <span>Spread: {Number(c.spread_pct).toFixed(2)}%</span>
                    <span>Delta: {c.delta ? Number(c.delta).toFixed(2) : "—"}</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Option Chain Matrix</CardTitle>
          <CardDescription>
            Calls (CE) left · Strike center · Puts (PE) right. Missing quotes remain null (—).
          </CardDescription>
        </CardHeader>
        <CardContent>
          <OptionChainTable
            quotes={chain?.quotes ?? []}
            atmStrike={chain?.atm_strike ?? null}
          />
        </CardContent>
      </Card>
    </div>
  );
}
