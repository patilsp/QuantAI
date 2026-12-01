# Market Intelligence — Quant AI

## 1. Status

- **Implemented (Phase 0):**
  - Canonical instrument allowlist (`NIFTY`, `BANKNIFTY`, `INDIAVIX`) in `packages/quant-core/src/quant_core/instruments.py`.
  - Injectable UTC/IST market session clock (`pre_open`, `open`, `closing`, `closed`) in `packages/quant-core/src/quant_core/clock.py`.
  - Dashboard navigation shell (`apps/web/src/app/market/page.tsx`) clearly indicating Phase 2 status with zero fabricated quotes.
- **Planned (Phase 2 & Phase 4):** Live DhanHQ v2 ingestion, Redis latest-state cache, immutable Parquet tick archival, and intraday options analytics.

## 2. Planned Capabilities

### Index & Volatility Context (Phase 2)
- Real-time and intraday candle tracking for `NIFTY 50`, `NIFTY BANK`, and `INDIA VIX`.
- Explicit `DataQuality` (`valid | delayed | stale | unknown | invalid`) and `FeedStatus` headers (`X-Data-Quality`) on every market response.
- Separate storage of `exchange_ts` and `received_ts` to detect feed lag and clock skew.

### Options Analytics (Phase 4)
- Near-expiry `NIFTY` and `BANKNIFTY` `CE`/`PE` option chain analytics using NumPy, Polars, and SciPy.
- Deterministic computation of implied volatility, Black-Scholes Greeks, OI/volume changes, put-call ratio (PCR), bid-ask spread liquidity checks, and ATM straddle pricing.
- Missing OI, IV, or bid/ask quotes strictly preserved as `NULL`/`None` (never `0`).
