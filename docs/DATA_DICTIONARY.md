# Data Dictionary — Quant AI

## 1. Universal Data Rules

- **Timestamps:** All stored as `TIMESTAMPTZ` in UTC. Exchange-sourced timestamps use `*_exchange_ts`; local receipt uses `*_received_ts`.
- **Financial Precision:** Prices use `NUMERIC(18, 4)`, monetary amounts use `NUMERIC(18, 2)`, Greeks use `NUMERIC(9, 6)`. `FLOAT`/`DOUBLE PRECISION` are forbidden for financial columns.
- **Missing Data:** Unknown or unavailable values MUST be stored as `NULL` (Python `None`). Never coerce missing values to `0`.
- **Immutability:** Raw market payloads and audit events are append-only and never mutated in place.
- **Metadata:** Ingested records preserve `source`, `schema_version`, `exchange_ts`, and `received_ts`.

## 2. Canonical Enumerations (Implemented in `packages/quant-core/src/quant_core/enums.py`)

| Enum | Allowed Values | Notes |
| --- | --- | --- |
| `Role` | `owner_admin`, `trader`, `viewer` | Server-side RBAC |
| `UserStatus` | `active`, `suspended`, `invited` | No self-signup |
| `Instrument` | `NIFTY`, `BANKNIFTY`, `INDIAVIX` | `INDIAVIX` is context-only |
| `OptionType` | `CE`, `PE` | Options contracts only |
| `Side` | `BUY` | Intraday buying only; `SELL` absent |
| `ProductType` | `INTRADAY` | No positional/futures |
| `DataQuality` | `valid`, `delayed`, `stale`, `unknown`, `invalid` | Gates downstream decisions |
| `FeedStatus` | `connected`, `degraded`, `reconnecting`, `disconnected`, `halted` | Live feed health |
| `SessionPhase` | `pre_open`, `open`, `closing`, `closed`, `holiday` | NSE F&O IST schedule |

## 3. Implemented Tables (Migration `0001_initial_foundation`)

### `users`
| Column | Type | Nullable | Description |
| --- | --- | --- | --- |
| `id` | `UUID` | No | Application-generated UUID primary key |
| `email` | `VARCHAR(320)` | No | Unique owner-provisioned email |
| `display_name` | `VARCHAR(120)` | No | Human-readable display name |
| `role` | `VARCHAR(32)` | No | Check constrained to `owner_admin`, `trader`, `viewer` |
| `status` | `VARCHAR(32)` | No | Check constrained to `active`, `suspended`, `invited` |
| `password_hash` | `TEXT` | Yes | Argon2id hash (populated in Phase 1 auth) |
| `created_at` | `TIMESTAMPTZ` | No | UTC creation time |
| `updated_at` | `TIMESTAMPTZ` | No | UTC last update time |

### `system_metadata`
| Column | Type | Nullable | Description |
| --- | --- | --- | --- |
| `key` | `VARCHAR(128)` | No | Primary key (e.g., `schema_version`, `bootstrap_status`) |
| `value_json` | `JSONB` | No | Structured metadata payload |
| `updated_at` | `TIMESTAMPTZ` | No | UTC last update time |

### `audit_events`
| Column | Type | Nullable | Description |
| --- | --- | --- | --- |
| `id` | `BIGINT GENERATED ALWAYS AS IDENTITY` | No | Monotonic append-only event ID |
| `event_type` | `VARCHAR(128)` | No | Namespaced event identifier |
| `actor_user_id` | `UUID` | Yes | FK to `users.id` (`NULL` for system events) |
| `request_id` | `VARCHAR(64)` | Yes | Correlated HTTP/worker request ID |
| `payload_json` | `JSONB` | No | Structured immutable audit context (never contains secrets) |
| `source` | `VARCHAR(64)` | No | Originating component |
| `schema_version` | `INTEGER` | No | Payload schema version |
| `occurred_at` | `TIMESTAMPTZ` | No | UTC event timestamp |

## 4. Planned Tables (Phases 1–6)

- **Phase 1:** `user_sessions`, `risk_profiles`
- **Phase 2:** `instrument_master` (versioned by `(exchange, segment, security_id, valid_from, valid_to)`), `market_candles`, `option_chain_snapshots`
- **Phase 3:** `news_items`, `alert_rules`, `alert_events`
- **Phase 5:** `agent_runs`, `market_assessments`, `trade_ideas`
- **Phase 6:** `paper_orders`, `paper_positions`, `trade_journal_entries`
