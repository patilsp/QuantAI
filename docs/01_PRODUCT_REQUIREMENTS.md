# 01 — Product Requirements

**Status:** Baseline v1.0 · **Date:** 2026-12-01
**Conforms to:** `00_CANONICAL_DECISIONS.md` (authoritative). Where this document and the canonical file disagree, the canonical file wins.

---

## 1. Product statement

**Quant AI** is a private quantitative trading intelligence platform for one owner, architected for 2–5 trusted users.

It exists to answer four questions, in this order:

1. **What is happening?** — reliable, timestamped market state for NIFTY and BANKNIFTY.
2. **Why might it be happening?** — news and macro context that plausibly explains the move.
3. **What deserves attention?** — deterministic setups, options conditions, and risk state.
4. **When should I stay out?** — data-quality and risk gates that actively refuse to produce a trade idea.

It explicitly **does not** answer "should I buy CE or PE". That decision belongs to the owner, informed by evidence the system surfaces and by what the system admits it does not know.

### 1.1 The one-sentence product test

> If a feature makes the owner more likely to trade on incomplete information, it is a defect, regardless of how useful it looks.

---

## 2. Users and roles

| Role | Who | Can | Cannot |
| --- | --- | --- | --- |
| `owner_admin` | The owner | Everything: user provisioning, risk configuration, system settings, broker connection, agent management, all data | Nothing within the product's own boundary |
| `trader` | Trusted user (2–5 total, later) | Own capital profile, own risk profile, own journal, analysis, alerts, own broker connection | See other users' journal/capital/broker connection; change system settings; provision users |
| `viewer` | Read-only guest (optional) | Market intelligence, news, options chain, shared analyses and reports | Any configuration, any personal financial data, any write operation |

### 2.2 Isolation invariants (tested)

- `owner_admin` **cannot** read another user's trade journal through normal application routes. (Admin database access is a different thing and is not an application feature.)
- A `trader`'s capital, risk limits, positions, P&L, and broker credentials belong to that user only.
- Market intelligence, news, option chain, agent market assessments, and research results **may** be shared across users.
- Broker credentials are never shared, never copied between users, and never used on behalf of another user.
- Account identifiers of one user never appear in another user's API responses (asserted by an IDOR test suite).

### 2.3 Non-users

No public registration. No subscription billing. No tenant administration. No customer onboarding. No "sign up" route exists (negative-capability test, canonical §2.1).

---

## 3. Scope

### 3.1 In scope for v1 (through Phase 7)

| Area | Included |
| --- | --- |
| Instruments | NIFTY options (CE/PE), BANKNIFTY options (CE/PE); INDIA VIX as context only |
| Style | Intraday options **buying**; square-off by 15:20 IST |
| Market intelligence | Live index state, candles 1m/3m/5m/15m/1D, VWAP, opening range, ATR, breadth where available, VIX, futures if entitled |
| News intelligence | Curated ingestion, dedupe, classification, impact assessment, verification state |
| Options intelligence | Chain, LTP, bid/ask, spread, volume, OI, ΔOI, IV, Greeks, liquidity and affordability assessment |
| Alerts | Deterministic rules, dedupe/cooldown/expiry, in-app + browser + Telegram + email |
| AI workforce | 6 agents, structured output, evidence references, cost caps |
| Risk | Deterministic capital and gate engine, trade-idea blocking, daily snapshots |
| Journal | Manual trade entry, ideas, outcomes, review |
| Research | Hypotheses, backtests on real option contract data, paper trading |
| Operations | Health, data quality, audit, backups, error tracking |

### 3.2 Out of scope (v1) — enforced, not merely documented

| Excluded | Enforcement |
| --- | --- |
| Options selling / writing | No `SELL` value in `Side` enum; validator rejects |
| Futures trading | `ProductType` allowlist excludes futures; instrument allowlist is index options |
| Positional / overnight | `ProductType = INTRADAY` only; expiry-day square-off rule |
| Commodity, currency, equity cash | Instrument allowlist |
| Automated order placement | No order client exists in the codebase |
| Portfolio management for others | No cross-user capital; no managed accounts |
| Public signals / SaaS / subscriptions | No registration route, no billing, no public API |
| Mobile app | Responsive web only |
| Multi-tenant orgs | Single-owner admin; users are individuals |
| Tick-level storage in Postgres | Ticks → Parquet (ADR-002) |

### 3.3 Permanently excluded (architectural, not phased)

- Any LLM agent computing a risk permit/deny (ADR-004).
- Any agent holding broker credentials (ADR-015).
- Any path that increases risk limits to make a trade feasible (canonical §5.3.2).

---

## 4. Functional requirements

Priority: **P0** = blocking for v1 · **P1** = required for the usable product · **P2** = valuable, may slip.

### 4.1 AUTH — identity and access

| ID | Requirement | Pri | Acceptance |
| --- | --- | --- | --- |
| AUTH-01 | Session-based login with Argon2id password hashing | P0 | Login sets `HttpOnly; Secure; SameSite=Lax` cookie; no token in response body |
| AUTH-02 | Owner-provisioned users only | P0 | No registration route exists; test asserts 404 on `/api/v1/auth/register` |
| AUTH-03 | Roles enforced server-side on every route | P0 | Unauthenticated → 401; wrong role → 403; matrix test per route |
| AUTH-04 | Session expiry (idle + absolute) and explicit logout | P0 | Idle timeout ≤ 30 min; absolute ≤ 12 h; logout invalidates server-side |
| AUTH-05 | Rate-limited login with lockout | P0 | N failures per window → temporary lockout, recorded in `audit_events` |
| AUTH-06 | Password change requires current password; sessions invalidated | P1 | All other sessions revoked on change |
| AUTH-07 | User suspension takes effect immediately | P1 | Next request from a suspended user's session → 401 |
| AUTH-08 | Audit of auth events | P1 | login success/failure/lockout/logout recorded with IP and user agent |

### 4.2 MKT — market data and intelligence

| ID | Requirement | Pri | Acceptance |
| --- | --- | --- | --- |
| MKT-01 | Continuous live collection independent of browser and API process | P0 | Collector survives API restart; verified by killing API mid-session |
| MKT-02 | NIFTY, BANKNIFTY, INDIA VIX latest state | P0 | LTP, change %, OHLC, previous close, volume — each with timestamps |
| MKT-03 | Candles 1m/3m/5m/15m/1D derived from stored ticks, reproducible | P0 | Re-deriving from raw produces identical values |
| MKT-04 | VWAP, ATR, opening range computed deterministically | P0 | Golden-file tests on fixed input series |
| MKT-05 | Every market value exposes exchange ts, receive ts, age, feed status, source, data-quality | P0 | API field presence + UI renders all six |
| MKT-06 | Freshness gating per canonical §5.4 | P0 | `STALE` suppresses new setups; UI shows blocking badge |
| MKT-07 | Raw payload persisted verbatim before parsing | P0 | Raw row exists even when parsing throws |
| MKT-08 | Gap detection for missing candles/ticks | P0 | Gap → `feed_health_events` row + health alert |
| MKT-09 | Session/phase awareness (pre-open, open, closing, closed, holiday) | P0 | Correct phase at each boundary second; no stale alert when closed |
| MKT-10 | Futures context if entitled | P2 | Degrades cleanly to "not available" (never zero) |
| MKT-11 | Market breadth / sector context | P2 | Labelled with source and latency; absence is visible |
| MKT-12 | Clock-skew detection and gating | P1 | Skew > 2 s → alert; > 5 s → trade-idea generation halted |

### 4.3 NEWS — news intelligence

| ID | Requirement | Pri | Acceptance |
| --- | --- | --- | --- |
| NEWS-01 | Ingest from verified official and licensed sources | P0 | Source registry with legal basis recorded |
| NEWS-02 | Three distinct timestamps; never conflate publication and collection | P0 | Schema enforces `published_ts` + `received_ts`; UI shows both |
| NEWS-03 | Deduplicate exact, near-duplicate and syndicated copies | P0 | Same story from 3 sources → one article, 3 source links |
| NEWS-04 | Classification into the canonical 9 categories | P0 | Every article gets exactly one primary category |
| NEWS-05 | Relevance filtering so irrelevant news is explicitly excluded | P0 | Precision measured on a labelled set (target in `07_NEWS_INTELLIGENCE.md`) |
| NEWS-06 | Verification state machine; alert gating by verification | P0 | `unverified` single-source item cannot fire a `critical` alert |
| NEWS-07 | Impact assessment as structured, schema-validated output with cited evidence | P0 | Invalid JSON is rejected and recorded as a failed run, never displayed |
| NEWS-08 | Stale news flagged, not hidden | P0 | Age badge; "breaking" label forbidden beyond threshold |
| NEWS-09 | Deterministic fallback when LLM unavailable | P1 | Output labelled as rule-derived, not AI |
| NEWS-10 | Daily briefing (pre-open / post-close) | P1 | Generated once per session, stored, delivered per schedule |

### 4.4 OPT — options intelligence

| ID | Requirement | Pri | Acceptance |
| --- | --- | --- | --- |
| OPT-01 | Option chain per instrument and expiry: strikes, CE/PE LTP, bid, ask, spread, volume, OI, ΔOI, IV, Greeks | P0 | Missing fields are `NULL` + marked unavailable, never `0` |
| OPT-02 | Contract resolution by versioned instrument master, not symbol parsing | P0 | Test: contract with changed lot size resolves correctly |
| OPT-03 | Expiry handling incl. expiry-day contract | P0 | Contract expiring today is flagged; post-expiry is rejected |
| OPT-04 | Liquidity assessment: spread %, volume, OI, depth where available | P0 | Illiquid contract cannot pass selection |
| OPT-05 | Premium affordability vs risk budget | P0 | Lot that does not fit → `NO_TRADE_INSUFFICIENT_RISK_BUDGET` |
| OPT-06 | 9-factor contract evaluation (expiry, strike distance, liquidity, spread, affordability, IV, Greeks, time to expiry, risk budget) | P1 | Ranked output with per-factor contribution visible |
| OPT-07 | Never recommend cheap-but-illiquid | P0 | Test asserts a wide-spread contract ranks below a pricier liquid one |
| OPT-08 | Chain snapshot stored immutably at intervals | P1 | Snapshots reproducible; anomaly detection on bad values |

### 4.5 ALERT — alerts and notifications

| ID | Requirement | Pri | Acceptance |
| --- | --- | --- | --- |
| ALERT-01 | Deterministic rule engine, independent of agents | P0 | Alerts fire with LLM provider fully down |
| ALERT-02 | Rule types: price level, VWAP cross, opening-range break, momentum, VIX, option liquidity, news, data health, risk | P0 | Each class tested per canonical §5.5 |
| ALERT-03 | Dedupe keys, cooldowns, expiry | P0 | Suppression ≠ deletion; expired alerts recorded as `expired` |
| ALERT-04 | Severity model critical/high/medium/info with per-severity routing | P0 | Critical never silenced by user preference without explicit audit record |
| ALERT-05 | Channels: in-app, browser, Telegram, email | P1 | Delivery attempts tracked; failures retried then recorded |
| ALERT-06 | User-scoped preferences and quiet hours | P1 | Preferences apply per user, per alert class, per channel |
| ALERT-07 | Alert history with full state transitions | P1 | `active→fired→resolved` auditable |

### 4.6 RISK — deterministic risk engine

| ID | Requirement | Pri | Acceptance |
| --- | --- | --- | --- |
| RISK-01 | Capital model: total / trading / reserve / buffer with invariant | P0 | `reserve + buffer + trading == total` enforced in DB and service |
| RISK-02 | Gate evaluation in fixed precedence with reason codes | P0 | Truth-table test of `RiskBlockReason` ordering |
| RISK-03 | Complete-loss basis incl. slippage + charges | P0 | Risk amount ≠ raw premium when charges exist |
| RISK-04 | No-trade when the minimum lot exceeds budget | P0 | Named test; never raises the budget |
| RISK-05 | Daily loss limit incl. costs; halt on breach | P0 | `HALTED_DAILY_LOSS` blocks further ideas for the session |
| RISK-06 | Max trades/day, concurrent positions, consecutive losses | P0 | Each boundary tested at limit and limit±1 |
| RISK-07 | Risk config changes audited with before/after | P0 | `audit_events` row per change |
| RISK-08 | Daily risk snapshot persisted | P1 | One row per user per trading day, immutable |
| RISK-09 | Agents cannot compute or override a permit | P0 | Import-linter contract + no agent tool exposes risk mutation |

### 4.7 IDEA — trade ideas (manual execution)

| ID | Requirement | Pri | Acceptance |
| --- | --- | --- | --- |
| IDEA-01 | System proposes a trade idea only when all gates pass | P0 | Blocked idea stored with reason, never presented as actionable |
| IDEA-02 | Idea carries contract, entry, stop, target, quantity (lots), full risk math, invalidation conditions, evidence links | P0 | Every field populated or explicitly `unknown` |
| IDEA-03 | Human review: approve, reject, or let expire | P0 | States per `TradeIdeaStatus`; transitions audited |
| IDEA-04 | Execution recorded manually after the fact | P0 | User enters fill price/time; system never places an order |
| IDEA-05 | Expiry and invalidation | P0 | Idea past 15:00 IST or with invalidated assumptions becomes `expired`/`invalidated` automatically |
| IDEA-06 | Idea never presented as a recommendation to act without review | P0 | UI requires explicit approval step; copy reviewed for directive language |

### 4.8 JOURNAL — trade journal and review

| ID | Requirement | Pri | Acceptance |
| --- | --- | --- | --- |
| JRN-01 | Record manual trades: instrument, contract, side, qty, entry, exit, times, charges, slippage | P1 | Charges configurable; total cost computed |
| JRN-02 | Link trade to originating idea (or record as off-system) | P1 | Traceability for "did we follow the system?" |
| JRN-03 | Compute realised P&L net of costs | P1 | Matches hand calculation in golden tests |
| JRN-04 | Daily and cumulative performance reporting | P1 | Win rate, expectancy, max drawdown, by setup type |
| JRN-05 | Review prompts: missed opportunities, process adherence, rule violations | P2 | Generated in post-close report |

### 4.9 AGENT — AI workforce

| ID | Requirement | Pri | Acceptance |
| --- | --- | --- | --- |
| AGT-01 | Six agents with defined responsibilities | P1 | Registry in `agent_definitions` |
| AGT-02 | Structured, schema-validated output only | P0 | Free-text-only output rejected; run marked failed |
| AGT-03 | Every claim carries data/evidence references | P0 | Output without references is invalid |
| AGT-04 | Explicit separation of supporting, contradicting evidence and missing data | P0 | Schema requires all three (possibly empty arrays, never omitted) |
| AGT-05 | Confidence = evidence quality, never probability of profit | P0 | Documentation + UI labelling; no % win-probability displays |
| AGT-06 | Per-agent tool allowlist and execution budget | P0 | Attempted disallowed tool is a recorded failure |
| AGT-07 | Cost control: caching, tiered models, scheduled summaries, hard daily cap | P0 | Cap enforced; exceeding it degrades gracefully |
| AGT-08 | Full run history retained incl. failures | P0 | Failed runs preserved with inputs hash and error |
| AGT-09 | Prompt-injection resistance | P0 | News text containing instructions cannot alter agent behaviour (test) |
| AGT-10 | No secrets or account identifiers in agent context | P0 | Serialized-prompt scan test |

### 4.10 RES — research and paper trading

| ID | Requirement | Pri | Acceptance |
| --- | --- | --- | --- |
| RES-01 | Hypotheses recorded with versioned strategy definition | P2 | Strategy version immutable once tested |
| RES-02 | Backtests use real historical option contract data, not index candles | P0 (when built) | Engine refuses to run without contract-level data |
| RES-03 | Costs and slippage modelled | P2 | Configurable; defaults documented |
| RES-04 | Out-of-sample and walk-forward validation | P2 | Report separates in-sample from OOS |
| RES-05 | Paper trading with realistic fills | P2 | Slippage/fill model documented and tested |
| RES-06 | Experiment record: strategy version, dataset version, config, assumptions, results, validation | P2 | Immutable experiment rows |

### 4.11 SYS — operations, health, audit

| ID | Requirement | Pri | Acceptance |
| --- | --- | --- | --- |
| SYS-01 | System health page: feeds, API, DB, Redis, workers, storage | P0 | Every dependency has an explicit state, not just "up" |
| SYS-02 | Data-quality report per session | P1 | Gaps, stale windows, reconcile failures listed |
| SYS-03 | Structured logs with redaction | P0 | Log-scan test asserts no tokens/credentials |
| SYS-04 | Audit trail for configuration, risk, and access changes | P0 | `audit_events` append-only |
| SYS-05 | Automated encrypted backups + tested restore | P0 | Restore drill documented with measured RTO |
| SYS-06 | Error tracking and failed-job retention | P1 | Failures never silently dropped |
| SYS-07 | Deployment record | P2 | Version + commit + timestamp in `deployments` |
| SYS-08 | Explicit "no data" and "unknown" states throughout the UI | P0 | Never render `0` or blank for missing data |

---

## 5. Non-functional requirements

| ID | Requirement | Target |
| --- | --- | --- |
| NFR-01 | Tick-to-UI latency (P50 / P95) | ≤ 1 s / ≤ 3 s |
| NFR-02 | Dashboard initial load (warm cache) | ≤ 2.5 s |
| NFR-03 | API P95 latency, read endpoints | ≤ 300 ms |
| NFR-04 | Alert detection latency from trigger event | ≤ 2 s |
| NFR-05 | Ingestion durability | No tick lost once received; persisted before ack/processing |
| NFR-06 | Uptime during market hours | ≥ 99.5% measured per session |
| NFR-07 | Availability of the *dashboard* during a feed outage | Must degrade, not fail |
| NFR-08 | Data retention | Ticks/raw in Parquet indefinitely (cost permitting); app data ≥ 2 years |
| NFR-09 | Restore point objective | ≤ 24 h for app data; ≤ 1 h for Parquet manifest |
| NFR-10 | Restore time objective | ≤ 2 h, drilled |
| NFR-11 | Accessibility | Keyboard-navigable, no colour-only status encoding, WCAG 2.1 AA for text contrast |
| NFR-12 | Browser support | Latest 2 versions of Chromium + Firefox; dark theme default, light available |
| NFR-13 | Secrets at rest | Encrypted (KMS or app-level AEAD), never in logs, never in agent context |
| NFR-14 | Test coverage floor | `quant_core/risk` and `quant_core/options` ≥ 90%; overall coverage is not a target (see `09_TESTING_STRATEGY.md`) |
| NFR-15 | Cost ceiling | Technology operating cost ≤ ₹7,000/month at launch |

---

## 6. Information architecture (navigation)

| Page | Purpose | Must show data-quality state |
| --- | --- | --- |
| **Command Center** (landing) | Session state, feed status, NIFTY/BANKNIFTY/VIX, capital & risk, chart, structure, news, AI assessment, alerts, setups, agent activity | Yes — blocking banner when stale |
| Market Watch | Index/futures detail, multi-timeframe, VWAP/OR/ATR | Yes |
| Options Chain | CE/PE, Greeks, OI, ΔOI, spread, affordability | Yes |
| News Intelligence | Feed, categories, verification state, impact assessments, event calendar | Yes (publication age) |
| AI Analysis | Agent findings, evidence, contradictions, scenario comparison | Yes (`data_quality` on every assessment) |
| Smart Alerts | Rule builder, history, delivery status | Yes |
| Trade Journal | Ideas, manual trades, outcomes, review | n/a |
| Risk Management | Capital, limits, exposure, halts, snapshots | Yes |
| Research Lab | Hypotheses, backtests, validation reports | Yes (dataset version) |
| AI Workforce | Agent definitions, runs, cost, failures | Yes |
| System Health | Feeds, dependencies, errors, storage, data-quality reports | Is the source |
| Settings | Broker, users, risk profiles, integrations, notifications | n/a |

### 6.1 Layout contract for the Command Center

Top bar: session phase · feed status · last update age · active user · notifications.
Row 1: NIFTY card · BANKNIFTY card · VIX card · capital & risk status.
Row 2: main chart · market structure and indicators · key levels.
Row 3: news intelligence · upcoming events · AI market assessment.
Row 4: active alerts · candidate setups · agent activity.

### 6.2 Design principle (non-negotiable)

The dashboard's job is to make **missing data, stale data and uncertainty visible**. It must never make incomplete information look like a confident prediction. Concretely:

- A stale value is never rendered with the same visual weight as a fresh one.
- Absent data renders as `—` with a reason, never `0`.
- An agent assessment always shows its evidence and its counter-evidence.
- A blocked idea is shown *as blocked*, with the blocking reason.

---

## 7. Notification schedule

| Window | Content | Channels |
| --- | --- | --- |
| Pre-open (≈ 08:45 IST) | Overnight news summary, global cues, event calendar, previous-session review, data-health of prior session | Telegram + email + in-app |
| Market hours | Only rule-triggered alerts at their severity; no periodic chatter | In-app + browser + Telegram (high/critical) |
| Post-close (≈ 16:00 IST) | Session recap, missed opportunities, journal review prompts, data-quality report, agent cost report | Telegram + email + in-app |

Explicit rule: **no notification for every indicator change.** A notification that does not change a decision is noise, and noise trains the user to ignore the critical ones.

---

## 8. Success measures (how we know this is working)

| Measure | Target | Why |
| --- | --- | --- |
| Stale-data incidents reaching the UI unflagged | 0 | The core safety property |
| Duplicate alerts delivered per session | 0 | Trust in the alert channel |
| Trade ideas generated on `stale` data | 0 | Canonical §5.4 |
| Ideas where risk math overstated available budget | 0 | Capital protection |
| News precision on labelled set | ≥ 0.8 | Usefulness vs noise (defined in `07_NEWS_INTELLIGENCE.md`) |
| Publication-to-alert latency (high priority news) | ≤ 5 min | Intraday relevance |
| Agent output schema-validity | ≥ 99% | Otherwise agents are unusable in aggregation |
| Agent cost per session | ≤ configured cap | Sustainability |
| Manual-to-system P&L reconciliation discrepancy | 0 paise | Journal credibility |
| Session uptime | ≥ 99.5% | The system must be there when the market moves |

**Explicitly not a success measure:** profitability of signals. v1 is validated on correctness, safety, and decision-support quality. Strategy profitability is a research question (Phase 7+), not a product acceptance criterion, and a profitable month proves nothing.

---

## 9. Constraints and dependencies

| Constraint | Impact |
| --- | --- |
| Broker API entitlements unknown (canonical V1–V5, V9, V10) | Phase 2 cannot be signed off; research design provisional |
| News licensing unknown (V6) | Some sources may be storable-but-not-displayable |
| SEBI algo framework applicable since 2026-04-01 | Manual-execution boundary is load-bearing; any order capability triggers a legal review gate |
| Single maintainer | Complexity budget is the scarcest resource; hence ADR-001, ADR-007 |
| ₹1 lakh capital | Risk budget of ₹500/trade is genuinely small; many valid contracts will not fit, and the correct output is often "no trade" |
| Windows dev host, Linux target | Divergence risk; mitigated by containers (canonical §2.3 of `11_REPOSITORY_ASSESSMENT.md`) |

---

## 10. Deferred and rejected

| Item | Disposition |
| --- | --- |
| Order placement / semi-automated staging | Rejected for v1; requires legal review (canonical §7) |
| Options selling strategies | Rejected — out of product boundary |
| Mobile native app | Deferred; responsive web |
| TimescaleDB | Deferred pending measurement (ADR-002 revisit trigger) |
| Temporal | Deferred pending trigger (ADR-007) |
| Multi-broker support | Deferred; adapter boundary preserves the option |
| Public API for third parties | Rejected — no public surface |
| Social/community features | Rejected — not a signal business |
| Backtesting on index candles as a proxy for options | **Rejected — this is the single most dangerous research shortcut** (see `02_SYSTEM_ARCHITECTURE.md` §7) |
