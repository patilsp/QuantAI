# PHASE 09 — Paper Trading

**Phase Status:** `NOT IMPLEMENTED`  
**Target Migration(s):** `0010_risk_guardian_paper_trading_and_journal.py`

---

## 1. Business Objective
Provide a realistic, risk-controlled Paper Trading and Trade Journaling environment for manual `NIFTY` and `BANKNIFTY` intraday options buying (`CE`/`PE`, `BUY`, `INTRADAY`) configured around the owner's INR 100,000 capital baseline—enforcing every deterministic Risk Guardian rule before any simulated order is accepted and delivering honest post-trade performance analytics.

## 2. Technical Architecture
- **Deterministic Risk Guardian (`packages/quant-core/src/quant_core/risk/` — ADR-004):**
  - Pure Python module that evaluates every proposed paper trade against frozen risk rules: `data_quality` (must be `valid`), `market_session` (`open` only, square-off before `15:15 IST`), `daily_loss_limit`, `max_trades_per_day`, `max_concurrent_positions`, `max_consecutive_losses`, `deployment_cap` (max % of INR 100,000 capital), `contract_liquidity` (spread/volume), `risk_budget` (per-trade max loss), `clock_skew`, and `manual_halt`.
  - Returns `RiskGateResult` (`allowed | blocked`) with explicit `RiskBlockReason` codes. **No strategy, UI action, or AI agent can bypass a `blocked` decision.**
- **Paper Execution & Position Ledger:** Simulates fills against live Phase 2/Phase 7 bid/ask quotes (buying at ask, exiting at bid + Phase 8 cost/slippage model), tracks intraday MTM PnL in exact `Decimal`, and auto-squares off open paper positions at NSE intraday cutoff (`15:15 IST`).
- **Trade Journal & Performance Reporting:** Links every paper trade (and optional manually logged live DhanHQ execution) to setup tags, human rationale, mistakes, and rolling performance metrics.

## 3. Required Modules
- `packages/quant-core/src/quant_core/risk/` (`guardian.py`, `position_sizing.py`, `limits.py`)
- `apps/api/src/quant_api/services/paper_trading.py`, `services/journal.py`
- `apps/api/src/quant_api/routers/paper_trading.py`, `routers/journal.py`, `schemas/paper_trading.py`
- `workers/paper-engine/` (MTM updater, stop-loss/target simulator, 15:15 IST intraday auto-square-off)
- `packages/api-contracts/src/paper_trading.ts`, `journal.ts`
- `apps/web/src/app/paper/page.tsx`, `apps/web/src/app/journal/page.tsx`

## 4. Database Changes
- **`risk_profiles`:** `user_id (PK FK users.id)`, `allocated_capital_inr (NUMERIC(18,2) CHECK > 0 DEFAULT 100000.00)`, `max_daily_loss_inr (NUMERIC(18,2))`, `max_risk_per_trade_inr (NUMERIC(18,2))`, `max_deployment_pct (NUMERIC(5,2))`, `max_trades_per_day (INTEGER > 0)`, `max_concurrent_positions (INTEGER > 0)`, `max_consecutive_losses (INTEGER > 0)`, `manual_halt (BOOLEAN NOT NULL DEFAULT false)`, `updated_at (TIMESTAMPTZ)`.
- **`risk_gate_evaluations`:** Immutable audit log of every `allowed`/`blocked` decision with `reasons (TEXT[])`, `input_snapshot_json (JSONB)`, `evaluated_at (TIMESTAMPTZ)`.
- **`paper_orders`:** `id (UUID)`, `user_id (UUID FK)`, `risk_eval_id (UUID FK risk_gate_evaluations.id NOT NULL)`, `instrument_id (UUID FK)`, `side (VARCHAR(8) CHECK IN ('BUY'))`, `product_type (VARCHAR(16) CHECK IN ('INTRADAY'))`, `order_action (VARCHAR(16) CHECK IN ('ENTRY_BUY','EXIT_CLOSE'))`, `qty (INTEGER > 0)`, `fill_price (NUMERIC(18,4) NULL)`, `costs_inr (NUMERIC(18,2) NULL)`, `status (VARCHAR(16) CHECK IN ('pending','filled','rejected','cancelled'))`, `idempotency_key (VARCHAR(96) UNIQUE NOT NULL)`, `created_at`, `filled_at`.
- **`paper_positions`:** `id (UUID)`, `user_id (UUID FK)`, `instrument_id (UUID FK)`, `qty (INTEGER > 0)`, `avg_entry_price (NUMERIC(18,4))`, `stop_loss_price (NUMERIC(18,4) NULL)`, `target_price (NUMERIC(18,4) NULL)`, `realized_pnl_inr (NUMERIC(18,2) NULL)`, `status (VARCHAR(16) CHECK IN ('open','closed','expired','squared_off'))`, `opened_at`, `closed_at`.
- **`trade_journal_entries`:** `id (UUID)`, `user_id (UUID FK)`, `paper_position_id (UUID NULL FK)`, `execution_mode (VARCHAR(16) CHECK IN ('paper','manual_live_log'))`, `setup_tag (VARCHAR(64))`, `rationale (TEXT)`, `post_trade_notes (TEXT NULL)`, `emotion_tag (VARCHAR(32) NULL)`, `created_at`, `updated_at`.

## 5. API Contracts (`/api/v1`)
- `GET /api/v1/risk/profile` & `PATCH /api/v1/risk/profile` — Manage own risk limits and `manual_halt` kill switch.
- `POST /api/v1/paper/orders` (requires `Idempotency-Key` header) — Evaluates `RiskGuardian` first; rejects with `422 RISK_GATE_BLOCKED` if blocked; simulates fill if allowed.
- `GET /api/v1/paper/positions` & `POST /api/v1/paper/positions/{id}/close` — View open/closed positions and close intraday position.
- `GET /api/v1/paper/performance` — Realized PnL, win rate, expectancy, cost drag, drawdown, and capital utilization (exact `Decimal`).
- `GET /api/v1/journal` / `POST /api/v1/journal` / `PATCH /api/v1/journal/{id}` — Per-user trade journal CRUD.

## 6. Frontend Screens
- **Paper Trading Desk (`/paper`):** Clearly badged `PAPER SIMULATION ONLY — NO LIVE BROKER ORDERS`; shows live capital allocation (INR 100,000 default), Risk Guardian status & manual halt toggle, simulated entry/exit ticket, and open intraday positions with MTM PnL.
- **Trade Journal & Performance (`/journal`):** Chronological journal with setup tags, Risk Guardian audit links, and realized performance analytics.

## 7. Background Workers
- `workers/paper-engine`: Monitors open paper positions against live Redis quotes for simulated stop-loss/target exits and enforces mandatory `15:15 IST` intraday square-off.

## 8. External Integrations
- **None for execution.** Reads Phase 2/Phase 7 DhanHQ market quotes only. Zero broker order APIs.

## 9. Security Considerations
- Foreign-key constraint `paper_orders.risk_eval_id NOT NULL` enforces at the database level that no paper order can bypass `RiskGuardian`.
- Strict per-user isolation for capital, risk profiles, paper orders, positions, and journal entries.
- `Idempotency-Key` prevents double-click duplicate paper orders.

## 10. Failure Scenarios
- **Stale market feed during order submission:** `RiskGuardian` blocks entry with `RiskBlockReason.DATA_QUALITY`.
- **Daily loss limit or consecutive loss limit hit:** `RiskGuardian` blocks all further entries for the IST trading day.
- **Worker crash before 15:15 IST:** Startup reconciliation squares off overdue intraday paper positions using the recorded 15:15 IST closing quote (or flags `expired` if unavailable).

## 11. Testing Requirements
- 100% branch coverage on `RiskGuardian` (every `RiskBlockReason` tested + Hypothesis property tests on capital/sizing math).
- DB constraint test proving a paper order cannot be inserted without a valid `risk_eval_id`.
- Idempotency replay test (`Idempotency-Key` returns original order without duplicating).
- Intraday 15:15 IST auto-square-off test and per-user isolation tests.

## 12. Acceptance Criteria
- Every paper entry passes through deterministic `RiskGuardian` and records an immutable `risk_gate_evaluations` row.
- Simulated fills apply realistic bid/ask + Indian NSE cost/slippage models in exact `Decimal`.
- Manual halt immediately blocks all new paper entries.
- Zero live broker order-placement capability exists anywhere in the repository.

## 13. Dependencies on Previous Phases
- Hard dependency on **Phase 1** (users/capital), **Phase 2** (live quotes/freshness), **Phase 7** (option contracts/liquidity), and **Phase 8** (NSE cost/slippage models).

## 14. Estimated Complexity
- **High** (10–14 engineering days).

## 15. Explicit Exclusions
- **No live trading or live order placement.**
- No overnight positional holding or option selling/writing.

---

## Task Backlog

| Task ID | Title | Priority | Dependencies | Acceptance Criteria | Status |
| --- | --- | --- | --- | --- | --- |
| `P09-T01` | Deterministic `RiskGuardian` & position sizing engine in `quant-core` | P0 | Phase 2, Phase 7 | 100% branch coverage across all `RiskBlockReason` values; Hypothesis tests pass | `NOT IMPLEMENTED` |
| `P09-T02` | Alembic migration `0010` (`risk_profiles`, `risk_gate_evaluations`, `paper_orders`, `paper_positions`, `trade_journal_entries`) | P0 | Phase 1, Phase 8 | Upgrade/downgrade passes; `risk_eval_id NOT NULL`, `BUY`/`INTRADAY`, `NUMERIC` enforced | `NOT IMPLEMENTED` |
| `P09-T03` | Paper execution service with `Idempotency-Key`, live bid/ask fill sim & NSE cost model | P0 | `P09-T01`, `P09-T02` | Blocked risk evaluations return `422 RISK_GATE_BLOCKED`; replay is idempotent | `NOT IMPLEMENTED` |
| `P09-T04` | `workers/paper-engine` MTM tracker, SL/target sim & 15:15 IST auto-square-off | P0 | `P09-T03` | Clock-injected tests verify 15:15 IST square-off and stale-feed handling | `NOT IMPLEMENTED` |
| `P09-T05` | Risk, Paper Trading, Performance & Trade Journal REST APIs + Zod contracts | P0 | `P09-T03` | Per-user isolation and exact `Decimal` PnL/cost reporting verified | `NOT IMPLEMENTED` |
| `P09-T06` | Frontend Paper Trading Desk (`/paper`) & Trade Journal (`/journal`) | P1 | `P09-T05` | Clear paper-only banner, Risk Guardian status, journal CRUD, Vitest + build pass | `NOT IMPLEMENTED` |
