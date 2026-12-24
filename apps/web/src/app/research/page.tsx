"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2, Play } from "lucide-react";
import Link from "next/link";
import { useMemo, useState } from "react";
import {
  usePublishSelection,
  type AssistantSelection,
} from "@/components/providers/workspace-provider";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { PageHeader, Section } from "@/components/ui/page-header";
import { Skeleton } from "@/components/ui/skeleton";
import { Callout, StateMessage } from "@/components/ui/state-message";
import { useToast } from "@/components/ui/toast";
import { ApiClientError, quantApiClient } from "@/lib/api-client";
import { cn, formatIstDateTime, formatNumber, humanize, toNumber } from "@/lib/utils";

function isUnauthorized(error: unknown): boolean {
  return error instanceof ApiClientError && error.status === 401;
}

function formatMetricNumber(
  metrics: Record<string, unknown> | null,
  key: string,
  digits = 2,
): string {
  if (!metrics) return "—";
  const raw = metrics[key];
  if (raw === null || raw === undefined) return "—";
  if (typeof raw === "number" || typeof raw === "string") {
    return formatNumber(raw, digits);
  }
  return String(raw);
}

function formatMetricSignedInr(metrics: Record<string, unknown> | null, key: string): {
  text: string;
  tone: "pos" | "neg" | "neutral";
} {
  if (!metrics) return { text: "—", tone: "neutral" };
  const raw = metrics[key];
  const numeric = typeof raw === "number" || typeof raw === "string" ? toNumber(raw) : null;
  if (numeric === null) return { text: "—", tone: "neutral" };
  const sign = numeric > 0 ? "+" : numeric < 0 ? "−" : "";
  const formatted = `${sign}₹${formatNumber(Math.abs(numeric), 2)}`;
  const tone = numeric > 0 ? "pos" : numeric < 0 ? "neg" : "neutral";
  return { text: formatted, tone };
}

function formatPrimitiveEntries(record: Record<string, unknown> | null | undefined): {
  key: string;
  value: string;
}[] {
  if (!record) return [];
  const entries: { key: string; value: string }[] = [];
  for (const [key, raw] of Object.entries(record)) {
    if (raw === null || raw === undefined) {
      entries.push({ key: humanize(key), value: "—" });
    } else if (typeof raw === "string") {
      entries.push({ key: humanize(key), value: raw });
    } else if (typeof raw === "number") {
      entries.push({ key: humanize(key), value: formatNumber(raw, Number.isInteger(raw) ? 0 : 2) });
    } else if (typeof raw === "boolean") {
      entries.push({ key: humanize(key), value: raw ? "Yes" : "No" });
    }
  }
  return entries;
}

export default function ResearchLabPage() {
  const queryClient = useQueryClient();
  const { notify } = useToast();

  const [strategyName, setStrategyName] = useState("vwap_momentum_buy");
  const [datasetId, setDatasetId] = useState("");
  const [walkForwardFolds, setWalkForwardFolds] = useState(3);
  const [formError, setFormError] = useState<string | null>(null);
  const [selectedItem, setSelectedItem] = useState<{ id: string; title: string } | null>(null);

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

  const datasets = useMemo(
    () => datasetsQuery.data?.datasets ?? [],
    [datasetsQuery.data?.datasets],
  );
  const strategies = strategiesQuery.data?.strategies ?? [];
  const experiments = useMemo(
    () => experimentsQuery.data?.experiments ?? [],
    [experimentsQuery.data?.experiments],
  );
  const activeDatasetId = datasetId || datasets[0]?.id || "";

  const selectionId = selectedItem?.id ?? null;
  const selectionTitle = selectedItem?.title ?? null;

  const publishedSelection = useMemo<AssistantSelection | null>(() => {
    if (!selectionId || !selectionTitle) return null;
    return { kind: "research_item", id: selectionId, title: selectionTitle };
  }, [selectionId, selectionTitle]);

  usePublishSelection(publishedSelection);

  const runMutation = useMutation({
    mutationFn: () =>
      quantApiClient.createResearchExperiment({
        strategy_name: strategyName,
        dataset_id: activeDatasetId,
        run_walk_forward: true,
        walk_forward_folds: walkForwardFolds,
        execute_now: true,
      }),
    onMutate: () => {
      setFormError(null);
    },
    onSuccess: (detail) => {
      notify(
        `Experiment ${detail.experiment.status}: ${detail.trades.length} trade(s) simulated.`,
        detail.experiment.status === "failed" ? "error" : "success",
      );
      setSelectedItem({
        id: detail.experiment.id,
        title: `${detail.experiment.strategy_name} v${detail.experiment.strategy_version}`,
      });
      void queryClient.invalidateQueries({ queryKey: ["research-experiments"] });
    },
    onError: (err: Error) => {
      setFormError(err.message);
      notify(err.message, "error");
    },
  });

  const authError =
    isUnauthorized(strategiesQuery.error) ||
    isUnauthorized(datasetsQuery.error) ||
    isUnauthorized(experimentsQuery.error);

  const datasetById = useMemo(
    () => new Map(datasets.map((dataset) => [dataset.id, dataset])),
    [datasets],
  );

  const selectedExperiment = useMemo(
    () => experiments.find((exp) => exp.id === selectionId) ?? null,
    [experiments, selectionId],
  );

  return (
    <div>
      <PageHeader
        title="Quantitative Research Lab"
        description="Zero-lookahead causal backtester for NIFTY & BANKNIFTY intraday CE/PE buying with exact-Decimal NSE costs, slippage, and non-overlapping walk-forward validation."
        meta={
          !authError ? (
            <>
              <span>
                Strategies:{" "}
                <strong className="font-medium tabular-nums text-ink">{strategies.length}</strong>
              </span>
              <span>
                Datasets:{" "}
                <strong className="font-medium tabular-nums text-ink">{datasets.length}</strong>
              </span>
              <span>
                Experiments:{" "}
                <strong className="font-medium tabular-nums text-ink">{experiments.length}</strong>
              </span>
            </>
          ) : null
        }
      />

      {authError ? (
        <div className="border-t border-line py-5">
          <StateMessage
            tone="signin"
            title="Sign in to access the Research Lab"
            description="Strategies, verified Parquet datasets, and backtest experiments require an authenticated session."
            action={
              <Link href="/login" className={buttonVariants({ variant: "primary", size: "sm" })}>
                Sign in
              </Link>
            }
          />
        </div>
      ) : (
        <>
          <Section
            id="launch-experiment"
            title="Launch Reproducible Experiment"
            description="Runs reviewed StrategyRegistry classes against SHA-256 verified Parquet datasets."
          >
            <div className="rounded-md border border-line bg-surface/50 p-4">
              <div className="flex flex-wrap items-end gap-3">
                <label className="flex min-w-[200px] flex-1 flex-col gap-1 text-xs text-ink-2">
                  <span>Strategy</span>
                  <select
                    value={strategyName}
                    onChange={(e) => setStrategyName(e.target.value)}
                    className="h-9 rounded-md border border-line-strong bg-canvas px-2.5 text-sm text-ink"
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

                <label className="flex min-w-[220px] flex-1 flex-col gap-1 text-xs text-ink-2">
                  <span>Immutable Dataset</span>
                  <select
                    value={activeDatasetId}
                    onChange={(e) => setDatasetId(e.target.value)}
                    className="h-9 rounded-md border border-line-strong bg-canvas px-2.5 text-sm text-ink"
                  >
                    {datasets.length === 0 ? (
                      <option value="">No datasets registered yet</option>
                    ) : (
                      datasets.map((d) => (
                        <option key={d.id} value={d.id}>
                          {d.name} ({d.instrument} · {formatNumber(d.row_count, 0)} bars)
                        </option>
                      ))
                    )}
                  </select>
                </label>

                <label className="flex w-24 flex-col gap-1 text-xs text-ink-2">
                  <span>WF Folds</span>
                  <input
                    type="number"
                    min={1}
                    max={10}
                    value={walkForwardFolds}
                    onChange={(e) => {
                      const parsed = Number(e.target.value);
                      setWalkForwardFolds(
                        Number.isFinite(parsed) && parsed >= 1 && parsed <= 10 ? parsed : 3,
                      );
                    }}
                    className="h-9 rounded-md border border-line-strong bg-canvas px-2.5 text-sm tabular-nums text-ink"
                  />
                </label>

                <Button
                  variant="primary"
                  size="md"
                  className="min-h-10 sm:min-h-9"
                  disabled={!activeDatasetId || runMutation.isPending}
                  onClick={() => runMutation.mutate()}
                >
                  {runMutation.isPending ? (
                    <>
                      <Loader2 aria-hidden="true" className="h-3.5 w-3.5 animate-spin" />
                      <span>Running…</span>
                    </>
                  ) : (
                    <>
                      <Play aria-hidden="true" className="h-3.5 w-3.5" />
                      <span>Run Backtest</span>
                    </>
                  )}
                </Button>
              </div>

              {formError ? (
                <Callout tone="danger" className="mt-3">
                  {formError}
                </Callout>
              ) : null}
            </div>
          </Section>

          <Section
            id="experiments"
            title="Experiments"
            description="Net PnL, NSE cost drag, max drawdown, win rate, and walk-forward validation. Select an experiment to inspect supporting evidence."
            action={
              experimentsQuery.isFetching && !experimentsQuery.isPending ? (
                <span className="text-ink-muted">Updating</span>
              ) : null
            }
          >
            {experimentsQuery.isPending ? (
              <div className="space-y-2">
                <Skeleton className="h-9 w-full" />
                <Skeleton className="h-9 w-full" />
                <Skeleton className="h-9 w-full" />
              </div>
            ) : experimentsQuery.isError ? (
              <StateMessage
                tone="error"
                title="Could not load experiments"
                description={experimentsQuery.error.message}
                action={
                  <Button size="sm" onClick={() => void experimentsQuery.refetch()}>
                    Retry
                  </Button>
                }
              />
            ) : experiments.length === 0 ? (
              <StateMessage
                tone="empty"
                title="No experiments recorded yet"
                description="Run a reproducible backtest above to compare net PnL, costs, and walk-forward splits."
              />
            ) : (
              <div className="space-y-4">
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[760px] border-collapse text-left text-xs">
                    <thead className="sticky top-0 border-b border-line bg-canvas text-ink-muted">
                      <tr>
                        <th scope="col" className="py-2 pr-3 font-medium">
                          Strategy
                        </th>
                        <th scope="col" className="py-2 pr-3 font-medium">
                          Status
                        </th>
                        <th scope="col" className="py-2 pr-3 font-medium">
                          Started (IST)
                        </th>
                        <th scope="col" className="py-2 pr-3 text-right font-medium">
                          Trades
                        </th>
                        <th scope="col" className="py-2 pr-3 text-right font-medium">
                          Net PnL (₹)
                        </th>
                        <th scope="col" className="py-2 pr-3 text-right font-medium">
                          Costs (₹)
                        </th>
                        <th scope="col" className="py-2 pr-3 text-right font-medium">
                          Win %
                        </th>
                        <th scope="col" className="py-2 pr-3 text-right font-medium">
                          Max DD (₹)
                        </th>
                        <th scope="col" className="py-2 font-medium">
                          WF Overfit
                        </th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-line text-ink">
                      {experiments.map((exp) => {
                        const overfit = Boolean(exp.walk_forward_json?.overfit_warning);
                        const netPnl = formatMetricSignedInr(exp.metrics_json, "net_pnl_inr");
                        const isSelected = selectionId === exp.id;
                        const dataset = datasetById.get(exp.dataset_id);
                        const expTitle = `${exp.strategy_name} v${exp.strategy_version}`;

                        return (
                          <tr
                            key={exp.id}
                            className={cn(
                              "cursor-pointer transition-colors hover:bg-hover",
                              isSelected && "bg-selected/60",
                            )}
                            onClick={() =>
                              setSelectedItem(isSelected ? null : { id: exp.id, title: expTitle })
                            }
                          >
                            <td className="py-2.5 pr-3">
                              <button
                                type="button"
                                className="text-left font-medium text-ink hover:underline"
                                aria-pressed={isSelected}
                              >
                                {exp.strategy_name}{" "}
                                <span className="font-mono text-ink-muted">
                                  v{exp.strategy_version}
                                </span>
                              </button>
                              {dataset ? (
                                <div className="text-[11px] text-ink-muted">{dataset.name}</div>
                              ) : null}
                            </td>
                            <td className="py-2.5 pr-3">
                              <Badge
                                variant={
                                  exp.status === "succeeded"
                                    ? "success"
                                    : exp.status === "failed"
                                      ? "danger"
                                      : "neutral"
                                }
                              >
                                {humanize(exp.status)}
                              </Badge>
                            </td>
                            <td className="py-2.5 pr-3 tabular-nums text-ink-2">
                              {formatIstDateTime(exp.started_at)}
                            </td>
                            <td className="py-2.5 pr-3 text-right tabular-nums text-ink-2">
                              {formatMetricNumber(exp.metrics_json, "total_trades", 0)}
                            </td>
                            <td
                              className={cn(
                                "py-2.5 pr-3 text-right tabular-nums font-medium",
                                netPnl.tone === "pos"
                                  ? "text-pos"
                                  : netPnl.tone === "neg"
                                    ? "text-neg"
                                    : "text-ink-2",
                              )}
                            >
                              {netPnl.text}
                            </td>
                            <td className="py-2.5 pr-3 text-right tabular-nums text-ink-2">
                              {formatMetricNumber(exp.metrics_json, "total_costs_inr", 2)}
                            </td>
                            <td className="py-2.5 pr-3 text-right tabular-nums text-ink-2">
                              {formatMetricNumber(exp.metrics_json, "win_rate_pct", 1)}
                            </td>
                            <td className="py-2.5 pr-3 text-right tabular-nums text-ink-2">
                              {formatMetricNumber(exp.metrics_json, "max_drawdown_inr", 2)}
                            </td>
                            <td className="py-2.5">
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

                {selectedExperiment ? (
                  <div className="space-y-3 rounded-md border border-line bg-surface/50 p-4 text-xs">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <h3 className="text-sm font-semibold text-ink">
                          {selectedExperiment.strategy_name} v{selectedExperiment.strategy_version}
                        </h3>
                        <p className="mt-0.5 text-ink-muted">
                          Commit{" "}
                          <span className="font-mono text-ink-2">
                            {selectedExperiment.git_commit_sha.slice(0, 10)}
                          </span>{" "}
                          · Started {formatIstDateTime(selectedExperiment.started_at)}
                          {selectedExperiment.completed_at
                            ? ` · Completed ${formatIstDateTime(selectedExperiment.completed_at)}`
                            : ""}
                        </p>
                      </div>
                      <Button variant="ghost" size="sm" onClick={() => setSelectedItem(null)}>
                        Clear selection
                      </Button>
                    </div>

                    {selectedExperiment.error_message ? (
                      <Callout tone="danger">{selectedExperiment.error_message}</Callout>
                    ) : null}

                    {formatPrimitiveEntries(selectedExperiment.walk_forward_json).length > 0 ? (
                      <div>
                        <p className="mb-1 font-medium text-ink">Walk-forward evidence</p>
                        <dl className="flex flex-wrap gap-x-5 gap-y-1">
                          {formatPrimitiveEntries(selectedExperiment.walk_forward_json).map(
                            (entry) => (
                              <div key={entry.key} className="flex items-baseline gap-1.5">
                                <dt className="text-ink-muted">{entry.key}:</dt>
                                <dd className="font-mono text-ink-2">{entry.value}</dd>
                              </div>
                            ),
                          )}
                        </dl>
                      </div>
                    ) : null}

                    {formatPrimitiveEntries(selectedExperiment.params_json).length > 0 ? (
                      <div>
                        <p className="mb-1 font-medium text-ink">Parameters</p>
                        <dl className="flex flex-wrap gap-x-5 gap-y-1">
                          {formatPrimitiveEntries(selectedExperiment.params_json).map((entry) => (
                            <div key={entry.key} className="flex items-baseline gap-1.5">
                              <dt className="text-ink-muted">{entry.key}:</dt>
                              <dd className="font-mono text-ink-2">{entry.value}</dd>
                            </div>
                          ))}
                        </dl>
                      </div>
                    ) : null}
                  </div>
                ) : null}
              </div>
            )}
          </Section>

          <Section
            id="strategies"
            title="Registered Strategies"
            description="Reviewed StrategyRegistry definitions available for causal intraday CE/PE buying backtests."
          >
            {strategiesQuery.isPending ? (
              <div className="space-y-2">
                <Skeleton className="h-14 w-full" />
                <Skeleton className="h-14 w-full" />
              </div>
            ) : strategiesQuery.isError ? (
              <StateMessage
                tone="error"
                title="Could not load strategies"
                description={strategiesQuery.error.message}
                action={
                  <Button size="sm" onClick={() => void strategiesQuery.refetch()}>
                    Retry
                  </Button>
                }
              />
            ) : strategies.length === 0 ? (
              <StateMessage
                tone="empty"
                title="No strategies registered"
                description="Strategies registered in the backend StrategyRegistry will appear here."
              />
            ) : (
              <div className="divide-y divide-line rounded-md border border-line bg-canvas">
                {strategies.map((strategy) => {
                  const id = `strategy:${strategy.name}`;
                  const title = `${strategy.name} v${strategy.version}`;
                  const isSelected = selectionId === id;
                  const params = formatPrimitiveEntries(strategy.default_params);

                  return (
                    <div
                      key={strategy.name}
                      className={cn(
                        "space-y-1.5 px-4 py-3 transition-colors",
                        isSelected && "bg-selected/50",
                      )}
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-2">
                          <button
                            type="button"
                            onClick={() => setSelectedItem(isSelected ? null : { id, title })}
                            aria-pressed={isSelected}
                            className="text-left text-sm font-medium text-ink hover:underline"
                          >
                            {strategy.name}
                          </button>
                          <Badge variant="neutral">v{strategy.version}</Badge>
                          {strategy.allowed_instruments.map((inst) => (
                            <Badge key={inst} variant="default">
                              {inst}
                            </Badge>
                          ))}
                        </div>
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => {
                            setStrategyName(strategy.name);
                            setSelectedItem({ id, title });
                          }}
                        >
                          Use in form
                        </Button>
                      </div>
                      <p className="text-xs text-ink-2">{strategy.description}</p>
                      {params.length > 0 ? (
                        <dl className="flex flex-wrap gap-x-4 gap-y-1 pt-0.5 text-xs">
                          {params.map((entry) => (
                            <div key={entry.key} className="flex items-baseline gap-1">
                              <dt className="text-ink-muted">{entry.key}:</dt>
                              <dd className="font-mono text-ink-2">{entry.value}</dd>
                            </div>
                          ))}
                        </dl>
                      ) : null}
                    </div>
                  );
                })}
              </div>
            )}
          </Section>

          <Section
            id="datasets"
            title="Immutable Parquet Datasets"
            description="SHA-256 verified manifests checked before every backtest execution."
          >
            {datasetsQuery.isPending ? (
              <div className="space-y-2">
                <Skeleton className="h-12 w-full" />
                <Skeleton className="h-12 w-full" />
              </div>
            ) : datasetsQuery.isError ? (
              <StateMessage
                tone="error"
                title="Could not load datasets"
                description={datasetsQuery.error.message}
                action={
                  <Button size="sm" onClick={() => void datasetsQuery.refetch()}>
                    Retry
                  </Button>
                }
              />
            ) : datasets.length === 0 ? (
              <StateMessage
                tone="empty"
                title="No immutable Parquet datasets registered yet"
                description="Register a verified Parquet dataset to enable reproducible backtests."
              />
            ) : (
              <div className="divide-y divide-line rounded-md border border-line bg-canvas">
                {datasets.map((dataset) => (
                  <div
                    key={dataset.id}
                    className="flex flex-col gap-1.5 px-4 py-3 text-xs sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div className="min-w-0 space-y-0.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-sm font-medium text-ink">{dataset.name}</span>
                        <Badge variant="neutral">{dataset.instrument}</Badge>
                        <span className="text-ink-2">
                          {dataset.granularity} · {formatNumber(dataset.row_count, 0)} bars
                        </span>
                      </div>
                      <p className="text-ink-muted">
                        Range: {formatIstDateTime(dataset.from_utc)} –{" "}
                        {formatIstDateTime(dataset.to_utc)} · Added{" "}
                        {formatIstDateTime(dataset.created_at)}
                      </p>
                      <p className="truncate font-mono text-[11px] text-ink-muted">
                        Source: {dataset.storage_uri}
                      </p>
                    </div>
                    <span className="shrink-0 font-mono text-ink-muted">
                      sha256:{dataset.manifest_sha256.slice(0, 12)}…
                    </span>
                  </div>
                ))}
              </div>
            )}
          </Section>
        </>
      )}
    </div>
  );
}
