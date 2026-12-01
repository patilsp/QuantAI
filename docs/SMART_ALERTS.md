# Smart Market Alerts — Quant AI

## 1. Status

- **Implemented (Phase 0):** Placeholder shell page (`apps/web/src/app/alerts/page.tsx`) and canonical enums (`AlertSeverity`, `AlertStatus`, `DeliveryChannel`) in `packages/quant-core`.
- **Planned (Phase 3):** Deterministic alert evaluation worker, cooldown/deduplication engine, and multi-channel delivery (`in_app`, `browser`, optional `telegram`/`email`).

## 2. Planned Architecture (Phase 3)

- **Deterministic Evaluation:** Alert conditions (price levels, VIX spikes, OI surges, feed disconnection, high-impact macro news) evaluate in deterministic Python code, never via free-form LLM polling.
- **Idempotency & Cooldowns:** Every alert trigger generates a deterministic dedupe key and respects per-rule cooldown windows so transient noise does not spam the owner.
- **Freshness Enforcement:** Market-derived alerts automatically suppress when `DataQuality` is `stale` or `unknown`, emitting a system-health alert instead of a false market signal.
- **Audit Trail:** Every fired, suppressed, and resolved alert is persisted with exact triggering metric values and UTC timestamps.
