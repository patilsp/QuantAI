# Database Design — Quant AI

## 1. Storage Architecture

| Store | Engine | Role | Status |
| --- | --- | --- | --- |
| Primary Relational Store | PostgreSQL 16 | Users, sessions, metadata, audit events, candles, news, alerts, journal | **Implemented (Starter schema + Alembic `0001`)** |
| Low-Latency Cache / State | Redis 7 | Latest market state, health checks, pub/sub, alert cooldowns | **Implemented (Async client + readiness check)** |
| Historical / Raw Archival | Apache Parquet (local / S3-compatible) | Immutable raw ticks, option chain snapshots, research datasets | **Planned (Phase 2 / Phase 6)** |

## 2. Schema & Migration Conventions

- **ORM & Migrations:** SQLAlchemy 2.0 async (`asyncpg`) + Alembic (`apps/api/alembic/`).
- **Naming Conventions:** Explicit SQLAlchemy `MetaData(naming_convention=...)` for deterministic index, unique, check, and foreign-key names.
- **Timestamps:** All `TIMESTAMPTZ` in UTC (`DateTime(timezone=True)`).
- **Monetary Precision:** `NUMERIC(18, 4)` for prices and `NUMERIC(18, 2)` for currency amounts. Floating-point types are forbidden for financial columns.
- **Nullability:** Missing data is `NULL`, never `0`.

## 3. Implemented Migration History

- `0001_initial_foundation.py`: Creates `users`, `system_metadata`, and `audit_events` with strict `CHECK` constraints matching canonical enums (`role`, `status`, `schema_version > 0`).
- `0002_auth_sessions_profiles.py`: Creates `user_sessions`, `user_profiles` (`initial_capital_inr NUMERIC(18, 2) CHECK > 0`), and `user_credentials_vault` (`key_version > 0`).
- `0003_market_data_infra.py`: Creates `instrument_master`, `market_candles` (`NUMERIC(18, 4)` OHLC, nullable `volume`/`open_interest`, separate `candle_exchange_ts` & `received_ts`), and `feed_health_events`.
- `0004_market_intelligence.py`: Creates `intraday_levels` (`NUMERIC(18, 4)` PDH/PDL/PDC, OR 15m/30m, session VWAP) and `indicator_snapshots`.
- `0005_news_intelligence.py`: Creates `news_sources` and `news_items` (unique `dedupe_key`, trust-tier & impact checks).
- `0006_smart_alerts.py`: Creates `alert_rules`, `alert_events` (unique `dedupe_key`), and `alert_deliveries`.
- `0007_ai_agent_workforce_and_approvals.py`: Creates `agent_runs`, `market_assessments` (`AssessmentVerdict` check constraint with zero buy/sell commands), and `agent_approval_requests` (`pending_review` human-approval queue).
- `0008_options_intelligence.py`: Creates `option_chain_snapshots` and `option_contract_quotes` (`NUMERIC(18, 4)` prices, `NUMERIC(9, 6)` Greeks/IV, nullable missing quotes, `CE`/`PE` check constraint).
- `0009_quantitative_research_and_experiments.py`: Creates `research_datasets`, `research_experiments`, and `backtest_trades` (`side IN ('BUY')`, `NUMERIC(18, 4)` prices, `NUMERIC(18, 2)` INR PnL/costs).
- `0010_risk_guardian_paper_trading_and_journal.py`: Creates `risk_profiles`, `risk_gate_evaluations`, `paper_orders` (`risk_eval_id NOT NULL`, `BUY`/`INTRADAY` only, unique `idempotency_key`), `paper_positions`, and `trade_journal_entries`.
- `0011_engineering_autonomy_audit.py`: Creates `engineering_tasks` (`task_type` and `status` checks, `approved_by` FK to `users.id`) for owner-approved maintenance and release audits.

## 4. Planned Migrations

- All 10 roadmap phases (`0001`–`0011`) are implemented.
