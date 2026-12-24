"use client";

import { useMemo, useState } from "react";
import type { OptionContractQuoteView } from "@quant-ai/api-contracts";
import { Badge } from "@/components/ui/badge";
import { StateMessage } from "@/components/ui/state-message";
import { cn } from "@/lib/utils";

interface StrikeRow {
  strike: string;
  strikeNum: number;
  ce?: OptionContractQuoteView;
  pe?: OptionContractQuoteView;
}

type StrikeFilter = "near_atm" | "all";

const NEAR_ATM_RADIUS = 8;

function fmtNum(val: string | null | undefined, digits = 2): string {
  if (val == null) return "—";
  const parsed = Number(val);
  if (!Number.isFinite(parsed)) return "—";
  return parsed.toFixed(digits);
}

function fmtOi(val: number | null | undefined): string {
  if (val == null) return "—";
  return val.toLocaleString("en-IN");
}

function fmtIv(val: string | null | undefined): string {
  if (val == null) return "—";
  const parsed = Number(val);
  if (!Number.isFinite(parsed)) return "—";
  return `${(parsed * 100).toFixed(1)}%`;
}

export function OptionChainTable({
  quotes,
  atmStrike,
}: {
  quotes: OptionContractQuoteView[];
  atmStrike: string | null;
}) {
  const [filter, setFilter] = useState<StrikeFilter>("near_atm");
  const [liquidOnly, setLiquidOnly] = useState(false);

  const allRows = useMemo<StrikeRow[]>(() => {
    const byStrike = new Map<string, StrikeRow>();
    for (const q of quotes) {
      const existing = byStrike.get(q.strike_price) ?? {
        strike: q.strike_price,
        strikeNum: Number(q.strike_price),
      };
      if (q.option_type === "CE") existing.ce = q;
      else existing.pe = q;
      byStrike.set(q.strike_price, existing);
    }
    return Array.from(byStrike.values()).sort((a, b) => a.strikeNum - b.strikeNum);
  }, [quotes]);

  const atmNum = atmStrike !== null ? Number(atmStrike) : null;

  const visibleRows = useMemo<StrikeRow[]>(() => {
    let list = allRows;

    if (liquidOnly) {
      list = list.filter((row) => Boolean(row.ce?.is_liquid || row.pe?.is_liquid));
    }

    if (filter === "near_atm" && atmNum !== null && list.length > NEAR_ATM_RADIUS * 2 + 1) {
      let closestIdx = 0;
      let minDiff = Infinity;
      for (let i = 0; i < list.length; i += 1) {
        const item = list[i];
        if (!item) continue;
        const diff = Math.abs(item.strikeNum - atmNum);
        if (diff < minDiff) {
          minDiff = diff;
          closestIdx = i;
        }
      }
      const start = Math.max(0, closestIdx - NEAR_ATM_RADIUS);
      const end = Math.min(list.length, closestIdx + NEAR_ATM_RADIUS + 1);
      return list.slice(start, end);
    }

    return list;
  }, [allRows, filter, liquidOnly, atmNum]);

  if (allRows.length === 0) {
    return (
      <StateMessage
        tone="empty"
        title="No option chain snapshot available"
        description="Poll DhanHQ v2 option chain during market hours to populate strikes."
      />
    );
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <div className="flex flex-wrap items-center gap-2">
          <div
            role="group"
            aria-label="Strike range filter"
            className="inline-flex rounded-md border border-line bg-surface p-0.5"
          >
            <button
              type="button"
              aria-pressed={filter === "near_atm"}
              onClick={() => setFilter("near_atm")}
              className={cn(
                "rounded px-2.5 py-1 text-xs font-medium transition-colors",
                filter === "near_atm"
                  ? "bg-accent text-accent-contrast"
                  : "text-ink-2 hover:bg-hover hover:text-ink",
              )}
            >
              Near ATM (±{NEAR_ATM_RADIUS})
            </button>
            <button
              type="button"
              aria-pressed={filter === "all"}
              onClick={() => setFilter("all")}
              className={cn(
                "rounded px-2.5 py-1 text-xs font-medium transition-colors",
                filter === "all"
                  ? "bg-accent text-accent-contrast"
                  : "text-ink-2 hover:bg-hover hover:text-ink",
              )}
            >
              All strikes ({allRows.length})
            </button>
          </div>

          <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-md border border-line px-2.5 py-1 text-ink-2 hover:bg-hover">
            <input
              type="checkbox"
              checked={liquidOnly}
              onChange={(e) => setLiquidOnly(e.target.checked)}
              className="h-3.5 w-3.5 accent-accent"
            />
            <span>Liquid only</span>
          </label>
        </div>

        <span className="tabular-nums text-ink-muted">
          Showing {visibleRows.length} of {allRows.length} strikes
        </span>
      </div>

      {visibleRows.length === 0 ? (
        <StateMessage
          tone="empty"
          title="No strikes match the current filter"
          description="Clear the liquid-only filter or switch to all strikes."
        />
      ) : (
        <div className="max-h-[65vh] overflow-auto rounded-md border border-line">
          <table className="w-full min-w-[820px] border-collapse text-right text-xs tabular-nums">
            <thead className="sticky top-0 z-20 bg-surface text-ink-muted">
              <tr className="border-b border-line">
                <th
                  scope="colgroup"
                  colSpan={6}
                  className="py-1.5 pr-3 text-center text-[11px] font-semibold text-ink-2"
                >
                  CALLS (CE)
                </th>
                <th
                  scope="col"
                  className="sticky left-0 right-0 z-30 border-x border-line bg-surface px-3 py-1.5 text-center text-[11px] font-semibold text-ink"
                >
                  STRIKE
                </th>
                <th
                  scope="colgroup"
                  colSpan={6}
                  className="py-1.5 pl-3 text-center text-[11px] font-semibold text-ink-2"
                >
                  PUTS (PE)
                </th>
              </tr>
              <tr className="border-b border-line-strong text-[11px] font-medium">
                <th scope="col" className="py-1.5 pl-2 pr-2 font-medium">
                  Liq
                </th>
                <th scope="col" className="py-1.5 pr-2 font-medium">
                  OI
                </th>
                <th scope="col" className="py-1.5 pr-2 font-medium">
                  IV
                </th>
                <th scope="col" className="py-1.5 pr-2 font-medium">
                  Delta
                </th>
                <th scope="col" className="py-1.5 pr-2 font-medium">
                  Sprd%
                </th>
                <th scope="col" className="py-1.5 pr-3 font-medium text-ink">
                  LTP
                </th>
                <th
                  scope="col"
                  className="sticky left-0 right-0 z-30 border-x border-line bg-surface px-3 py-1.5 text-center font-medium text-ink"
                >
                  Strike
                </th>
                <th scope="col" className="py-1.5 pl-3 font-medium text-ink">
                  LTP
                </th>
                <th scope="col" className="py-1.5 pl-2 font-medium">
                  Sprd%
                </th>
                <th scope="col" className="py-1.5 pl-2 font-medium">
                  Delta
                </th>
                <th scope="col" className="py-1.5 pl-2 font-medium">
                  IV
                </th>
                <th scope="col" className="py-1.5 pl-2 font-medium">
                  OI
                </th>
                <th scope="col" className="py-1.5 pl-2 pr-2 font-medium">
                  Liq
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line text-ink-2">
              {visibleRows.map((row) => {
                const isAtm = atmNum !== null && row.strikeNum === atmNum;
                return (
                  <tr
                    key={row.strike}
                    className={cn(
                      "transition-colors",
                      isAtm ? "bg-accent/10" : "hover:bg-hover/60",
                    )}
                  >
                    <td className="py-1.5 pl-2 pr-2">
                      {row.ce ? (
                        <Badge variant={row.ce.is_liquid ? "success" : "neutral"}>
                          {row.ce.is_liquid ? "OK" : "Thin"}
                        </Badge>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td className="py-1.5 pr-2">{fmtOi(row.ce?.oi)}</td>
                    <td className="py-1.5 pr-2">{fmtIv(row.ce?.iv)}</td>
                    <td className="py-1.5 pr-2">{fmtNum(row.ce?.delta, 2)}</td>
                    <td className="py-1.5 pr-2">{fmtNum(row.ce?.spread_pct, 2)}</td>
                    <td className="py-1.5 pr-3 font-semibold text-pos">
                      {fmtNum(row.ce?.ltp, 2)}
                    </td>
                    <th
                      scope="row"
                      className={cn(
                        "sticky left-0 right-0 z-10 whitespace-nowrap border-x border-line px-3 py-1.5 text-center font-semibold text-ink",
                        isAtm ? "bg-selected" : "bg-surface",
                      )}
                    >
                      <span>{row.strikeNum.toFixed(0)}</span>
                      {isAtm ? (
                        <Badge variant="default" className="ml-1.5 px-1 py-0 text-[10px]">
                          ATM
                        </Badge>
                      ) : null}
                    </th>
                    <td className="py-1.5 pl-3 font-semibold text-neg">
                      {fmtNum(row.pe?.ltp, 2)}
                    </td>
                    <td className="py-1.5 pl-2">{fmtNum(row.pe?.spread_pct, 2)}</td>
                    <td className="py-1.5 pl-2">{fmtNum(row.pe?.delta, 2)}</td>
                    <td className="py-1.5 pl-2">{fmtIv(row.pe?.iv)}</td>
                    <td className="py-1.5 pl-2">{fmtOi(row.pe?.oi)}</td>
                    <td className="py-1.5 pl-2 pr-2">
                      {row.pe ? (
                        <Badge variant={row.pe.is_liquid ? "success" : "neutral"}>
                          {row.pe.is_liquid ? "OK" : "Thin"}
                        </Badge>
                      ) : (
                        "—"
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
