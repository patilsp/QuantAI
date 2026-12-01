# Product Requirements — Quant AI

> Companion to the detailed canonical specification in [01_PRODUCT_REQUIREMENTS.md](./01_PRODUCT_REQUIREMENTS.md) and frozen decisions in [00_CANONICAL_DECISIONS.md](./00_CANONICAL_DECISIONS.md).

## 1. Mission & Scope

Quant AI is a **private**, AI-assisted quantitative trading intelligence and research platform built for Indian equity derivatives.

| Attribute | Specification |
| --- | --- |
| Primary Owner | 1 individual (`owner_admin`) |
| Future Users | 2–5 trusted users (`trader`, `viewer`) — owner-provisioned only |
| Initial Capital Config | INR 100,000 (configurable via environment/settings, never hardcoded) |
| Markets | Indian equity derivatives (NSE F&O) |
| Tradeable Instruments | `NIFTY` and `BANKNIFTY` options only (`INDIAVIX` for context only) |
| Trading Style | Intraday options buying (`CE`/`PE`, `BUY`, `INTRADAY`) only |
| Broker | DhanHQ API v2 only (read-only intelligence; no order placement) |
| Execution | Manual execution by the human owner |

## 2. Explicit Non-Goals (Permanently Excluded)

- No public SaaS registration, subscriptions, billing, or enterprise multi-tenancy.
- No live order placement, automated execution, or broker order-staging APIs.
- No options selling/writing, futures trading, or positional overnight strategies.
- No autonomous LLM trade authorization.

## 3. Current Implementation Status vs. Planned Capabilities

### Implemented (Starter Bootstrap — Phase 0)
- Monorepo layout (`apps/api`, `apps/web`, `packages/quant-core`, `packages/api-contracts`).
- FastAPI service with `/api/v1/health/live`, `/api/v1/health/ready`, and `/api/v1/system/info`.
- Canonical error envelope, request ID propagation, structured JSON logging, and OpenTelemetry-ready hooks.
- Pure domain allowlist (`NIFTY`, `BANKNIFTY`, `INDIAVIX`), canonical enums (`Side.BUY`, `ProductType.INTRADAY`), and IST market session clock in `packages/quant-core`.
- Minimal Next.js App Router Command Center shell with live System Health diagnostics and placeholder navigation for future modules.
- Automated negative-capability tests verifying absence of order-placement and public-signup routes.

### Planned (Phases 1–6)
1. **Phase 1:** Owner-provisioned authentication (server-side sessions, Argon2id, RBAC).
2. **Phase 2:** DhanHQ v2 read-only market data ingestion, raw Parquet archival, and versioned instrument master.
3. **Phase 3:** Financial news intelligence ingestion, deduplication, and smart market alerts.
4. **Phase 4:** Options chain analytics (Greeks, IV, OI shifts, PCR, max pain) powered by NumPy/Polars/SciPy.
5. **Phase 5:** Controlled AI-assisted analysis via LangGraph behind `AgentRuntime` + deterministic Risk Guardian veto layer.
6. **Phase 6:** Historical research datasets and paper trading simulation.
