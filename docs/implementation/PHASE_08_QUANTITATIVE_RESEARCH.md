# PHASE 08 — Quantitative Research

**Phase Status:** `NOT IMPLEMENTED`  
**Target Migration(s):** `0009_quantitative_research_and_experiments.py`

---

## 1. Business Objective
Enable rigorous, reproducible, zero-lookahead quantitative research for `NIFTY` and `BANKNIFTY` intraday options buying (`CE`/`PE`, `BUY`, `INTRADAY`) using immutable historical Parquet datasets, an event-driven backtester, realistic Indian NSE options transaction-cost and slippage models, walk-forward validation, and structured experiment tracking.

## 2. Technical Architecture
- **Immutable Historical Dataset Catalog:** Polars lazy scans over partitioned Parquet datasets archived from Phase 2 & Phase 7 (or verified owner-imported NSE historical datasets). Missing date ranges fail loudly (`DATASET_GAP_ERROR`)—never silently interpolated or fabricated.
- **Pure Event-Driven Backtesting Engine (`packages/quant-core/src/quant_core/research/`):**
  - Strictly causal bar/tick replay (`exchange_ts` ordered) preventing lookahead bias.
  - Explicit **Strategy Registry** (`StrategyProtocol`) restricted to `Side.BUY`, `ProductType.INTRADAY`, and `NIFTY`/`BANKNIFTY` options.
  - **Execution Simulator & Cost Model:** Models realistic NSE intraday options buying costs (brokerage per order, STT on sell leg, NSE exchange transaction charges, SEBI turnover fee, GST, stamp duty on buy leg) plus configurable bid-ask spread & volume-based slippage—all in exact `Decimal`.
  - **Walk-Forward Validation:** Rolling train/validation/out-of-sample splits with overfit diagnostics (IS vs. OOS Sharpe/expectancy degradation, drawdown, win-rate stability).
- **Experiment Tracking:** Every run persists git commit SHA, dataset manifest hash, strategy version, parameter JSON, cost-model config, and reproducible metrics in PostgreSQL.

## 3. Required Modules
- `packages/quant-core/src/quant_core/research/` (`strategy_registry.py`, `datasets.py`, `backtester.py`, `execution_sim.py`, `costs_india.py`, `slippage.py`, `walk_forward.py`, `metrics.py`)
- `workers/research/` (`main.py` — async experiment runner)
- `apps/api/src/quant_api/routers/research.py`, `schemas/research.py`
- `packages/api-contracts/src/research.ts`
- `apps/web/src/app/research/page.tsx`, `apps/web/src/components/research/`

## 4. Database Changes
- **`research_datasets`:** `id (UUID)`, `name (VARCHAR(120) UNIQUE)`, `instrument (VARCHAR(16))`, `granularity (VARCHAR(16))`, `storage_uri (TEXT)`, `from_utc (TIMESTAMPTZ)`, `to_utc (TIMESTAMPTZ)`, `manifest_sha256 (VARCHAR(64))`, `row_count (BIGINT)`, `created_at (TIMESTAMPTZ)`.
- **`research_experiments`:** `id (UUID)`, `user_id (UUID FK users.id)`, `strategy_name (VARCHAR(80))`, `strategy_version (VARCHAR(32))`, `git_commit_sha (VARCHAR(40))`, `dataset_id (UUID FK research_datasets.id)`, `params_json (JSONB)`, `cost_model_json (JSONB)`, `status (VARCHAR(24) CHECK IN ('queued','running','succeeded','failed','cancelled'))`, `metrics_json (JSONB NULL)`, `walk_forward_json (JSONB NULL)`, `error_message (TEXT NULL)`, `started_at`, `completed_at`.
- **`backtest_trades`:** `id (BIGINT IDENTITY)`, `experiment_id (UUID FK research_experiments.id)`, `instrument (VARCHAR(16))`, `option_type (VARCHAR(4) CHECK IN ('CE','PE'))`, `strike_price (NUMERIC(18,4))`, `expiry_date (DATE)`, `side (VARCHAR(8) CHECK IN ('BUY'))`, `qty (INTEGER > 0)`, `entry_price/exit_price (NUMERIC(18,4))`, `gross_pnl/costs_inr/net_pnl (NUMERIC(18,2))`, `entry_ts/exit_ts (TIMESTAMPTZ)`.

## 5. API Contracts (`/api/v1`)
- `GET /api/v1/research/strategies` — Registered strategies and parameter schemas.
- `GET /api/v1/research/datasets` — Registered immutable Parquet datasets and coverage ranges.
- `POST /api/v1/research/experiments` — Queue a deterministic backtest or walk-forward run (`owner_admin` / `trader`).
- `GET /api/v1/research/experiments` & `GET /api/v1/research/experiments/{id}` — Inspect status, metrics, walk-forward folds, and trade ledger.

## 6. Frontend Screens
- **Quantitative Research Lab (`/research`):** Dataset coverage viewer, strategy parameter launcher, experiment comparison table (Net PnL, Max Drawdown, Win Rate, Profit Factor, Cost Drag, IS vs. OOS Walk-Forward splits), and trade-by-trade inspection.

## 7. Background Workers
- `workers/research`: Pulls queued experiments, verifies dataset manifest SHA-256, runs pure `quant-core` event-driven backtester in isolated process with memory/CPU timeouts, and persists reproducible results.

## 8. External Integrations
- Local Parquet filesystem or S3-compatible object storage (MinIO/R2/S3, optional when dataset size justifies it per ADR-002).

## 9. Security Considerations
- Strategy registry executes only version-controlled, reviewed Python classes—**never arbitrary user-submitted `eval()`/`exec()` code**.
- Strict per-user isolation on experiments; `viewer` is read-only.

## 10. Failure Scenarios
- **Missing historical data range:** Backtester aborts with `DATASET_GAP_ERROR` rather than fabricating bars or skipping silently.
- **Lookahead leak attempt:** Event-driven engine exposes only `t <= current_ts` slices; automated anti-lookahead tests verify identical output on truncated vs. full future datasets.
- **Runaway parameter sweep:** Worker enforces max-runtime and max-fold caps.

## 11. Testing Requirements
- Anti-lookahead invariant tests (truncating future data must produce bit-identical trades up to cutoff `t`).
- Exact `Decimal` NSE cost & slippage unit tests + Hypothesis conservation tests (`net_pnl == gross_pnl - total_costs`).
- Walk-forward split non-overlap tests (train end < validation start < test start).
- Governance test verifying backtester rejects `SELL` / option-writing or non-`NIFTY`/`BANKNIFTY` instruments.

## 12. Acceptance Criteria
- Backtests are 100% deterministic and reproducible given `(git_commit_sha, dataset_manifest_sha256, params_json, cost_model_json)`.
- Transaction costs and slippage are explicitly itemized in INR (`Decimal`).
- Walk-forward validation reports in-sample vs. out-of-sample metrics without leakage.

## 13. Dependencies on Previous Phases
- Hard dependency on **Phase 2** (immutable Parquet datasets), **Phase 3** (indicators), and **Phase 7** (options pricing/Greeks).

## 14. Estimated Complexity
- **Very High** (14–18 engineering days).

## 15. Explicit Exclusions
- No live capital deployment or broker order routing from backtest results.
- No fabricated or synthetic market histories presented as real NSE backtests.

---

## Task Backlog

| Task ID | Title | Priority | Dependencies | Acceptance Criteria | Status |
| --- | --- | --- | --- | --- | --- |
| `P08-T01` | Immutable Parquet dataset catalog & SHA-256 manifest verifier (`quant-core`) | P0 | Phase 2, Phase 7 | Fails loudly on missing ranges or checksum mismatch; Polars lazy scans verified | `NOT IMPLEMENTED` |
| `P08-T02` | Exact `Decimal` Indian NSE options transaction cost & slippage models | P0 | Phase 7 | Unit + Hypothesis tests verify brokerage, STT, exchange, SEBI, GST, stamp duty, slippage | `NOT IMPLEMENTED` |
| `P08-T03` | Strategy Registry & causal event-driven backtester (`BUY` + `INTRADAY` only) | P0 | `P08-T01`, `P08-T02` | Anti-lookahead test passes; rejects `SELL` or unsupported instruments | `NOT IMPLEMENTED` |
| `P08-T04` | Walk-forward validation engine & performance metric calculator | P0 | `P08-T03` | Non-overlapping folds enforced; IS vs. OOS metrics & drawdown verified | `NOT IMPLEMENTED` |
| `P08-T05` | Alembic migration `0009` (`research_datasets`, `research_experiments`, `backtest_trades`) | P0 | Phase 7 | Upgrade/downgrade passes; `NUMERIC` money columns enforced | `NOT IMPLEMENTED` |
| `P08-T06` | `workers/research` async runner + Research REST APIs + Zod contracts | P0 | `P08-T04`, `P08-T05` | Reproducible experiment persistence and RBAC verified | `NOT IMPLEMENTED` |
| `P08-T07` | Frontend Quantitative Research Lab (`/research`) | P1 | `P08-T06` | Experiment launcher, comparison table, cost breakdown, Vitest + build pass | `NOT IMPLEMENTED` |
