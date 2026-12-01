# PHASE 06 — AI Agent Workforce

**Phase Status:** `NOT IMPLEMENTED`  
**Target Migration(s):** `0007_ai_agent_workforce_and_approvals.py`

---

## 1. Business Objective
Deploy a controlled, auditable, strictly advisory AI Agent Workforce that synthesizes market intelligence, financial news, technical structure, options analytics, research ideas, and engineering diagnostics into structured briefings and human-approved proposals—while guaranteeing that no LLM can ever access broker credentials, bypass risk controls, or authorize financial execution.

## 2. Technical Architecture
- **Thin Internal Runtime Interface (`AgentRuntime` — ADR-006):** Backed by **LangGraph** for deterministic state-graph orchestration, isolated behind an internal protocol so the orchestrator or model provider can be swapped without touching domain logic.
- **Six Specialized Advisory Agents:**
  1. **Chief Market Analyst:** Synthesizes cross-agent outputs into pre-market and intraday briefings (`AssessmentVerdict`: `bullish | bearish | neutral | no_signal | insufficient_data`).
  2. **News Intelligence Agent:** Interprets verified news catalysts, macro releases, and uncertainty bounds.
  3. **Technical Analyst Agent:** Summarizes deterministic VWAP, Opening Range, structure, and MTF alignment from Phase 3.
  4. **Options Analyst Agent:** Explains deterministic option chain OI, IV skew, and liquidity from Phase 7 (outputs `insufficient_data` when Phase 7 data is absent or stale).
  5. **Strategy Research Agent:** Proposes testable hypotheses and parameter review notes for Phase 8 (never deploys live strategies).
  6. **Engineering Maintenance Agent:** Reads CI/test/health telemetry and drafts diagnostic summaries for Phase 10 (read-only tool scope in Phase 6).
- **Strict Tool Permissions & Secret Firewall (ADR-015):** Every agent receives a declarative read-only tool allowlist. Context builders strip credentials, tokens, client IDs, and raw account records before any prompt is assembled.
- **Human Approval Workflow:** Any actionable recommendation (e.g., research experiment proposal, alert rule suggestion, maintenance issue draft) lands in `pending_review` state and requires explicit `owner_admin` / `trader` approval.

## 3. Required Modules
- `packages/ai-runtime/` (`runtime.py`, `langgraph_adapter.py`, `tool_registry.py`, `secret_firewall.py`, `observability.py`)
- `packages/ai-runtime/src/quant_ai_runtime/agents/` (`chief_analyst.py`, `news_agent.py`, `technical_agent.py`, `options_agent.py`, `research_agent.py`, `engineering_agent.py`)
- `workers/ai-agents/` (`main.py`)
- `apps/api/src/quant_api/routers/agents.py`, `schemas/agents.py`
- `packages/api-contracts/src/agents.ts`
- `apps/web/src/app/agents/page.tsx`, `apps/web/src/components/agents/`

## 4. Database Changes
- **`agent_runs`:** `id (UUID)`, `user_id (UUID FK users.id)`, `agent_name (VARCHAR(48))`, `trigger_type (VARCHAR(24))`, `status (VARCHAR(24) CHECK IN ('queued','running','succeeded','failed','timed_out','cancelled'))`, `model_id (VARCHAR(64))`, `prompt_version (VARCHAR(32))`, `input_snapshot_hash (VARCHAR(64))`, `token_input (INTEGER NULL)`, `token_output (INTEGER NULL)`, `latency_ms (INTEGER NULL)`, `error_code (VARCHAR(64) NULL)`, `started_at (TIMESTAMPTZ)`, `completed_at (TIMESTAMPTZ NULL)`.
- **`market_assessments`:** `id (UUID)`, `agent_run_id (UUID FK agent_runs.id)`, `instrument (VARCHAR(16))`, `verdict (VARCHAR(24) CHECK IN ('bullish','bearish','neutral','no_signal','insufficient_data'))`, `confidence_band (VARCHAR(16))`, `summary (TEXT)`, `evidence_json (JSONB)`, `data_quality (VARCHAR(16))`, `created_at (TIMESTAMPTZ)`.
- **`agent_approval_requests`:** `id (UUID)`, `agent_run_id (UUID FK agent_runs.id)`, `proposal_type (VARCHAR(32))`, `payload_json (JSONB)`, `status (VARCHAR(24) CHECK IN ('pending_review','approved_by_human','rejected_by_human','expired'))`, `reviewed_by (UUID NULL FK users.id)`, `reviewed_at (TIMESTAMPTZ NULL)`, `review_note (TEXT NULL)`.

## 5. API Contracts (`/api/v1`)
- `POST /api/v1/agents/briefings/run` — Queue a bounded Chief Market Analyst briefing (`owner_admin` / `trader`).
- `GET /api/v1/agents/runs` & `GET /api/v1/agents/runs/{id}` — Inspect run status, latency, token usage, prompt version, and structured output.
- `GET /api/v1/agents/assessments` — Cursor-paginated structured `market_assessments`.
- `GET /api/v1/agents/approvals` & `POST /api/v1/agents/approvals/{id}/decision` — Human approve/reject workflow.

## 6. Frontend Screens
- **AI Research Desk (`/agents`):** Trigger bounded briefings, inspect per-agent structured assessments (with `AssessmentVerdict` badges and cited evidence), review & approve/reject proposals, and view agent observability metrics (latency, token budget, failure rate).

## 7. Background Workers
- `workers/ai-agents`: Executes queued LangGraph runs with hard wall-clock timeouts (e.g., 60s), max-step caps, OpenTelemetry spans, and structured output persistence.

## 8. External Integrations
- Owner-configured LLM API provider (e.g., Gemini API or OpenAI/Anthropic via `AgentRuntime` adapter; no paid calls without explicit owner API key configuration and daily token budget cap).

## 9. Security Considerations
- **Secret Firewall:** Automated tests prove broker tokens, DB URLs, and session secrets cannot pass through `secret_firewall.py` into prompts.
- **No Execution Tools:** Tool registry strictly forbids any order placement, broker mutation, or arbitrary shell execution tools.
- **Prompt Injection Defense:** External news text is isolated as untrusted data; outputs validated against strict Pydantic schemas (`AssessmentVerdict` has no `buy`/`sell` values).

## 10. Failure Scenarios
- **Stale or missing market data:** Agents short-circuit or output `verdict="insufficient_data"` without hallucinating prices.
- **LLM provider timeout / rate limit / invalid JSON:** Run transitions to `status='failed'` or `'timed_out'`; zero silent fallback to fabricated briefings.
- **Daily token budget exceeded:** New runs are rejected with `429 AGENT_BUDGET_EXCEEDED`.

## 11. Testing Requirements
- Deterministic mock-LLM tests for all 6 agents verifying schema compliance, `insufficient_data` behavior on stale inputs, and tool-permission enforcement.
- Security tests proving `secret_firewall.py` redacts/blocks credential patterns.
- Governance test verifying zero execution/broker-write tools exist in `tool_registry.py`.
- Approval workflow RBAC tests (`viewer` cannot approve proposals).

## 12. Acceptance Criteria
- All 6 specialized agents execute behind `AgentRuntime` with declarative tool permissions and full DB/OTel observability.
- Every actionable proposal requires explicit human approval.
- Broker credentials are provably unreachable by any agent.

## 13. Dependencies on Previous Phases
- Hard dependency on **Phase 3** (Market Intelligence), **Phase 4** (News Intelligence), and **Phase 5** (Smart Alerts).
- Soft dependency on **Phase 7** (Options Intelligence enriches Options Analyst Agent; otherwise returns `insufficient_data`).

## 14. Estimated Complexity
- **High** (10–14 engineering days).

## 15. Explicit Exclusions
- No LLM authority to approve trades, compute risk vetoes, or place orders.
- No autonomous code commits or production deployments (Phase 10 handles human-approved engineering workflows).

---

## Task Backlog

| Task ID | Title | Priority | Dependencies | Acceptance Criteria | Status |
| --- | --- | --- | --- | --- | --- |
| `P06-T01` | Alembic migration `0007` (`agent_runs`, `market_assessments`, `agent_approval_requests`) | P0 | Phase 3, Phase 4, Phase 5 | Upgrade/downgrade passes; `AssessmentVerdict` check constraint enforced | `NOT IMPLEMENTED` |
| `P06-T02` | `AgentRuntime` protocol, LangGraph adapter, `secret_firewall.py` & `tool_registry.py` | P0 | `P06-T01` | Security tests prove zero credential leakage and strict per-agent tool allowlists | `NOT IMPLEMENTED` |
| `P06-T03` | Implement News, Technical & Options Analyst advisory agents | P0 | `P06-T02` | Mock-LLM tests pass; stale/missing inputs yield `insufficient_data` | `NOT IMPLEMENTED` |
| `P06-T04` | Implement Chief Market Analyst, Strategy Research & Engineering Maintenance agents | P0 | `P06-T03` | Structured outputs validated; daily token budget & timeout caps enforced | `NOT IMPLEMENTED` |
| `P06-T05` | `workers/ai-agents` execution worker + OpenTelemetry span & token observability | P0 | `P06-T04` | Queued runs record latency, token counts, prompt version, and input hash | `NOT IMPLEMENTED` |
| `P06-T06` | Agent briefing, observability & human approval REST APIs + Zod contracts | P0 | `P06-T05` | RBAC enforced; `viewer` cannot trigger runs or approve proposals | `NOT IMPLEMENTED` |
| `P06-T07` | Frontend AI Research Desk & Approval Queue (`/agents`) | P1 | `P06-T06` | Briefing viewer, approval workflow, and observability metrics verified | `NOT IMPLEMENTED` |
