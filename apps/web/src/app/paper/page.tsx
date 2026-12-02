"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ShieldAlert, ShieldCheck, Wallet } from "lucide-react";
import { useState } from "react";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { quantApiClient } from "@/lib/api-client";

export default function PaperTradingPage() {
  const queryClient = useQueryClient();
  const [instrument, setInstrument] = useState<"NIFTY" | "BANKNIFTY">("NIFTY");
  const [optionType, setOptionType] = useState<"CE" | "PE">("CE");
  const [strikePrice, setStrikePrice] = useState("24500");
  const [expiryDate, setExpiryDate] = useState("2026-12-10");
  const [qty, setQty] = useState("75");
  const [refPrice, setRefPrice] = useState("120");
  const [stopLoss, setStopLoss] = useState("105");
  const [feedback, setFeedback] = useState<string | null>(null);

  const profileQuery = useQuery({
    queryKey: ["risk-profile"],
    queryFn: quantApiClient.getRiskProfile,
    retry: false,
  });

  const positionsQuery = useQuery({
    queryKey: ["paper-positions"],
    queryFn: quantApiClient.listPaperPositions,
    refetchInterval: 15_000,
    retry: false,
  });

  const perfQuery = useQuery({
    queryKey: ["paper-performance"],
    queryFn: quantApiClient.getPaperPerformance,
    refetchInterval: 15_000,
    retry: false,
  });

  const haltMutation = useMutation({
    mutationFn: (manual_halt: boolean) => quantApiClient.updateRiskProfile({ manual_halt }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["risk-profile"] });
      void queryClient.invalidateQueries({ queryKey: ["paper-performance"] });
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
          stop_loss_price: stopLoss ? Number(stopLoss) : null,
        },
        `paper-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
      ),
    onSuccess: (res) => {
      setFeedback(`Paper BUY filled @ ₹${res.order.fill_price} (Risk Eval: ${res.risk_decision}).`);
      void queryClient.invalidateQueries({ queryKey: ["paper-positions"] });
      void queryClient.invalidateQueries({ queryKey: ["paper-performance"] });
    },
    onError: (err: Error) => setFeedback(err.message),
  });

  const closeMutation = useMutation({
    mutationFn: ({ id, exitPrice }: { id: string; exitPrice: number }) =>
      quantApiClient.closePaperPosition(id, exitPrice),
    onSuccess: (pos) => {
      setFeedback(`Closed position: Realized PnL ₹${pos.realized_pnl_inr}`);
      void queryClient.invalidateQueries({ queryKey: ["paper-positions"] });
      void queryClient.invalidateQueries({ queryKey: ["paper-performance"] });
    },
    onError: (err: Error) => setFeedback(err.message),
  });

  const profile = profileQuery.data;
  const perf = perfQuery.data;
  const positions = positionsQuery.data?.positions ?? [];

  return (
    <div className="space-y-6">
      <div className="rounded-lg border border-amber-500/40 bg-amber-500/10 px-4 py-2.5 text-xs font-medium text-amber-200">
        PAPER SIMULATION ONLY — NO LIVE BROKER ORDERS. Every simulated entry is gated by
        deterministic Risk Guardian rules before acceptance.
      </div>

      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-semibold tracking-tight text-slate-100">
            <Wallet className="h-6 w-6 text-sky-400" />
            Paper Trading Desk
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Risk-controlled intraday CE/PE BUY simulation with NSE cost/slippage and 15:15 IST
            auto-square-off.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => haltMutation.mutate(!(profile?.manual_halt ?? false))}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium ${
              profile?.manual_halt
                ? "bg-rose-600 text-white hover:bg-rose-500"
                : "border border-slate-700 bg-slate-900 text-slate-200 hover:bg-slate-800"
            }`}
          >
            <ShieldAlert className="h-3.5 w-3.5" />
            {profile?.manual_halt ? "Manual Halt ACTIVE (Click to Resume)" : "Activate Manual Halt"}
          </button>
          <Badge variant="default">Phase 9 Live</Badge>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Allocated Capital</CardDescription>
            <CardTitle className="font-mono text-xl">
              ₹{perf ? Number(perf.allocated_capital_inr).toLocaleString("en-IN") : "1,00,000"}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-slate-400">
            Deployed: {perf ? `${perf.capital_utilization_pct}%` : "—"}
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Realized PnL (Net)</CardDescription>
            <CardTitle className="font-mono text-xl">
              ₹{perf ? perf.realized_pnl_inr : "0.00"}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-slate-400">
            NSE Costs: ₹{perf ? perf.total_costs_inr : "0.00"}
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Win Rate / Expectancy</CardDescription>
            <CardTitle className="font-mono text-xl">
              {perf?.win_rate_pct ? `${perf.win_rate_pct}%` : "—"}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-slate-400">
            Expectancy: {perf?.expectancy_inr ? `₹${perf.expectancy_inr}` : "—"}
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Risk Guardian</CardDescription>
            <CardTitle className="flex items-center gap-1.5 text-xl">
              <ShieldCheck className="h-5 w-5 text-emerald-400" />
              {profile?.manual_halt ? "HALTED" : "ACTIVE"}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-slate-400">
            Daily Loss Cap: ₹{profile?.max_daily_loss_inr ?? "3000.00"}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Simulated BUY INTRADAY Entry Ticket</CardTitle>
          <CardDescription>
            Requires Risk Guardian approval; returns 422 RISK_GATE_BLOCKED if any limit is breached.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-4 lg:grid-cols-7">
            <select
              value={instrument}
              onChange={(e) => setInstrument(e.target.value as "NIFTY" | "BANKNIFTY")}
              className="rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-slate-100"
            >
              <option value="NIFTY">NIFTY</option>
              <option value="BANKNIFTY">BANKNIFTY</option>
            </select>
            <select
              value={optionType}
              onChange={(e) => setOptionType(e.target.value as "CE" | "PE")}
              className="rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-slate-100"
            >
              <option value="CE">CE (BUY)</option>
              <option value="PE">PE (BUY)</option>
            </select>
            <input
              value={strikePrice}
              onChange={(e) => setStrikePrice(e.target.value)}
              placeholder="Strike"
              className="rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-slate-100"
            />
            <input
              value={expiryDate}
              onChange={(e) => setExpiryDate(e.target.value)}
              placeholder="YYYY-MM-DD"
              className="rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-slate-100"
            />
            <input
              value={qty}
              onChange={(e) => setQty(e.target.value)}
              placeholder="Qty"
              className="rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-slate-100"
            />
            <input
              value={refPrice}
              onChange={(e) => setRefPrice(e.target.value)}
              placeholder="LTP ₹"
              className="rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-slate-100"
            />
            <input
              value={stopLoss}
              onChange={(e) => setStopLoss(e.target.value)}
              placeholder="SL ₹"
              className="rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-slate-100"
            />
          </div>
          <button
            type="button"
            onClick={() => entryMutation.mutate()}
            disabled={entryMutation.isPending}
            className="rounded-md bg-sky-600 px-4 py-2 text-xs font-medium text-white hover:bg-sky-500 disabled:opacity-50"
          >
            {entryMutation.isPending ? "Evaluating Risk Gate..." : "Submit Paper BUY"}
          </button>
          {feedback && (
            <p className="text-xs text-sky-300" role="status">
              {feedback}
            </p>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Paper Positions</CardTitle>
          <CardDescription>Open &amp; closed intraday simulated option positions.</CardDescription>
        </CardHeader>
        <CardContent>
          {positions.length === 0 ? (
            <p className="text-sm text-slate-400">No paper positions yet.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-800 text-slate-400">
                  <tr>
                    <th className="py-2 pr-3">Contract</th>
                    <th className="py-2 pr-3">Qty</th>
                    <th className="py-2 pr-3">Entry ₹</th>
                    <th className="py-2 pr-3">Exit ₹</th>
                    <th className="py-2 pr-3">Net PnL ₹</th>
                    <th className="py-2 pr-3">Status</th>
                    <th className="py-2">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60 font-mono text-slate-300">
                  {positions.map((pos) => (
                    <tr key={pos.id}>
                      <td className="py-2 pr-3">
                        {pos.instrument} {Number(pos.strike_price).toFixed(0)} {pos.option_type}
                      </td>
                      <td className="py-2 pr-3">{pos.qty}</td>
                      <td className="py-2 pr-3">{pos.avg_entry_price}</td>
                      <td className="py-2 pr-3">{pos.exit_price ?? "—"}</td>
                      <td className="py-2 pr-3">{pos.realized_pnl_inr ?? "—"}</td>
                      <td className="py-2 pr-3">
                        <Badge variant={pos.status === "open" ? "warning" : "neutral"}>
                          {pos.status}
                        </Badge>
                      </td>
                      <td className="py-2">
                        {pos.status === "open" && (
                          <button
                            type="button"
                            onClick={() =>
                              closeMutation.mutate({
                                id: pos.id,
                                exitPrice: Number(pos.avg_entry_price),
                              })
                            }
                            className="rounded bg-slate-800 px-2 py-1 text-[11px] text-slate-200 hover:bg-slate-700"
                          >
                            Close @ Entry
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
