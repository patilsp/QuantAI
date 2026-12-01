# Master Implementation Roadmap — Quant AI

**Status:** Authoritative Program Plan (Phase 0 Implemented; Phases 1–10 `NOT IMPLEMENTED`)  
**Scope:** Private AI-assisted quantitative trading intelligence & research platform for `NIFTY` and `BANKNIFTY` intraday options buying (`CE`/`PE`, `BUY`, `INTRADAY`), DhanHQ API v2 read-only data, manual execution only.  
**Governance:** All phases strictly obey [AGENTS.md](../../AGENTS.md), [00_CANONICAL_DECISIONS.md](../00_CANONICAL_DECISIONS.md), and [ARCHITECTURE_REVIEW.md](../ARCHITECTURE_REVIEW.md).

---

## 1. Program Phase Index

| Phase | Specification | Primary Objective | Dependencies | Complexity | Status |
| --- | --- | --- | --- | --- | --- |
| **Phase 0** | [PHASE_0_BOOTSTRAP.md](./PHASE_0_BOOTSTRAP.md) | Monorepo bootstrap, health/system API, dashboard shell, governance tests, CI | None | Medium | **IMPLEMENTED** |
| **Phase 1** | [PHASE_01_FOUNDATION.md](./PHASE_01_FOUNDATION.md) | Auth (Argon2id + server-side sessions), RBAC (owner/trader/viewer), user profiles, capital config, audit logging, DX | Phase 0 | Medium | **NOT IMPLEMENTED** |
| **Phase 2** | [PHASE_02_MARKET_DATA.md](./PHASE_02_MARKET_DATA.md) | DhanHQ v2 read-only auth, versioned instrument master, binary WebSocket feed, historical candles, data quality, raw Parquet persistence | Phase 1 | High | **NOT IMPLEMENTED** |
| **Phase 3** | [PHASE_03_MARKET_INTELLIGENCE.md](./PHASE_03_MARKET_INTELLIGENCE.md) | NIFTY, BANKNIFTY & INDIAVIX dashboards, deterministic indicators, VWAP, opening range, market structure, multi-timeframe analysis | Phase 2 | Medium-High | **NOT IMPLEMENTED** |
| **Phase 4** | [PHASE_04_NEWS_INTELLIGENCE.md](./PHASE_04_NEWS_INTELLIGENCE.md) | News provider adapters, official NSE/RBI/SEBI announcements, dedupe, classification, AI summaries, impact scoring, source verification | Phase 1, Phase 2 (symbols/clock) | Medium-High | **NOT IMPLEMENTED** |
| **Phase 5** | [PHASE_05_SMART_ALERTS.md](./PHASE_05_SMART_ALERTS.md) | Alert rules, price/technical/news/volatility alerts, cooldowns, stale-data suppression, in-app, browser push, Telegram delivery | Phase 3, Phase 4 | Medium | **NOT IMPLEMENTED** |
| **Phase 6** | [PHASE_06_AI_AGENT_WORKFORCE.md](./PHASE_06_AI_AGENT_WORKFORCE.md) | LangGraph `AgentRuntime`, 6 specialized advisory agents, strict tool permissions, observability, human approval workflow | Phase 3, Phase 4, Phase 5 (optional Phase 7 enrichment) | High | **NOT IMPLEMENTED** |
| **Phase 7** | [PHASE_07_OPTIONS_INTELLIGENCE.md](./PHASE_07_OPTIONS_INTELLIGENCE.md) | Option chain ingestion, contract selection (`CE`/`PE`), Black-Scholes Greeks & IV verification, OI analysis, liquidity/spread filters, expiry handling | Phase 2, Phase 3 | High | **NOT IMPLEMENTED** |
| **Phase 8** | [PHASE_08_QUANTITATIVE_RESEARCH.md](./PHASE_08_QUANTITATIVE_RESEARCH.md) | Strategy registry, Parquet historical datasets, event-driven backtester, execution/cost/slippage models, walk-forward validation, experiment tracking | Phase 2, Phase 3, Phase 7 | Very High | **NOT IMPLEMENTED** |
| **Phase 9** | [PHASE_09_PAPER_TRADING.md](./PHASE_09_PAPER_TRADING.md) | Deterministic Risk Guardian, paper order/position ledger, capital allocation (INR 100,000 default), trade journal, performance reporting | Phase 1, Phase 2, Phase 7, Phase 8 | High | **NOT IMPLEMENTED** |
| **Phase 10** | [PHASE_10_ENGINEERING_AUTONOMY.md](./PHASE_10_ENGINEERING_AUTONOMY.md) | Repo monitoring, issue generation, automated test diagnosis, PR prep, dependency/doc maintenance, human-approved deployment | Phase 1, Phase 6 | Medium-High | **NOT IMPLEMENTED** |

---

## 2. Program-Wide Non-Negotiable Invariants

Every phase specification enforces these permanent boundaries:
1. **No Live Trading / No Order Placement:** DhanHQ order APIs (`POST /v2/orders`, etc.) are permanently excluded from every phase.
2. **Intraday Options Buying Only:** `NIFTY` and `BANKNIFTY` (`CE`/`PE`, `BUY`, `INTRADAY`); `INDIAVIX` is context-only.
3. **No Fabricated Data:** Missing values stay `None`/`NULL` — never `0`. Backtests and dashboards fail loudly when data is missing or stale.
4. **Exact Money Arithmetic:** `Decimal` in Python and `NUMERIC` in PostgreSQL; `float` is forbidden for prices, capital, and PnL.
5. **UTC Storage, IST Presentation:** All DB timestamps are `TIMESTAMPTZ` in UTC; exchange timestamps (`*_exchange_ts`) and receipt timestamps (`*_received_ts`) are never conflated.
6. **Zero Secrets in LLM Context:** Broker tokens, session cookies, and credentials never enter AI prompts or agent state.
7. **Deterministic Risk Supremacy:** No LLM or strategy module can override the deterministic Risk Guardian.
8. **Pure Quant Core:** `packages/quant-core` remains 100% free of HTTP, DB, Redis, and LLM SDK imports (DhanHQ I/O lives in `packages/broker-dhan/` per proposed ADR-022).

---

## 3. Execution Ordering & Parallelism Windows

- **Critical Path (Sequential Spine):** `Phase 0` → `Phase 1` → `Phase 2` → `Phase 3` → `Phase 7` → `Phase 8` → `Phase 9`.
- **Parallelizable Tracks:**
  - After **Phase 1 + Phase 2**, **Phase 3 (Market Intelligence)** and **Phase 4 (News Intelligence)** can execute in parallel.
  - After **Phase 2 + Phase 3**, **Phase 7 (Options Intelligence)** can execute in parallel with **Phase 4 (News)** and **Phase 5 (Smart Alerts)**.
  - **Phase 6 (AI Agent Workforce)** starts after Phase 3 + Phase 4 + Phase 5 (with the Options Analyst Agent activating once Phase 7 option-chain tools land, or degrading gracefully to `insufficient_data`).
  - **Phase 10 (Engineering Autonomy)** can start after Phase 1 + Phase 6 independently of Phase 8/9 research & paper trading.

---

## 4. Autonomous Agent Execution Protocol

To execute any task from this roadmap:
1. Read `AGENTS.md`, `docs/00_CANONICAL_DECISIONS.md`, and `docs/ARCHITECTURE_REVIEW.md`.
2. Check [PHASE_DEPENDENCY_GRAPH.md](./PHASE_DEPENDENCY_GRAPH.md) to verify prerequisite phases/tasks are `DONE`.
3. Select the highest-priority `NOT IMPLEMENTED` task whose dependencies are satisfied.
4. Implement strictly within the task's acceptance criteria and explicit exclusions.
5. Run all quality gates (`ruff`, `mypy --strict`, `pytest`, `alembic`, `pnpm lint`, `pnpm typecheck`, `pnpm test`, `pnpm build`).
6. Update task status and `docs/` before opening a PR using `.github/PULL_REQUEST_TEMPLATE.md`.
