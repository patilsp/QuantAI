# PHASE 07 — Options Intelligence

**Phase Status:** `NOT IMPLEMENTED`  
**Target Migration(s):** `0008_options_intelligence.py`  
**Verified External Reference:** DhanHQ API v2 Option Chain API (`dhanhq.co`) — 1 req / 3 sec per underlying/expiry combo.

---

## 1. Business Objective
Deliver institutional-grade, deterministic intraday options intelligence for `NIFTY` and `BANKNIFTY` (`CE`/`PE` buying only), combining DhanHQ v2 option chain snapshots with independent Black-Scholes Greeks and IV cross-validation, Open Interest analysis, bid-ask spread liquidity screening, contract selection ranking, and expiry-day handling.

## 2. Technical Architecture
- **Option Chain Ingestion (`packages/broker-dhan/option_chain.py` + `workers/market-data`):** Polls DhanHQ v2 expiry list and option chain endpoints strictly respecting the **1 req / 3 sec** rate limit per `(underlying, expiry)`, archives raw JSON verbatim to Parquet, and writes normalized snapshots to PostgreSQL + Redis.
- **Pure Quantitative Options Engine (`packages/quant-core/src/quant_core/options/`):**
  - Independent NumPy/SciPy Black-Scholes implied volatility solver & Greeks (`delta`, `gamma`, `theta`, `vega`) to cross-check broker-supplied values and flag discrepancies.
  - OI & OI-change aggregation (PCR, Call/Put OI walls, Max Pain, ATM straddle price & implied move).
  - Deterministic liquidity & spread filter (`bid_ask_spread_pct`, volume/OI minimums) and intraday **options-buying (`CE`/`PE`) contract selector** (ATM / near-ITM / near-OTM delta bands).
  - Expiry-day (`0DTE`) gamma/theta risk flags and NSE square-off cutoff awareness (`15:15 IST`).

## 3. Required Modules
- `packages/broker-dhan/src/broker_dhan/option_chain.py`
- `packages/quant-core/src/quant_core/options/` (`black_scholes.py`, `oi_analytics.py`, `liquidity.py`, `contract_selector.py`, `expiry.py`)
- `apps/api/src/quant_api/routers/options.py`, `schemas/options.py`
- `packages/api-contracts/src/options.ts`
- `apps/web/src/app/analytics/page.tsx`, `apps/web/src/components/options/`

## 4. Database Changes
- **`option_chain_snapshots`:** `id (BIGINT IDENTITY)`, `underlying (VARCHAR(16) CHECK IN ('NIFTY','BANKNIFTY'))`, `expiry_date (DATE NOT NULL)`, `spot_price (NUMERIC(18,4) NULL)`, `snapshot_exchange_ts (TIMESTAMPTZ NOT NULL)`, `received_ts (TIMESTAMPTZ NOT NULL)`, `atm_strike (NUMERIC(18,4) NULL)`, `atm_straddle_price (NUMERIC(18,4) NULL)`, `pcr_oi (NUMERIC(10,4) NULL)`, `pcr_volume (NUMERIC(10,4) NULL)`, `max_pain_strike (NUMERIC(18,4) NULL)`, `data_quality (VARCHAR(16))`, `source (VARCHAR(32))`, `schema_version (INTEGER > 0)`.
- **`option_contract_quotes`:** `snapshot_id (BIGINT FK option_chain_snapshots.id)`, `instrument_id (UUID FK instrument_master.id)`, `strike_price (NUMERIC(18,4) NOT NULL)`, `option_type (VARCHAR(4) CHECK IN ('CE','PE'))`, `ltp/bid/ask (NUMERIC(18,4) NULL)`, `spread_pct (NUMERIC(10,4) NULL)`, `volume (BIGINT NULL)`, `oi (BIGINT NULL)`, `oi_change (BIGINT NULL)`, `iv (NUMERIC(9,6) NULL)`, `delta/gamma/theta/vega (NUMERIC(9,6) NULL)`, `is_liquid (BOOLEAN NOT NULL DEFAULT false)`.

## 5. API Contracts (`/api/v1`)
- `GET /api/v1/options/{underlying}/expiries` — Active upcoming expiry dates for `NIFTY` or `BANKNIFTY`.
- `GET /api/v1/options/{underlying}/chain?expiry=YYYY-MM-DD` — Full option chain matrix with Greeks, IV, OI, spread %, liquidity flags, PCR, Max Pain, and `X-Data-Quality`.
- `GET /api/v1/options/{underlying}/candidates?option_type=CE|PE&expiry=YYYY-MM-DD` — Deterministic intraday **buying** contract candidates filtered by delta band, liquidity, and spread cap.

## 6. Frontend Screens
- **Options Intelligence Workspace (`/analytics`):**
  - `NIFTY` / `BANKNIFTY` selector + expiry switcher (with prominent `0DTE Expiry Day` badge).
  - Interactive Option Chain table (CE left, Strike center, PE right) with OI bars, IV, Greeks, bid-ask spread %, and liquidity indicators.
  - Summary cards: ATM Straddle, Implied Move, PCR (OI & Volume), Call/Put OI Walls, Max Pain, and Buy-Side Contract Candidates.

## 7. Background Workers
- Option chain poller inside `workers/market-data` scheduling `NIFTY` and `BANKNIFTY` near-expiry refreshes within DhanHQ's 1 req / 3 sec limit during market hours (`09:15–15:30 IST`), writing raw Parquet + Postgres snapshots.

## 8. External Integrations (Verified Against Official DhanHQ API v2 Docs)
- DhanHQ Option Chain endpoints (`POST /v2/optionchain/expirylist`, `POST /v2/optionchain`) — rate limit **1 req / 3 sec** per underlying/expiry combo.
- **Verification Note:** Broker-supplied Greeks/IV are cross-checked against `quant-core` Black-Scholes calculations; missing bid/ask/OI values remain `NULL` (never `0`).

## 9. Security Considerations
- Authenticated RBAC (`owner_admin`, `trader`, `viewer` read-only).
- Strict validation rejects `SELL` / writing queries or unsupported underlyings (`UNSUPPORTED_INSTRUMENT`).

## 10. Failure Scenarios
- **Illiquid / wide-spread strike (`bid` or `ask` is `NULL` or `0`):** `spread_pct` is `NULL`, `is_liquid=false`, excluded from buy candidates.
- **0DTE near close (`T → 0`):** Black-Scholes IV solver guards against division by zero and returns `None` cleanly when time-to-expiry is below floor.
- **Option chain rate-limit (`RL001`):** Poller backs off cleanly and marks `DataQuality=delayed` / `stale`.

## 11. Testing Requirements
- Pure `quant-core` unit + Hypothesis property tests for Black-Scholes pricing, put-call parity bounds, IV inversion stability, Greek signs (CE delta ∈ [0,1], PE delta ∈ [-1,0]), PCR, Max Pain, and null preservation.
- Fixture tests against recorded DhanHQ option chain JSON responses.
- Contract & frontend rendering tests.

## 12. Acceptance Criteria
- Near-expiry `NIFTY` and `BANKNIFTY` option chains ingest cleanly within DhanHQ rate limits and archive raw snapshots to Parquet.
- Independent Greeks/IV calculations pass all mathematical invariant tests and preserve `None` for missing/degenerate quotes.
- Buy-side contract selector filters out illiquid or wide-spread contracts deterministically.

## 13. Dependencies on Previous Phases
- Hard dependency on **Phase 2** (DhanHQ adapter & instrument master) and **Phase 3** (spot/VIX context).

## 14. Estimated Complexity
- **High** (10–14 engineering days).

## 15. Explicit Exclusions
- No option selling/writing strategies, multi-leg credit spreads, or live order staging.
- No fabricated historical option chain data.

---

## Task Backlog

| Task ID | Title | Priority | Dependencies | Acceptance Criteria | Status |
| --- | --- | --- | --- | --- | --- |
| `P07-T01` | Pure Black-Scholes IV solver & Greeks in `quant-core` (NumPy/SciPy) | P0 | Phase 2 | Hypothesis tests verify put-call parity, Greek bounds, and `T→0` null safety | `NOT IMPLEMENTED` |
| `P07-T02` | Pure OI analytics (PCR, OI walls, Max Pain, ATM straddle), spread & buy-contract selector | P0 | `P07-T01` | Missing bid/ask/OI stay `None`; illiquid strikes excluded deterministically | `NOT IMPLEMENTED` |
| `P07-T03` | Alembic migration `0008` (`option_chain_snapshots`, `option_contract_quotes`) | P0 | Phase 2 | Upgrade/downgrade passes; `NUMERIC(18,4)` prices and `NUMERIC(9,6)` Greeks enforced | `NOT IMPLEMENTED` |
| `P07-T04` | DhanHQ v2 Option Chain client & rate-limited poller (1 req / 3 sec) + Parquet raw archive | P0 | `P07-T03` | Respects 1 req / 3 sec cap; handles `RL001`; archives raw JSON verbatim | `NOT IMPLEMENTED` |
| `P07-T05` | Options Intelligence REST APIs (`/expiries`, `/chain`, `/candidates`) + Zod contracts | P0 | `P07-T02`, `P07-T04` | Authenticated endpoints return `X-Data-Quality` and strict `CE`/`PE` schemas | `NOT IMPLEMENTED` |
| `P07-T06` | Frontend Options Chain, OI/IV Analytics & Contract Selector UI (`/analytics`) | P1 | `P07-T05` | Clean chain matrix, 0DTE badge, null-safe rendering, Vitest + build pass | `NOT IMPLEMENTED` |
