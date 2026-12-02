# PHASE 03 — Market Intelligence

**Phase Status:** `IMPLEMENTED` (`P03-T01`–`P03-T06` implemented & verified)  
**Target Migration(s):** `0004_market_intelligence_snapshots.py`

---

## 1. Business Objective
Deliver a high-signal intraday Market Intelligence workspace for `NIFTY`, `BANKNIFTY`, and `INDIAVIX` featuring deterministic technical indicators, session VWAP, Opening Range (OR), market structure (swing highs/lows, key intraday levels), and multi-timeframe alignment—all strictly gated by data freshness.

## 2. Technical Architecture
- **Pure Quantitative Calculations (`packages/quant-core/src/quant_core/indicators/`):** All indicators (VWAP, Opening Range, EMA/SMA, ATR, RSI, swing highs/lows, PDH/PDL/PDC, multi-timeframe trend state) are pure Polars/NumPy functions with injected timestamps and zero I/O.
- **Real-Time & Snapshot Serving:** A lightweight compute service consumes normalized 1m/5m/15m candles from PostgreSQL/Redis, computes indicator snapshots, caches latest derived state in Redis, and exposes read-only `/api/v1/intelligence/*` endpoints with `X-Data-Quality`.
- **Null & Staleness Discipline:** If insufficient bars exist (e.g., 20-period EMA at bar 5) or `DataQuality != valid`, outputs return `null` / `insufficient_data`—never zero-filled.

## 3. Required Modules
- `packages/quant-core/src/quant_core/indicators/` (`vwap.py`, `opening_range.py`, `moving_averages.py`, `volatility.py`, `market_structure.py`, `mtf.py`)
- `apps/api/src/quant_api/services/market_intelligence.py`
- `apps/api/src/quant_api/routers/intelligence.py`, `schemas/intelligence.py`
- `packages/api-contracts/src/intelligence.ts`
- `apps/web/src/app/market/page.tsx`, `apps/web/src/components/market/` (NIFTY panel, BANKNIFTY panel, INDIAVIX panel, MTF matrix, structure levels)

## 4. Database Changes
- **`intraday_levels`:** `id (UUID)`, `instrument_id (UUID FK)`, `trade_date_ist (DATE NOT NULL)`, `prev_day_high/low/close (NUMERIC(18,4) NULL)`, `or_15m_high/low (NUMERIC(18,4) NULL)`, `or_30m_high/low (NUMERIC(18,4) NULL)`, `session_vwap (NUMERIC(18,4) NULL)`, `computed_at (TIMESTAMPTZ NOT NULL)`. Unique on `(instrument_id, trade_date_ist)`.
- **`indicator_snapshots`:** Optional persisted 5m/15m audit snapshots (`instrument_id`, `timeframe`, `bar_exchange_ts`, `indicators_json (JSONB)`, `data_quality`, `schema_version`).

## 5. API Contracts (`/api/v1`)
- `GET /api/v1/intelligence/overview` — Combined snapshot for `NIFTY`, `BANKNIFTY`, and `INDIAVIX` with `DataQuality`, `SessionPhase`, and `X-Data-Quality`.
- `GET /api/v1/intelligence/{instrument}` (`NIFTY` | `BANKNIFTY`) — Intraday OHLCV candles, VWAP + bands, Opening Range (15m/30m), PDH/PDL/PDC, market structure swings, and multi-timeframe alignment (`1m`, `5m`, `15m`, `1d`).
- `GET /api/v1/intelligence/vix` — `INDIAVIX` spot, intraday change, percentile regime (context-only).

## 6. Frontend Screens
- **Market Intelligence Dashboard (`/market`):**
  - Dedicated `NIFTY` and `BANKNIFTY` panels with clean numeric typography, price vs. VWAP, Opening Range breakout state, and PDH/PDL/PDC levels.
  - `INDIAVIX` volatility context strip.
  - Multi-Timeframe Alignment Matrix (`1m` / `5m` / `15m` / `1d`) clearly showing `null` / `stale` states when data is unavailable.

## 7. Background Workers
- Intraday candle-close consumer (within `workers/market-data` or dedicated `workers/intelligence`) updating `intraday_levels` and Redis indicator cache on each 1m/5m bar close.

## 8. External Integrations
- None directly (consumes Phase 2 normalized DhanHQ data only).

## 9. Security Considerations
- Authenticated RBAC required (`owner_admin`, `trader`, `viewer` read-only).
- Strict instrument allowlist rejects any symbol outside `NIFTY`, `BANKNIFTY`, `INDIAVIX` with `400 UNSUPPORTED_INSTRUMENT`.

## 10. Failure Scenarios
- **Missing volume on index spot:** Index spot (`IDX_I`) typically has no volume; VWAP must either use designated futures/reference volume or return `null` with explicit reason—never divide by zero or fabricate volume.
- **Market data gap / stale feed:** UI displays prominent stale-data banner; indicator computation flags `data_quality="stale"`.

## 11. Testing Requirements
- Pure unit + Hypothesis property tests in `packages/quant-core` for VWAP, Opening Range, ATR, RSI, swing detection, and MTF alignment (testing zero-volume, warm-up nulls, and monotonic bounds).
- API contract tests validating Zod schemas against FastAPI responses.
- Frontend Vitest tests verifying stale-data and null-value rendering.

## 12. Acceptance Criteria
- `NIFTY`, `BANKNIFTY`, and `INDIAVIX` intelligence endpoints return deterministic indicators matching reference calculations.
- Warm-up periods and missing volume return `None`/`null` (never `0`).
- `/market` dashboard renders live Phase 2 data cleanly with zero fabricated numbers.

## 13. Dependencies on Previous Phases
- Hard dependency on **Phase 2** (live/historical candles and `DataQuality`).

## 14. Estimated Complexity
- **Medium-High** (7–10 engineering days).

## 15. Explicit Exclusions
- No buy/sell trade signals, no option chain Greeks (Phase 7), no AI narrative summaries (Phase 6), no order placement.

---

## Task Backlog

| Task ID | Title | Priority | Dependencies | Acceptance Criteria | Status |
| --- | --- | --- | --- | --- | --- |
| `P03-T01` | Pure VWAP (with null-volume guard) & Opening Range (15m/30m) in `quant-core` | P0 | Phase 2 | Unit + Hypothesis tests pass; zero-volume returns `None`, never `NaN`/`0` | `IMPLEMENTED` |
| `P03-T02` | Pure core indicators (EMA, ATR, RSI) & market structure (PDH/PDL/PDC, swings) | P0 | Phase 2 | Matches deterministic reference vectors; warm-up bars return `None` | `IMPLEMENTED` |
| `P03-T03` | Multi-timeframe (`1m`/`5m`/`15m`/`1d`) alignment evaluator in `quant-core` | P0 | `P03-T01`, `P03-T02` | Deterministic structure state without lookahead bias | `IMPLEMENTED` |
| `P03-T04` | Alembic migration `0004` (`intraday_levels`, `indicator_snapshots`) & compute service | P0 | `P03-T03` | Levels compute on session open/bar close; idempotent upserts | `IMPLEMENTED` |
| `P03-T05` | Intelligence REST endpoints (`/overview`, `/{instrument}`, `/vix`) + Zod contracts | P0 | `P03-T04` | Authenticated endpoints return `X-Data-Quality` and strict Zod-verified payloads | `IMPLEMENTED` |
| `P03-T06` | Frontend NIFTY, BANKNIFTY, INDIAVIX & MTF Intelligence Dashboard (`/market`) | P1 | `P03-T05` | Clean tabular UI; handles stale/null states explicitly; tests & build pass | `IMPLEMENTED` |
