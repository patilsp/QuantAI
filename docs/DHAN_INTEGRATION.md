# DhanHQ API v2 Integration — Quant AI

## 1. Status

- **Implemented:** Environment configuration placeholders (`DHAN_CLIENT_ID`, `DHAN_ACCESS_TOKEN` commented in `.env.example`, excluded from logs and LLM contexts).
- **Planned (Phase 2):** Read-only market data adapter isolated under a dedicated I/O package (`packages/broker-dhan/` or `apps/api/src/quant_api/brokers/dhan/` — never inside pure `packages/quant-core/`). See proposed ADR-022 in [DECISION_LOG.md](./DECISION_LOG.md).

## 2. Hard Integration Rules

1. **Sole Broker:** DhanHQ API v2 is the only supported broker integration.
2. **Read-Only Scope:** Only market quotes, historical OHLCV, option chain, and instrument master endpoints are permitted. **Order placement, modification, and cancellation endpoints MUST NOT be implemented.**
3. **Strict Isolation:** No application service or router may import Dhan HTTP clients directly; all access goes through the single Dhan adapter interface.
4. **Credential Hygiene:**
   - Tokens are loaded exclusively from environment variables or encrypted user vault storage (Phase 1+).
   - Broker credentials MUST NEVER be logged, serialized into HTTP responses, or passed to any LLM prompt or agent state.
5. **Raw-First Archival:** Every inbound Dhan payload is persisted verbatim (with `received_ts`, `source="dhanhq_v2"`, and `schema_version`) before parsing into typed domain models.

## 3. Planned Phase 2 Capabilities

- Instrument master daily sync for `NIFTY`, `BANKNIFTY`, and `INDIAVIX` keyed by `(exchange, segment, security_id)`.
- WebSocket live market feed worker with heartbeat tracking, reconnect backoff, and `FeedStatus` / `DataQuality` publishing to Redis.
- Rate-limit and token-expiry alerting without silent fallback to stale prices.
- Entitlement verification checklist (live feed depth, option chain rate limits, historical intraday candle lookback) before production reliance.
