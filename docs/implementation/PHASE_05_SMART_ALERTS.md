# PHASE 05 — Smart Alerts

**Phase Status:** `IMPLEMENTED` (`P05-T01`–`P05-T06` implemented & verified)  
**Target Migration(s):** `0006_smart_alerts.py`

---

## 1. Business Objective
Notify the owner and trusted users immediately when deterministic price levels, technical conditions, volatility spikes (`INDIAVIX`), high-impact news catalysts, or feed-health degradations occur—with strict deduplication, cooldowns, stale-data suppression, and reliable multi-channel delivery (In-App, Browser Notifications, Telegram).

## 2. Technical Architecture
- **Deterministic Alert Engine (`workers/alert-engine`):** Evaluates user-scoped `alert_rules` purely in deterministic Python against live Redis market/indicator state and PostgreSQL news events.
- **Freshness Gate (ADR-018):** Before evaluating any market/technical/volatility rule, the engine checks `DataQuality`. If `DataQuality != valid`, market alerts are **suppressed** (`status='suppressed'`) and a system-health alert fires instead.
- **Idempotency & Cooldowns (ADR-017):** Every trigger computes a deterministic `dedupe_key` (`rule_id + bucket_ts`) and checks Redis cooldown TTLs before writing `alert_events` and dispatching notifications.
- **Delivery Outbox:** `alert_deliveries` tracks per-channel (`in_app`, `browser`, `telegram`) delivery state with bounded retries.

## 3. Required Modules
- `packages/quant-core/src/quant_core/alerts/` (`evaluator.py` — pure deterministic rule evaluation)
- `workers/alert-engine/` (`main.py`, `dispatcher.py`, `channels/telegram.py`, `channels/web_push.py`)
- `apps/api/src/quant_api/routers/alerts.py`, `schemas/alerts.py`
- `packages/api-contracts/src/alerts.ts`
- `apps/web/src/app/alerts/page.tsx`, `apps/web/src/components/alerts/`

## 4. Database Changes
- **`alert_rules`:** `id (UUID)`, `user_id (UUID FK users.id)`, `name (VARCHAR(120))`, `rule_type (VARCHAR(24) CHECK IN ('price','technical','news','volatility','system_health'))`, `instrument (VARCHAR(16) NULL CHECK IN ('NIFTY','BANKNIFTY','INDIAVIX'))`, `condition_json (JSONB NOT NULL)`, `severity (VARCHAR(16) CHECK IN ('critical','high','medium','info'))`, `channels (TEXT[] NOT NULL)`, `cooldown_seconds (INTEGER NOT NULL CHECK >= 60 DEFAULT 300)`, `enabled (BOOLEAN NOT NULL DEFAULT true)`, `created_at`, `updated_at`.
- **`alert_events`:** `id (UUID)`, `rule_id (UUID FK alert_rules.id)`, `user_id (UUID FK users.id)`, `dedupe_key (VARCHAR(96) UNIQUE NOT NULL)`, `status (VARCHAR(16) CHECK IN ('active','fired','suppressed','expired','resolved'))`, `severity (VARCHAR(16))`, `title (VARCHAR(200))`, `trigger_snapshot_json (JSONB NOT NULL)`, `data_quality (VARCHAR(16))`, `occurred_at (TIMESTAMPTZ NOT NULL)`, `acknowledged_at (TIMESTAMPTZ NULL)`.
- **`alert_deliveries`:** `id (UUID)`, `event_id (UUID FK alert_events.id)`, `channel (VARCHAR(16) CHECK IN ('in_app','browser','telegram','email'))`, `delivery_status (VARCHAR(16) CHECK IN ('pending','sent','failed'))`, `attempts (INTEGER DEFAULT 0)`, `last_error (TEXT NULL)`, `sent_at (TIMESTAMPTZ NULL)`.

## 5. API Contracts (`/api/v1`)
- `GET /api/v1/alerts/rules` / `POST /api/v1/alerts/rules` / `PATCH /api/v1/alerts/rules/{id}` / `DELETE /api/v1/alerts/rules/{id}` (per-user isolated; `viewer` read-only).
- `GET /api/v1/alerts/events` — Cursor-paginated alert history filterable by `severity`, `status`, and `instrument`.
- `POST /api/v1/alerts/events/{id}/acknowledge` — Mark alert acknowledged.
- `POST /api/v1/alerts/channels/telegram/test` — Send verified test message to owner's configured Telegram chat.

## 6. Frontend Screens
- **Smart Alerts Manager (`/alerts`):** Rule builder for Price, Technical (VWAP/OR cross), Volatility (`INDIAVIX`), and High-Impact News rules; live alert feed with acknowledge controls and Browser Notification permission toggle.

## 7. Background Workers
- `workers/alert-engine`: Subscribes to Redis market/indicator updates and Postgres news events, evaluates rules deterministically, enforces cooldowns, and dispatches channel deliveries.

## 8. External Integrations
- **Telegram Bot API (`https://api.telegram.org/bot<TOKEN>/sendMessage`):** Official Bot API; bot token and per-user `chat_id` stored encrypted in `user_credentials_vault` (never logged or exposed to LLMs).
- **Browser Notifications API:** Standard W3C Notifications API / Web Push (no paid third-party push vendor required).

## 9. Security Considerations
- Strict per-user isolation: users only see and manage their own alert rules and events.
- Telegram bot token stored encrypted; outbound HTTP timeouts (5s) and URL validation prevent SSRF.
- Notification payloads never include credentials or raw account IDs.

## 10. Failure Scenarios
- **Stale market feed:** Market/technical/volatility rules suppress automatically (`status='suppressed'`); system-health alert fires once per cooldown.
- **Telegram API timeout or 429:** Delivery outbox retries with exponential backoff (max 3 attempts) while `in_app` alert remains immediately visible.
- **Oscillating price around threshold:** Cooldown TTL + hysteresis prevents alert storms.

## 11. Testing Requirements
- Pure `quant-core` evaluator tests for price, VWAP/OR technical, VIX volatility, news impact, and stale-data suppression.
- Deduplication & cooldown integration tests with Redis.
- Mocked Telegram Bot API delivery & retry tests.
- RBAC and per-user isolation tests on rules and events.

## 12. Acceptance Criteria
- Price, technical, volatility, news, and feed-health alerts evaluate deterministically and deliver via In-App, Browser, and Telegram.
- Duplicate triggers within cooldown window are suppressed idempotently.
- Stale market data never emits false market alerts.

## 13. Dependencies on Previous Phases
- Hard dependency on **Phase 3** (Market Intelligence) and **Phase 4** (News Intelligence).

## 14. Estimated Complexity
- **Medium** (6–8 engineering days).

## 15. Explicit Exclusions
- No automated order execution triggered by alerts.
- No SMS/paid telephony gateways without owner approval.

---

## Task Backlog

| Task ID | Title | Priority | Dependencies | Acceptance Criteria | Status |
| --- | --- | --- | --- | --- | --- |
| `P05-T01` | Alembic migration `0006` (`alert_rules`, `alert_events`, `alert_deliveries`) | P0 | Phase 3, Phase 4 | Upgrade/downgrade passes; unique `dedupe_key` and cooldown checks enforced | `IMPLEMENTED` |
| `P05-T02` | Pure deterministic rule evaluator in `quant-core` (price, technical, VIX, news, freshness gate) | P0 | `P05-T01` | Unit + Hypothesis tests prove stale-data suppression and exact threshold math | `IMPLEMENTED` |
| `P05-T03` | `workers/alert-engine` event loop, Redis cooldowns & idempotent event writer | P0 | `P05-T02` | Repeated threshold crossings within cooldown emit exactly 1 event | `IMPLEMENTED` |
| `P05-T04` | Telegram Bot API & Browser Notification delivery channels with retry outbox | P0 | `P05-T03` | Mocked delivery + 429 retry tests pass; encrypted token never logged | `IMPLEMENTED` |
| `P05-T05` | Alerts CRUD, event history & acknowledge REST APIs + Zod contracts | P0 | `P05-T03` | Per-user isolation and `viewer` read-only RBAC verified | `IMPLEMENTED` |
| `P05-T06` | Frontend Smart Alerts Manager & Browser Notification opt-in (`/alerts`) | P1 | `P05-T04`, `P05-T05` | Rule creation, live history, acknowledge, and browser notifications verified | `IMPLEMENTED` |
