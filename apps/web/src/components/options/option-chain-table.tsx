"use client";

import type { OptionContractQuoteView } from "@quant-ai/api-contracts";
import { Badge } from "@/components/ui/badge";

interface StrikeRow {
  strike: string;
  ce?: OptionContractQuoteView;
  pe?: OptionContractQuoteView;
}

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

export function OptionChainTable({
  quotes,
  atmStrike,
}: {
  quotes: OptionContractQuoteView[];
  atmStrike: string | null;
}) {
  const byStrike = new Map<string, StrikeRow>();
  for (const q of quotes) {
    const existing = byStrike.get(q.strike_price) ?? { strike: q.strike_price };
    if (q.option_type === "CE") existing.ce = q;
    else existing.pe = q;
    byStrike.set(q.strike_price, existing);
  }
  const rows = Array.from(byStrike.values()).sort(
    (a, b) => Number(a.strike) - Number(b.strike),
  );

  if (rows.length === 0) {
    return (
      <p className="text-sm text-slate-400">
        No option chain snapshot available yet. Poll DhanHQ v2 option chain during market hours.
      </p>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-right text-xs">
        <thead className="border-b border-slate-800 text-slate-400">
          <tr>
            <th className="py-2 pr-2">CE Liq</th>
            <th className="py-2 pr-2">CE OI</th>
            <th className="py-2 pr-2">CE IV</th>
            <th className="py-2 pr-2">CE Delta</th>
            <th className="py-2 pr-2">CE Sprd%</th>
            <th className="py-2 pr-3">CE LTP</th>
            <th className="bg-slate-900/90 px-3 py-2 text-center text-slate-200">Strike</th>
            <th className="py-2 pl-3">PE LTP</th>
            <th className="py-2 pl-2">PE Sprd%</th>
            <th className="py-2 pl-2">PE Delta</th>
            <th className="py-2 pl-2">PE IV</th>
            <th className="py-2 pl-2">PE OI</th>
            <th className="py-2 pl-2">PE Liq</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-800/60 font-mono text-slate-300">
          {rows.map((row) => {
            const isAtm = atmStrike !== null && Number(row.strike) === Number(atmStrike);
            return (
              <tr
                key={row.strike}
                className={isAtm ? "bg-sky-500/10" : "hover:bg-slate-900/40"}
              >
                <td className="py-2 pr-2">
                  {row.ce ? (
                    <Badge variant={row.ce.is_liquid ? "success" : "neutral"}>
                      {row.ce.is_liquid ? "OK" : "Thin"}
                    </Badge>
                  ) : (
                    "—"
                  )}
                </td>
                <td className="py-2 pr-2">{fmtOi(row.ce?.oi)}</td>
                <td className="py-2 pr-2">
                  {row.ce?.iv ? `${(Number(row.ce.iv) * 100).toFixed(1)}%` : "—"}
                </td>
                <td className="py-2 pr-2">{fmtNum(row.ce?.delta, 2)}</td>
                <td className="py-2 pr-2">{fmtNum(row.ce?.spread_pct, 2)}</td>
                <td className="py-2 pr-3 font-semibold text-emerald-300">
                  {fmtNum(row.ce?.ltp, 2)}
                </td>
                <td className="bg-slate-900/80 px-3 py-2 text-center font-semibold text-slate-100">
                  {Number(row.strike).toFixed(0)}
                  {isAtm && (
                    <span className="ml-1.5 rounded bg-sky-500/20 px-1 py-0.5 text-[10px] text-sky-300">
                      ATM
                    </span>
                  )}
                </td>
                <td className="py-2 pl-3 font-semibold text-rose-300">
                  {fmtNum(row.pe?.ltp, 2)}
                </td>
                <td className="py-2 pl-2">{fmtNum(row.pe?.spread_pct, 2)}</td>
                <td className="py-2 pl-2">{fmtNum(row.pe?.delta, 2)}</td>
                <td className="py-2 pl-2">
                  {row.pe?.iv ? `${(Number(row.pe.iv) * 100).toFixed(1)}%` : "—"}
                </td>
                <td className="py-2 pl-2">{fmtOi(row.pe?.oi)}</td>
                <td className="py-2 pl-2">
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
  );
}
