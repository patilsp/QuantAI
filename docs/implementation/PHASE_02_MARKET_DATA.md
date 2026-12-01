# PHASE 02 — Market Data Infrastructure

**Phase Status:** `IMPLEMENTED` (`P02-T01`–`P02-T08` implemented & verified with fixture/unit/API tests; live DhanHQ WebSocket/REST smoke test awaits owner's 24h DhanHQ token)  
**Target Migration(s):** `0003_instrument_master_candles_and_feed_health.py`  
**Verified External Reference:** DhanHQ API v2 official documentation (`dhanhq.co`) — verified 2026-12-01.

---

## 1. Business Objective
Build a resilient, read-only DhanHQ API v2 market data pipeline for `NIFTY`, `BANKNIFTY`, and `INDIAVIX` (plus near-expiry option contracts), preserving immutable raw payloads in Parquet, maintaining a versioned instrument master, and surfacing real-time data quality and feed health so stale data never corrupts downstream analytics.

## 2. Technical Architecture
- **Strict Broker Isolation (Proposed ADR-022):** All DhanHQ HTTP/WebSocket code lives in `packages/broker-dhan/` (never inside pure `packages/quant-core/`). Order-placement endpoints are **permanently absent**.
- **Dedicated Worker Process (`workers/market-data`):** Runs independently of `apps/api` so live WebSocket ticks survive API restarts (ADR-001).
- **Raw-First Persistence (ADR-011):** Every binary WebSocket packet and REST JSON response is appended verbatim to partitioned Parquet files (`data/raw/dhanhq/date=YYYY-MM-DD/`) with `received_ts` (UTC), `source="dhanhq_v2"`, and `schema_version` before normalization.
- **Hot State & Candles:** Latest normalized quotes, `FeedStatus`, and `DataQuality` publish to Redis 7 (`mkt:quote:{security_id}`, `mkt:feed:status`); 1m/5m/daily normalized candles persist in PostgreSQL 16 (`market_candles`) with separate `exchange_ts` and `received_ts` columns.

## 3. Required Modules
- `packages/broker-dhan/` (`auth.py`, `client.py`, `instrument_master.py`, `websocket_feed.py`, `historical.py`, `rate_limiter.py`)
- `workers/market-data/` (`main.py`, `raw_writer.py`, `normalizer.py`, `quality_monitor.py`)
- `apps/api/src/quant_api/routers/market_data.py`, `schemas/market_data.py`
- `packages/quant-core/src/quant_core/data_quality.py` (pure freshness/clock-skew evaluator)
- `packages/api-contracts/src/market_data.ts`
- `apps/web/src/app/system/feed/page.tsx`

## 4. Database Changes
- **`instrument_master`:** `id (UUID)`, `exchange (VARCHAR(16))`, `segment (VARCHAR(16))`, `security_id (VARCHAR(32))`, `underlying (VARCHAR(16) CHECK IN ('NIFTY','BANKNIFTY','INDIAVIX'))`, `instrument_type (VARCHAR(16))`, `trading_symbol (VARCHAR(64))`, `expiry_date (DATE NULL)`, `strike_price (NUMERIC(18,4) NULL)`, `option_type (VARCHAR(4) NULL CHECK IN ('CE','PE'))`, `lot_size (INTEGER NULL)`, `tick_size (NUMERIC(10,4) NULL)`, `valid_from (DATE NOT NULL)`, `valid_to (DATE NULL)`, `source (VARCHAR(32))`, `schema_version (INTEGER > 0)`. Unique on `(exchange, segment, security_id, valid_from)`.
- **`market_candles`:** `id (BIGINT IDENTITY)`, `instrument_id (UUID FK instrument_master.id)`, `timeframe (VARCHAR(8) CHECK IN ('1m','5m','15m','1d'))`, `open/high/low/close (NUMERIC(18,4) NOT NULL)`, `volume (BIGINT NULL)`, `open_interest (BIGINT NULL)`, `candle_exchange_ts (TIMESTAMPTZ NOT NULL)`, `received_ts (TIMESTAMPTZ NOT NULL)`, `source (VARCHAR(32))`, `schema_version (INTEGER > 0)`. Unique on `(instrument_id, timeframe, candle_exchange_ts)`.
- **`feed_health_events`:** `id (BIGINT IDENTITY)`, `feed_status (VARCHAR(24))`, `data_quality (VARCHAR(24))`, `clock_skew_ms (INTEGER NULL)`, `reconnect_count (INTEGER DEFAULT 0)`, `details_json (JSONB)`, `occurred_at (TIMESTAMPTZ)`.

## 5. API Contracts (`/api/v1`)
- `GET /api/v1/market/feed/status` — Current `FeedStatus`, `DataQuality`, last tick UTC/IST, token expiry countdown, and reconnect count.
- `GET /api/v1/market/instruments` — Cursor-paginated active `NIFTY`/`BANKNIFTY`/`INDIAVIX` instruments from versioned master.
- `GET /api/v1/market/candles` — Query normalized candles by `instrument_id`, `timeframe`, `from_utc`, `to_utc`; includes `X-Data-Quality` header.
- `POST /api/v1/admin/dhan/token` (`owner_admin` only) — Store encrypted DhanHQ access token in `user_credentials_vault` (never echoed back).

## 6. Frontend Screens
- **Feed Health & Data Quality Panel (`/system/feed`):** Live `FeedStatus`, `DataQuality` badge, token 24-hour expiry countdown, WebSocket heartbeat latency, and instrument master sync status.
- **Top Bar Status Indicator:** Real-time `DataQuality` (`valid | delayed | stale | unknown`) replacing the Phase 0 placeholder badge.

## 7. Background Workers
- `workers/market-data`:
  1. Daily pre-market (`08:30 IST`) instrument master sync filtered to `NIFTY`, `BANKNIFTY`, and `INDIAVIX`.
  2. Live DhanHQ v2 binary WebSocket subscriber with exponential reconnect backoff and heartbeat watchdog.
  3. Periodic historical candle backfill/reconciliation worker respecting DhanHQ rate limits.
  4. Async Parquet raw-event flusher (partitioned by UTC date + instrument).

## 8. External Integrations (Verified Against Official DhanHQ API v2 Docs)
- **Authentication:** 24-hour Access Token passed via `access-token` and `client-id` headers; manual generation via `web.dhan.co` or programmatic daily generation via API Key/Secret (`auth.dhan.co`).
- **Instrument Master:** Official CSV (`https://images.dhan.co/api-data/api-scrip-master-detailed.csv`) and `GET /v2/instrument/{exchangeSegment}` (`IDX_I`, `NSE_FNO`).
- **WebSocket Market Feed:** `wss://api-feed.dhan.co?version=2&token=<TOKEN>&clientId=<ID>&authType=2` — max 5 connections, 5,000 instruments/connection, JSON subscription frames capped at 100 instruments/message, binary tick packets.
- **Market Quote REST:** `POST /v2/marketfeed/ltp`, `/ohlc`, `/quote` — max 1,000 instruments/request, **1 req/sec** rate limit.
- **Historical Data REST:** `POST /v2/charts/historical` (daily, optional `oi`), `POST /v2/charts/intraday` (minute intervals) — **5 req/sec** (100,000/day) rate limit.
- **Unverified Entitlements (Must Check on Live Account Before Production):** Exact intraday lookback window for expired option contracts and live packet latency from chosen India VPS.

## 9. Security Considerations
- DhanHQ tokens encrypted at rest in `user_credentials_vault`; never logged, never exposed in `/api/v1/system/info`, never passed to LLMs.
- WebSocket URL containing `token=` must be redacted in all logs and exception tracebacks.
- Governance test extended to assert zero order-placement methods exist in `packages/broker-dhan/`.

## 10. Failure Scenarios
- **24-hour token expires mid-day:** Worker detects HTTP `401`/WS close, transitions `FeedStatus=disconnected`, `DataQuality=stale`, and emits critical health event.
- **DhanHQ `RATE_LIMIT_ERROR` (`RL001`):** Token-bucket rate limiter pauses and applies jittered exponential backoff; never tight-loops.
- **Clock skew > threshold or dropped packets:** `DataQuality` transitions to `delayed`/`stale`; missing volume/OI remains `NULL` (never `0`).

## 11. Testing Requirements
- Recorded binary WebSocket packet fixtures testing parser exactness and null preservation.
- Mocked DhanHQ REST tests covering `RL001` rate-limit backoff, token expiry, and malformed payload rejection.
- Parquet round-trip tests verifying raw immutability and UTC timestamp preservation.
- Governance AST test verifying `packages/broker-dhan/` has zero order-placement paths (`/orders`, `place_order`, `SELL`).

## 12. Acceptance Criteria
- Instrument master syncs and versions `NIFTY`, `BANKNIFTY`, and `INDIAVIX` cleanly without symbol-string parsing hacks.
- WebSocket worker streams live ticks, writes immutable raw Parquet files, and updates Redis + Postgres candles with separate `exchange_ts` and `received_ts`.
- Feed disconnect marks `DataQuality=stale` within freshness threshold and surfaces in API `X-Data-Quality` header and UI.

## 13. Dependencies on Previous Phases
- Requires **Phase 1** (encrypted credential vault, RBAC, audit events) and owner approval of **ADR-022**.

## 14. Estimated Complexity
- **High** (10–14 engineering days).

## 15. Explicit Exclusions
- No DhanHQ order placement, order modification, or portfolio execution APIs.
- No technical indicators, dashboards, or option chain Greeks yet (Phases 3 & 7).

---

## Task Backlog

| Task ID | Title | Priority | Dependencies | Acceptance Criteria | Status |
| --- | --- | --- | --- | --- | --- |
| `P02-T01` | Create `packages/broker-dhan/` read-only package & negative-capability AST guard | P0 | Phase 1, ADR-022 | Package exists outside `quant-core`; governance test fails if any order method is added | `IMPLEMENTED` |
| `P02-T02` | Alembic migration `0003` (`instrument_master`, `market_candles`, `feed_health_events`) | P0 | Phase 1 | Upgrade/downgrade passes on Postgres 16; `NUMERIC` prices and `TIMESTAMPTZ` enforced | `IMPLEMENTED` |
| `P02-T03` | DhanHQ token vault integration & 24-hour expiry monitor | P0 | `P02-T01`, `P02-T02` | Encrypted token load, redacted logging, and expiry status endpoint verified | `IMPLEMENTED` |
| `P02-T04` | Versioned Instrument Master sync (`IDX_I` & `NSE_FNO` filtered to NIFTY/BANKNIFTY/INDIAVIX) | P0 | `P02-T02`, `P02-T03` | Idempotent daily sync keyed by `(exchange, segment, security_id, valid_from)` | `IMPLEMENTED` |
| `P02-T05` | DhanHQ v2 binary WebSocket client with 100-instrument frame batching & reconnect | P0 | `P02-T04` | Parses binary packets against fixtures; reconnects with backoff; redacts token in logs | `IMPLEMENTED` |
| `P02-T06` | Immutable raw Parquet persistence writer & normalized candle aggregator | P0 | `P02-T05` | Raw payloads archived verbatim before normalization; missing values stay `None`/`NULL` | `IMPLEMENTED` |
| `P02-T07` | Historical REST backfill client (`/v2/charts/historical` & `/intraday`) with rate limiter | P1 | `P02-T04`, `P02-T06` | Respects 5 req/sec cap; handles `RL001` backoff; idempotent candle upsert | `IMPLEMENTED` |
| `P02-T08` | Pure `DataQuality` evaluator, feed health APIs (`X-Data-Quality`) & UI Feed Health panel | P1 | `P02-T06` | Stale/delayed detection verified via clock-injected tests; UI displays live feed state | `IMPLEMENTED` |
