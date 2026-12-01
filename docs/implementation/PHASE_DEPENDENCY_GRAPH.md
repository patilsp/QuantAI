# Phase Dependency Graph — Quant AI

This document defines the strict execution dependencies across Phases 0–10 so human engineers and autonomous coding agents never start a phase before its prerequisites are verified.

## 1. Visual Dependency Graph

```mermaid
flowchart TD
    P0["Phase 0: Bootstrap (IMPLEMENTED)"]
    P1["Phase 1: Platform Foundation (NOT IMPLEMENTED)"]
    P2["Phase 2: Market Data Infrastructure (NOT IMPLEMENTED)"]
    P3["Phase 3: Market Intelligence (NOT IMPLEMENTED)"]
    P4["Phase 4: News Intelligence (NOT IMPLEMENTED)"]
    P5["Phase 5: Smart Alerts (NOT IMPLEMENTED)"]
    P6["Phase 6: AI Agent Workforce (NOT IMPLEMENTED)"]
    P7["Phase 7: Options Intelligence (NOT IMPLEMENTED)"]
    P8["Phase 8: Quantitative Research (NOT IMPLEMENTED)"]
    P9["Phase 9: Paper Trading (NOT IMPLEMENTED)"]
    P10["Phase 10: Engineering Autonomy (NOT IMPLEMENTED)"]

    P0 --> P1
    P1 --> P2
    P1 --> P4
    P2 --> P3
    P2 --> P4
    P2 --> P7
    P3 --> P5
    P4 --> P5
    P3 --> P6
    P4 --> P6
    P5 --> P6
    P3 --> P7
    P7 -. "enriches Options Analyst" .-> P6
    P2 --> P8
    P3 --> P8
    P7 --> P8
    P1 --> P9
    P2 --> P9
    P7 --> P9
    P8 --> P9
    P1 --> P10
    P6 --> P10
```

## 2. Hard vs. Soft Dependency Matrix

| Phase | Hard Prerequisites (Must Be Complete) | Soft / Enriching Prerequisites | Unlocks |
| --- | --- | --- | --- |
| **Phase 1** | Phase 0 (`IMPLEMENTED`), Docker + Postgres/Redis verified | None | Phase 2, Phase 4, Phase 9, Phase 10 |
| **Phase 2** | Phase 1 (encrypted credential vault, RBAC, audit log), ADR-022 approved | DhanHQ v2 entitlement checks (V1–V5) | Phase 3, Phase 4, Phase 7, Phase 8, Phase 9 |
| **Phase 3** | Phase 2 (live & historical NIFTY/BANKNIFTY/INDIAVIX candles + freshness) | None | Phase 5, Phase 6, Phase 7, Phase 8 |
| **Phase 4** | Phase 1 (RBAC, audit), Phase 2 (instrument allowlist/clock) | None | Phase 5, Phase 6 |
| **Phase 5** | Phase 3 (price/technical/VIX signals), Phase 4 (news impact events) | Phase 7 (OI/IV alerts in future extension) | Phase 6 |
| **Phase 6** | Phase 3, Phase 4, Phase 5 (advisory data feeds & alerts) | Phase 7 (enables Options Analyst Agent; otherwise returns `insufficient_data`) | Phase 10 |
| **Phase 7** | Phase 2 (DhanHQ option chain & instrument master), Phase 3 (spot/VIX context) | None | Phase 6 (Options Analyst), Phase 8, Phase 9 |
| **Phase 8** | Phase 2 (immutable Parquet history), Phase 3 (indicators), Phase 7 (option chain & Greeks) | None | Phase 9 |
| **Phase 9** | Phase 1 (users/capital), Phase 2 (live quotes & freshness), Phase 7 (option contracts), Phase 8 (cost/slippage models & Risk Guardian) | Phase 6 (advisory trade idea context) | Production-ready private desk |
| **Phase 10** | Phase 1 (CI/CD & audit), Phase 6 (controlled `AgentRuntime` & approval gates) | None | Ongoing autonomous maintenance |

## 3. Critical Path & Milestone Gates

1. **Gate A (End of Phase 1):** Real Postgres 16 + Redis 7 running in Docker Compose; owner login + RBAC + user isolation verified.
2. **Gate B (End of Phase 2):** Live DhanHQ v2 WebSocket + historical candles verified during NSE market hours with zero fabricated values and immutable Parquet archival.
3. **Gate C (End of Phase 5):** Complete deterministic intelligence stack (Market + News + Smart Alerts) delivering real-time Telegram/Browser alerts with stale-data suppression.
4. **Gate D (End of Phase 7):** Full `NIFTY`/`BANKNIFTY` option chain intelligence with verified Greeks, IV, OI, and liquidity filters.
5. **Gate E (End of Phase 9):** Deterministic Risk Guardian + walk-forward validated research + paper trading ledger & journal operating end-to-end with zero live order placement.
