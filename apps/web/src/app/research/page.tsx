"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FlaskConical, Play } from "lucide-react";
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

function readMetric(metrics: Record<string, unknown> | null, key: string): string {
  if (!metrics) return "—";
  const val = metrics[key];
  if (val === null || val === undefined) return "—";
  return String(val);
}

export default function ResearchLabPage() {
  const queryClient = useQueryClient();
  const [strategyName, setStrategyName] = useState("vwap_momentum_buy");
  const [datasetId, setDatasetId] = useState("");
  const [walkForwardFolds, setWalkForwardFolds] = useState(3);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const strategiesQuery = useQuery({
    queryKey: ["research-strategies"],
    queryFn: quantApiClient.listResearchStrategies,
    retry: false,
  });

  const datasetsQuery = useQuery({
    queryKey: ["research-datasets"],
    queryFn: quantApiClient.listResearchDatasets,
    retry: false,
  });

  const experimentsQuery = useQuery({
    queryKey: ["research-experiments"],
    queryFn: quantApiClient.listResearchExperiments,
    refetchInterval: 20_000,
    retry: false,
  });

  const datasets = datasetsQuery.data?.datasets ?? [];
  const strategies = strategiesQuery.data?.strategies ?? [];
  const experiments = experimentsQuery.data?.experiments ?? [];
  const activeDatasetId = datasetId || datasets[0]?.id || "";

  const runMutation = useMutation({
    mutationFn: () =>
      quantApiClient.createResearchExperiment({
        strategy_name: strategyName,
        dataset_id: activeDatasetId,
        run_walk_forward: true,
        walk_forward_folds: walkForwardFolds,
        execute_now: true,
      }),
    onSuccess: (detail) => {
      setStatusMessage(
        `Experiment ${detail.experiment.status}: ${detail.trades.length} trade(s) simulated.`,
      );
      void queryClient.invalidateQueries({ queryKey: ["research-experiments"] });
    },
    onError: (err: Error) => setStatusMessage(err.message),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-semibold tracking-tight text-slate-100">
            <FlaskConical className="h-6 w-6 text-sky-400" />
            Quantitative Research Lab
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Zero-lookahead causal backtester for NIFTY &amp; BANKNIFTY intraday CE/PE buying with
            exact-Decimal NSE costs, slippage, and non-overlapping walk-forward validation.
          </p>
        </div>
        <Badge variant="default">Phase 8 Live</Badge>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Launch Reproducible Experiment</CardTitle>
          <CardDescription>
            Runs reviewed StrategyRegistry classes against SHA-256 verified Parquet datasets.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="flex flex-wrap items-end gap-3">
            <label className="flex flex-col gap-1 text-xs text-slate-400">
              Strategy
              <select
                value={strategyName}
                onChange={(e) => setStrategyName(e.target.value)}
                className="rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100"
              >
                {strategies.length === 0 ? (
                  <option value="vwap_momentum_buy">vwap_momentum_buy (v1.0.0)</option>
                ) : (
                  strategies.map((s) => (
                    <option key={s.name} value={s.name}>
                      {s.name} (v{s.version})
                    </option>
                  ))
                )}
              </select>
            </label>

            <label className="flex flex-col gap-1 text-xs text-slate-400">
              Immutable Dataset
              <select
                value={activeDatasetId}
                onChange={(e) => setDatasetId(e.target.value)}
                className="rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100"
              >
                {datasets.length === 0 ? (
                  <option value="">No datasets registered yet</option>
                ) : (
                  datasets.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.name} ({d.instrument} · {d.row_count} bars)
                    </option>
                  ))
                )}
              </select>
            </label>

            <label className="flex flex-col gap-1 text-xs text-slate-400">
              WF Folds
              <input
                type="number"
                min={1}
                max={10}
                value={walkForwardFolds}
                onChange={(e) => setWalkForwardFolds(Number(e.target.value) || 3)}
                className="w-20 rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100"
              />
            </label>

            <button
              type="button"
              onClick={() => runMutation.mutate()}
              disabled={!activeDatasetId || runMutation.isPending}
              className="inline-flex items-center gap-2 rounded-md bg-sky-600 px-4 py-2 text-sm font-medium text-white hover:bg-sky-500 disabled:opacity-50"
            >
              <Play className="h-4 w-4" />
              {runMutation.isPending ? "Running..." : "Run Backtest"}
            </button>
          </div>
          {statusMessage && (
            <p className="text-xs text-sky-300" role="status">
              {statusMessage}
            </p>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Experiment Comparison Ledger</CardTitle>
          <CardDescription>
            Net PnL, NSE Cost Drag, Max Drawdown, Win Rate, Profit Factor, and IS vs. OOS splits.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {experiments.length === 0 ? (
            <p className="text-sm text-slate-400">No experiments recorded yet.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-800 text-slate-400">
                  <tr>
                    <th className="py-2 pr-3">Strategy</th>
                    <th className="py-2 pr-3">Status</th>
                    <th className="py-2 pr-3">Trades</th>
                    <th className="py-2 pr-3">Net PnL (₹)</th>
                    <th className="py-2 pr-3">Costs (₹)</th>
                    <th className="py-2 pr-3">Win %</th>
                    <th className="py-2 pr-3">Max DD (₹)</th>
                    <th className="py-2">WF Overfit</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60 font-mono text-slate-300">
                  {experiments.map((exp) => {
                    const overfit = Boolean(exp.walk_forward_json?.overfit_warning);
                    return (
                      <tr key={exp.id}>
                        <td className="py-2 pr-3">
                          {exp.strategy_name} <span className="text-slate-500">v{exp.strategy_version}</span>
                        </td>
                        <td className="py-2 pr-3">
                          <Badge
                            variant={
                              exp.status === "succeeded"
                                ? "success"
                                : exp.status === "failed"
                                  ? "danger"
                                  : "neutral"
                            }
                          >
                            {exp.status}
                          </Badge>
                        </td>
                        <td className="py-2 pr-3">{readMetric(exp.metrics_json, "total_trades")}</td>
                        <td className="py-2 pr-3">{readMetric(exp.metrics_json, "net_pnl_inr")}</td>
                        <td className="py-2 pr-3">{readMetric(exp.metrics_json, "total_costs_inr")}</td>
                        <td className="py-2 pr-3">{readMetric(exp.metrics_json, "win_rate_pct")}</td>
                        <td className="py-2 pr-3">{readMetric(exp.metrics_json, "max_drawdown_inr")}</td>
                        <td className="py-2">
                          <Badge variant={overfit ? "warning" : "neutral"}>
                            {overfit ? "Warning" : "OK"}
                          </Badge>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Registered Immutable Parquet Datasets</CardTitle>
          <CardDescription>SHA-256 verified before every backtest execution.</CardDescription>
        </CardHeader>
        <CardContent>
          {datasets.length === 0 ? (
            <p className="text-sm text-slate-400">
              No immutable Parquet datasets registered yet.
            </p>
          ) : (
            <div className="space-y-2 text-xs">
              {datasets.map((d) => (
                <div
                  key={d.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800 bg-slate-900/50 px-3 py-2"
                >
                  <div>
                    <span className="font-semibold text-slate-200">{d.name}</span>{" "}
                    <span className="text-slate-400">
                      ({d.instrument} · {d.granularity} · {d.row_count.toLocaleString()} bars)
                    </span>
                  </div>
                  <span className="font-mono text-slate-500">
                    sha256:{d.manifest_sha256.slice(0, 12)}…
                  </span>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
