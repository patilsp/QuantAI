import type { InstrumentIntelligenceResponse } from "@quant-ai/api-contracts";
import { formatNumber, toNumber } from "@/lib/utils";

interface LevelMarker {
  label: string;
  price: number;
  tone: "ink" | "accent" | "muted";
}

/**
 * Compact horizontal price-position bar for verified intraday levels
 * (PDL, OR 15m Low/High, VWAP, PDH, and Spot). Never fabricates missing levels.
 */
export function IntradayRangeBar({ data }: { data: InstrumentIntelligenceResponse }) {
  const spot = toNumber(data.spot_close);
  if (spot === null) return null;

  const markers: LevelMarker[] = [];
  const pdl = toNumber(data.prev_day_low);
  const pdh = toNumber(data.prev_day_high);
  const orLow = toNumber(data.or_15m_low);
  const orHigh = toNumber(data.or_15m_high);
  const vwap = toNumber(data.session_vwap);

  if (pdl !== null) markers.push({ label: "PDL", price: pdl, tone: "muted" });
  if (orLow !== null) markers.push({ label: "OR-L", price: orLow, tone: "muted" });
  if (vwap !== null) markers.push({ label: "VWAP", price: vwap, tone: "accent" });
  if (orHigh !== null) markers.push({ label: "OR-H", price: orHigh, tone: "muted" });
  if (pdh !== null) markers.push({ label: "PDH", price: pdh, tone: "muted" });

  if (markers.length < 2) return null;

  const allValues = [spot, ...markers.map((m) => m.price)];
  const minVal = Math.min(...allValues);
  const maxVal = Math.max(...allValues);
  const span = maxVal - minVal;
  if (span <= 0) return null;

  const pct = (val: number) => Math.max(0, Math.min(100, ((val - minVal) / span) * 100));

  return (
    <div className="space-y-2 rounded-md border border-line bg-surface/40 px-4 py-3">
      <div className="flex items-center justify-between text-xs text-ink-2">
        <span className="font-medium text-ink">Intraday level map</span>
        <span className="tabular-nums text-ink-muted">
          Range {formatNumber(minVal)} – {formatNumber(maxVal)}
        </span>
      </div>

      <div className="relative h-6">
        <div className="absolute inset-x-0 top-1/2 h-1 -translate-y-1/2 rounded bg-line-strong" />

        {orLow !== null && orHigh !== null ? (
          <div
            aria-label={`Opening range 15m: ${formatNumber(orLow)} to ${formatNumber(orHigh)}`}
            className="absolute top-1/2 h-2 -translate-y-1/2 rounded bg-accent/25"
            style={{
              left: `${pct(Math.min(orLow, orHigh))}%`,
              width: `${Math.max(1, Math.abs(pct(orHigh) - pct(orLow)))}%`,
            }}
          />
        ) : null}

        {markers.map((m) => (
          <div
            key={m.label}
            title={`${m.label}: ${formatNumber(m.price)}`}
            className="absolute top-1/2 h-3 w-0.5 -translate-x-1/2 -translate-y-1/2 bg-ink-muted"
            style={{ left: `${pct(m.price)}%` }}
          />
        ))}

        <div
          title={`Spot: ${formatNumber(spot)}`}
          className="absolute top-1/2 h-3.5 w-3.5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-canvas bg-accent"
          style={{ left: `${pct(spot)}%` }}
        />
      </div>

      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] text-ink-2 tabular-nums">
        <span className="font-medium text-ink">Spot {formatNumber(spot)}</span>
        {markers.map((m) => (
          <span key={m.label} className={m.tone === "accent" ? "text-accent-text" : "text-ink-muted"}>
            {m.label} {formatNumber(m.price)}
          </span>
        ))}
      </div>
    </div>
  );
}
