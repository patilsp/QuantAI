# 00 — Canonical Decisions

**Status:** FROZEN v1.0
**Date:** 2026-12-01 (IST)
**Owner:** Repository owner
**Supersedes:** nothing
**Change control:** Any change to a "FROZEN" item requires a new ADR appended to §4 and a version bump of this document. Implementation code must cite the ADR it depends on.

---

## 1. How to use this document

This file is the **single source of truth** for every decision that more than one module depends on. All other documents in `docs/` are consumers of this file and may not contradict it.

Rules:

1. If another document conflicts with this file, **this file wins** and the other document has a defect.
2. Anything in this file marked **FROZEN** must not be silently changed during implementation. Change it by ADR.
3. Anything in §9 **VERIFICATION BACKLOG** is *not* decided — it is a fact we do not yet know. Do not encode guesses as constants.
4. Numbers in §5 are *test settings for paper validation*, not optimised parameters. They are configuration, never compiled into logic.

---

## 2. Product identity and boundaries (FROZEN)

| Item | Value |
| --- | --- |
| Product name | Quant AI |
| Product class | Private quantitative trading intelligence & decision support |
| Users at launch | 1 (owner), architecture supports 2–5 |
| Registration | Closed. Owner-provisioned accounts only. **No public signup.** |
| Capital under configuration | ₹1,00,000 (configurable, never hardcoded) |
| Instruments | NIFTY, BANKNIFTY (+ INDIA VIX as context only) |
| Trading style | Intraday options **buying** only (CE/PE) |
| Broker integration | DhanHQ API v2 — sole broker |
| Execution | **Manual.** Human approval + execution in broker app. |
| Order placement capability | **Absent from the codebase.** Not disabled — absent. |

### 2.1 Hard boundaries enforced in code, not prose

These are enforced by validation at the boundary (config loader, request validators, DB constraints), with tests that assert rejection.

| Boundary | Enforcement point | Failure behaviour |
| --- | --- | --- |
| Only NIFTY / BANKNIFTY tradeable | `quant_core/instruments` allowlist + DB `CHECK` | Reject with `UNSUPPORTED_INSTRUMENT` |
| Options buying only (`BUY` + `CE`/`PE` + `INTRADAY`) | Trade-idea validator | Reject with `UNSUPPORTED_SIDE` |
| No selling / no writing | Validator + absence of `SELL` in trade enum | Reject |
| No futures, no positional | Product-type allowlist; expiry-day/square-off rules | Reject with `UNSUPPORTED_PRODUCT` |
| No order APIs | No client methods exist; CI test asserts absence | Build failure |
| No public registration | No registration route exists; CI test asserts absence | Build failure |

**Negative capability is a tested property.** A test must fail if someone adds an order-placement method.

---

## 3. Architecture summary (FROZEN)

```
Browser (Next.js)  ──HTTPS/session cookie──►  FastAPI (apps/api)
                                                  │
                          ┌───────────────────────┼────────────────────────┐
                          ▼                       ▼                        ▼
                  PostgreSQL 16             Redis 7                 Parquet (object store)
                  (system of record          (latest state,          (raw immutable ticks,
                   for app data)              cache, streams)         snapshots, research)
                                                  ▲
                                                  │
                          workers/* (separate processes, no browser dependency)
                          market-data · news-ingestion · alert-engine · ai-agents · research
```

| ADR | Decision | Rejected alternatives | Rationale |
| --- | --- | --- | --- |
| ADR-001 | **Modular monolith** (`apps/api`) + **separate worker processes**. One deployable API image, five worker entrypoints. | Microservices; single process doing everything | One engineer must maintain it. Worker separation is required because the market-data collector must survive API restarts. |
| ADR-002 | **PostgreSQL 16** for application data; **Redis 7** for latest state/cache/pub-sub; **Parquet on S3-compatible storage** for raw ticks and research datasets. | TimescaleDB; ClickHouse; everything in Postgres | Timescale features are not yet justified by measured workload. Revisit only with evidence (see ADR-002-R). |
| ADR-003 | **DhanHQ v2** is the only broker. All Dhan code lives in `quant_core/brokers/dhan/`. No other module imports the SDK/HTTP client directly. | Direct HTTP calls from services; multiple brokers | Reversibility. Broker code is the most likely thing to need replacement. |
| ADR-004 | **Risk Guardian is deterministic code**, not an LLM agent. It can veto. No agent can override it. | LLM risk agent with veto | An LLM must never be the reason a trade is permitted. |
| ADR-005 | **Manual execution only.** The system produces *trade ideas*; the human executes. | Semi-automated order staging | Regulatory + capital preservation. See §7. |
| ADR-006 | **LangGraph** for agent orchestration, behind a thin internal interface (`AgentRuntime`). | Raw provider SDK; CrewAI; AutoGen | Provider swap and testability. If LangGraph proves to be the wrong tool, only `AgentRuntime` changes. |
| ADR-007 | **Temporal deferred.** Durable workflow need is met initially by a Postgres outbox + idempotent workers. | Temporal at launch | Operational cost for one user is not justified yet. Trigger for adopting Temporal is documented in ADR-007-R. |
| ADR-008 | **Docker Compose** on a single Linux VPS in an India region. Dev on the owner's Windows host. | Kubernetes; serverless; home-PC hosting | Cost and operational simplicity. Home PC rejected: the live feed must not depend on a laptop. |
| ADR-009 | **Monorepo**, pnpm workspace for TS, **uv** for Python, `ruff` + `mypy --strict` + `pytest`. | Separate repos; poetry; pip-tools | Single lockfile per ecosystem, fast CI. |
| ADR-010 | **Server-side sessions**, opaque token in `HttpOnly; Secure; SameSite=Lax` cookie, Argon2id password hashing. | JWT in localStorage | XSS-resistant by construction. No token to exfiltrate from JS. |
| ADR-011 | **Raw-first ingestion:** every inbound payload is persisted verbatim before parsing. Parquet is the system of record for ticks. | Parse-then-store | Reproducibility. We must be able to re-derive indicators after a bug fix. |
| ADR-012 | **Store UTC**, display IST. Exchange event time and local receive time are stored as *separate* columns and never conflated. | Store IST only; store only receive time | This is the single largest correctness risk in the system. |
| ADR-013 | **Versioned instrument master.** Identity is `(exchange, segment, security_id)` + validity window. Option contracts are never identified by string parsing alone. | Derive contract from symbol string | Expiry/strike/lot size change; symbol parsing breaks silently. |
| ADR-014 | **RBAC with 3 roles** (`owner_admin`, `trader`, `viewer`) enforced server-side on every route. Data isolation per user for capital, risk profile, journal, broker connection. | Single-user hardcoding | Cheaper to build now than retrofit. |
| ADR-015 | **Secrets never enter agent context.** Agents receive derived facts, never credentials, tokens, client IDs, or raw account data. | Pass full context to agents | Prompt leakage is a credential leak. |
| ADR-016 | **Money and prices as `NUMERIC`**, never `float`, never `int` paise. | float8; integer paise | Exactness without unit-conversion bugs. `float` is banned in financial columns by a lint rule. |
| ADR-017 | **Idempotency everywhere.** Every ingestion path and every alert path has a deterministic dedupe key. | Best-effort dedupe | Duplicate alerts and duplicate rows destroy trust in the data. |
| ADR-018 | **Data freshness gates decisions.** Stale data suppresses setup generation. Stale is *not* "last known good". | Assume last value still valid | A market-data outage must never become a trading opportunity. |

### 3.1 ADR revisit triggers

| ADR | Revisit when |
| --- | --- |
| ADR-002 | Candle queries > 500 ms p95 at 1-year scale, or storage > 50 GB, or a time-series feature is needed that Postgres cannot express |
| ADR-007 | Any workflow needs > 3 retry classes, human-in-the-loop resume after > 1 hour, or cross-worker long-running state |
| ADR-006 | Agent graph exceeds ~15 nodes, or a second provider must run concurrently |

---

## 4. ADR log format

Append-only. New entries get the next integer and today's date.

```
### ADR-0NN — <title> — <YYYY-MM-DD>
Status: proposed | accepted | superseded-by ADR-0MM
Context: <what forced a decision>
Decision: <what we will do>
Consequences: <what becomes harder>
```

---

## 5. Frozen constants

> These are **configuration defaults for paper validation**. Stored in DB (`risk_profiles`, `system_settings`), seeded by migration, editable by the owner, and audited on change.

### 5.1 Capital

| Key | Default | Meaning |
| --- | --- | --- |
| `total_capital` | `100000.00` | All available capital |
| `trading_capital` | `20000.00` | Maximum planned deployment |
| `unallocated_reserve` | `60000.00` | Deliberately undeployed |
| `contingency_buffer` | `20000.00` | Additional undeployed buffer |

**Invariant:** `unallocated_reserve + contingency_buffer + trading_capital == total_capital`. Enforced by a DB check and a service-level assertion.

### 5.2 Risk limits (paper validation defaults)

| Key | Value | Derivation |
| --- | --- | --- |
| `risk_per_trade_pct` | `0.50` | of `total_capital` |
| `risk_per_trade_amount` | `500.00` | `total_capital * pct` |
| `daily_loss_limit_pct` | `1.00` | of `total_capital` |
| `daily_loss_limit_amount` | `1000.00` | |
| `max_trades_per_day` | `2` | |
| `max_concurrent_positions` | `1` | |
| `max_planned_deployment` | `20000.00` | |
| `max_consecutive_losses` | `2` | |

### 5.3 Risk computation rules (FROZEN — these are logic, not settings)

1. **Complete-loss basis.** `risk_amount` for a position =

   ```
   quantity * entry_premium
   + slippage_assumption_amount
   + estimated_round_trip_charges
   ```

   For long options the maximum loss is the premium paid, so the premium *is* the risk — but slippage and charges must be included in the estimate. The comparison is against `risk_per_trade_amount`.

2. **No-trade rule.** If the smallest tradable lot (1 lot = `lot_size` units) does not fit within `risk_per_trade_amount` after slippage and charges, the correct outcome is **`NO_TRADE_INSUFFICIENT_RISK_BUDGET`**. The system must never increase risk to make a trade possible, and must never suggest a cheaper but illiquid contract to force a fit.

3. **Precedence.** Any single failing gate blocks the trade. Gates are evaluated in this order and the first failure is reported:
   `data_quality → market_session → daily_loss_limit → max_trades_per_day → max_concurrent_positions → max_consecutive_losses → deployment_cap → contract_liquidity → risk_budget`.

4. **Daily loss counting** includes realised P&L **plus** estimated charges and slippage, not just gross premium difference.

5. **Loss limit breach** is evaluated on every fill and on every mark. Breach halts new idea generation for the remainder of the session (state: `HALTED_DAILY_LOSS`).

6. **Consecutive losses** are counted per user per trading day; a win resets the counter; expiry square-off is not a win/loss.

7. **Risk service owns the decision.** Agents may *describe* a risk state; they may not compute a permit/deny.

### 5.4 Data freshness thresholds (FROZEN)

Evaluated against `now_utc - exchange_event_ts` **and** `now_utc - local_received_ts`; the **worse** of the two governs.

| Feed class | `FRESH` | `DELAYED` | `STALE` | `DEAD` |
| --- | --- | --- | --- | --- |
| Index tick (NIFTY/BANKNIFTY) | ≤ 3 s | ≤ 10 s | ≤ 30 s | > 30 s |
| Option chain snapshot | ≤ 15 s | ≤ 60 s | ≤ 300 s | > 300 s |
| India VIX | ≤ 30 s | ≤ 120 s | ≤ 300 s | > 300 s |
| News article | n/a | n/a | > 15 min behind publication | > 60 min behind publication |
| Clock skew (host vs trusted time) | ≤ 1 s | ≤ 2 s | > 2 s | > 5 s |

**Consequences (FROZEN):**

- `DELAYED` → UI must show an explicit aged-data badge; setup generation continues but every output is stamped `data_quality=delayed`.
- `STALE` → **setup generation suppressed.** Existing alerts continue; new ones do not fire. Any agent analysis produced is marked `data_quality=stale` and cannot be attached to a trade idea.
- `DEAD` → `CRITICAL` alert, agent analysis halted, dashboard shows a blocking banner, and a *reconnect storm* guard engages.
- Clock skew `STALE` or worse → halt trade-idea generation (timestamps cannot be trusted).
- Outside market hours, freshness gates are `N/A`, not `FRESH`. **Absence of a tick at 22:00 is not an outage.**

### 5.5 Alert cooldown and dedupe defaults (FROZEN)

| Alert class | Cooldown | Dedupe key |
| --- | --- | --- |
| Price level cross | 300 s | `px:{instrument}:{level_id}:{direction}` |
| VWAP cross | 180 s | `vwap:{instrument}:{session}` |
| Opening-range break | 900 s | `orb:{instrument}:{session}:{side}` |
| Momentum confirmed | 300 s | `mom:{instrument}:{timeframe}:{side}` |
| VIX threshold | 300 s | `vix:{bucket}` |
| Option liquidity/spread | 600 s | `opt:{security_id}:{metric}` |
| News (high priority) | 1800 s | `news:{content_hash}` |
| Data health | 120 s | `health:{feed}:{state}` |
| Risk | 60 s | `risk:{user_id}:{gate}` |

**Rules:** a cooldown suppresses *delivery*, not *detection* (the event is still recorded). Alerts have an expiry; an unfired expired alert is recorded as `expired`, not deleted. Dedupe window and cooldown are per-alert-rule and stored, not hardcoded.

### 5.6 Instrument constants

| Constant | Value |
| --- | --- |
| Tradeable indices | `NIFTY`, `BANKNIFTY` |
| Context-only index | `INDIAVIX` (never tradeable) |
| Market session | 09:15–15:30 IST, Mon–Fri, minus exchange holidays |
| Pre-open data window | 09:00–09:15 IST (display only, never a trade signal) |
| Square-off cut-off | 15:20 IST (no new ideas after 15:00 IST) |
| Timeframes computed | 1m, 3m, 5m, 15m, 1D |
| Primary analysis timeframe | 5m |
| Exchange timezone | `Asia/Kolkata` |

---

## 6. Naming, identity and type conventions (FROZEN)

### 6.1 Database

- `snake_case`; tables plural (`market_candles`); join tables `<a>_<b>`.
- Every table has: `id`, `created_at`, `updated_at` where mutable.
- **Timestamps:** all `timestamptz`, UTC. Exchange-sourced times use suffix `_exchange_ts`; local receipt uses `_received_ts`. A bare `_ts` means UTC instant, not local.
- **Money/price:** `NUMERIC(18,4)` for prices, `NUMERIC(18,2)` for amounts, `NUMERIC(9,6)` for Greeks. `float4/float8/double precision/real` are **forbidden** on these columns (checked by a migration lint).
- **Booleans** are `NOT NULL DEFAULT false` — no tri-state booleans. Unknown is a separate nullable enum or a `*_status` column.
- **Nullability encodes unknown.** A missing OI is `NULL`, never `0`. A genuine zero is `0`.

### 6.2 Identifiers

- Application rows: **UUIDv7** generated in the application (`uuid6` package), giving sortable keys without a DB extension.
- High-volume append-only event rows (`market_events`): `BIGINT GENERATED ALWAYS AS IDENTITY` for write throughput.
- Broker identity: `(exchange, segment, security_id)`. The string symbol is a *label*, never a key.

### 6.3 Python

- Python **3.12**. `mypy --strict` on `quant_core/` and `apps/api/`.
- Public modules in `quant_core` expose pure functions over explicit inputs; no hidden I/O, no globals, no `datetime.now()` inside calculation code — the clock is injected.
- Deterministic financial calculation may not import `httpx`, `redis`, or any LLM SDK. Enforced by an import-linter contract.

### 6.4 TypeScript

- `TypeScript` strict; no `any` in `apps/web/src/domain`.
- All API access through generated/typed client in `packages/api-contracts`; `fetch` calls elsewhere are rejected in review.

### 6.5 API

- Base path `/api/v1`. Breaking changes require `/api/v2`.
- Errors use one envelope:

```json
{
  "error": {
    "code": "RISK_GATE_BLOCKED",
    "message": "Human-readable, safe to display.",
    "details": {},
    "request_id": "uuid7",
    "occurred_at": "2026-12-01T04:20:00Z"
  }
}
```

- `code` is a stable enum string; clients branch on `code`, never on `message`.
- Lists are cursor-paginated (`?cursor=&limit=`, max 200). No offset pagination in v1.
- Mutating endpoints accept `Idempotency-Key`; replay returns the original result.
- Every response carries `X-Request-Id` and `X-Data-Quality` (when the response contains market data).

### 6.6 Canonical enumerations

These literal values are frozen; DB `CHECK` constraints and Python `StrEnum`s must match exactly.

```
Role                : owner_admin | trader | viewer
UserStatus          : active | suspended | invited
Instrument          : NIFTY | BANKNIFTY | INDIAVIX
OptionType          : CE | PE
Side                : BUY          (only value permitted in v1)
ProductType         : INTRADAY     (only value permitted in v1)
DataQuality         : valid | delayed | stale | unknown | invalid
FeedStatus          : connected | degraded | reconnecting | disconnected | halted
SessionPhase        : pre_open | open | closing | closed | holiday
RiskGateResult      : allowed | blocked
RiskBlockReason     : data_quality | market_session | daily_loss_limit |
                      max_trades_per_day | max_concurrent_positions |
                      max_consecutive_losses | deployment_cap | contract_liquidity |
                      risk_budget | clock_skew | manual_halt
TradeIdeaStatus     : draft | pending_review | approved_by_human | rejected_by_human |
                      executed_manually | expired | invalidated | blocked_by_risk
PaperOrderStatus    : pending | filled | rejected | cancelled
PaperPositionStatus : open | closed | expired | squared_off
AlertSeverity       : critical | high | medium | info
AlertStatus         : active | fired | suppressed | expired | resolved
DeliveryChannel     : in_app | browser | telegram | email
AgentRunStatus      : queued | running | succeeded | failed | timed_out | cancelled
AssessmentVerdict   : bullish | bearish | neutral | no_signal | insufficient_data
```

**Note** `AssessmentVerdict` deliberately has no `buy`/`sell`. An assessment expresses a market view; it does not express an order.

---

## 7. Regulatory position (FROZEN)

**As of this document's date (2026-12-01), the SEBI retail algorithmic-trading framework is already applicable** — the circular is dated 2025-02-04, the implementation extension ran to 2025-09-30, and the framework became applicable to brokers on **2026-04-01**. Earlier planning language describing this as "upcoming" is wrong and is corrected here.

Position for v1:

1. **No order placement via API.** The system produces decision support; the human executes manually through the broker's own app/site. This is the primary scope control.
2. **No signal distribution.** Outputs are for the owner and named trusted users, under their own accounts and their own capital. No selling, no public signals, no managed accounts.
3. **Open item.** Classification depends on actual functionality, not product description. Before *any* capability that places or stages orders is added, obtain a written assessment against the SEBI/exchange framework from the broker and an Indian securities-law professional. Record it as an ADR. This is a **blocking gate**, not a parallel workstream.

---

## 8. Definition of Done (applies to every phase)

A feature is Done only when **all** hold:

1. Implemented behind a validated boundary (schema at the edge).
2. Unit tests for calculation logic; integration test for the I/O path.
3. Failure path tested — not just the happy path.
4. Observable: structured log + metric + (if user-facing) UI state.
5. Data-contract impact documented in `03_DATA_DICTIONARY.md`.
6. Limitations written down. **Undocumented limitation = unfinished.**
7. No secret, token, or account identifier in logs (asserted by a log-scanning test).
8. Documented in the phase's acceptance table in `10_PHASE_1_IMPLEMENTATION_SPEC.md` or the relevant doc.

---

## 9. VERIFICATION BACKLOG — facts we do **not** know

Do not encode these as constants. Each has an owner, a check, and a blocking phase.

| # | Unknown | Why it matters | Blocks |
| --- | --- | --- | --- |
| V1 | Exact Dhan security IDs / segment codes for NIFTY, BANKNIFTY, INDIAVIX at time of writing | Wrong ID = wrong instrument, silently | Phase 2 |
| V2 | Whether the account's subscription includes live index feed + option chain + depth | Data availability | Phase 2 |
| V3 | Real rate limits per endpoint (not just documented ones) | Ingestion design, backoff | Phase 2 |
| V4 | Expired-options data coverage: granularity, fields, continuity, contract count | Entire research engine | Phase 6 |
| V5 | Whether static IP is required/enabled on the account | Auth design | Phase 2 (read-only path may not need it) |
| V6 | News source licensing: which feeds may be stored and re-displayed | Legal risk | Phase 3 |
| V7 | Actual lot sizes and current expiry calendar (weekly/monthly rules change) | Risk math | Phase 2 |
| V8 | VPS region/network latency to broker + exchange | Staleness thresholds may need adjustment | Phase 1 |
| V9 | Broker token lifecycle in practice (24 h validity, refresh, failure mode) | Reconnect/reauth design | Phase 2 |
| V10 | Whether option chain includes Greeks or they must be computed locally | Options analytics design | Phase 6 |

**Verification rule:** each item closes with a dated note in `04_DHAN_INTEGRATION.md` §Verification Log or `07_NEWS_INTELLIGENCE.md` §Verification Log, including the evidence (screenshot/doc link/observed response). A verbal confirmation is not evidence.

---

## 10. Glossary

| Term | Meaning in this system |
| --- | --- |
| **Tick / event** | A single inbound market update with source timestamp |
| **Snapshot** | A point-in-time full state of an option chain, stored immutably |
| **Candle** | OHLCV aggregate for a timeframe, derived from ticks, reproducible |
| **Raw** | Persisted exactly as received, before parsing |
| **Derived** | Recomputed from raw; never authoritative on its own |
| **Setup** | A deterministic, rule-defined market condition worth attention |
| **Trade idea** | A proposed contract + entry/stop/target + risk math, awaiting human review |
| **Assessment** | An agent's structured, evidence-cited market view |
| **Gate** | A deterministic veto condition in the risk service |
| **Stale** | Age beyond a frozen threshold; **not** "last known good" |
| **Suppress** | Deliberately not generating output because inputs are untrustworthy |
| **Halt** | A state where the system refuses further action until human reset |

---

## 11. Change log

| Version | Date | Change |
| --- | --- | --- |
| 1.0 | 2026-12-01 | Initial freeze of ADR-001…018, constants, thresholds, enums, DoD, verification backlog |
