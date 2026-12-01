# AI Agent Architecture — Quant AI

## 1. Status

- **Implemented (Phase 0):** Repository governance for autonomous engineering agents (`AGENTS.md`, `CLAUDE.md`, `.github/copilot-instructions.md`, `docs/implementation/`). **No runtime AI agent workforce is implemented in this starter phase.**
- **Planned (Phase 5):** Controlled analytical agent workflows using **LangGraph** behind a thin internal `AgentRuntime` interface.

## 2. Core AI Safety Principles

1. **Advisory Only:** AI agents synthesize market intelligence, news context, and options analytics into structured assessments (`bullish | bearish | neutral | no_signal | insufficient_data`). They **never** place orders or authorize financial execution.
2. **Zero Credential Exposure:** Agent contexts receive sanitized, derived domain facts only. Broker tokens, client IDs, session cookies, and raw credentials are architecturally excluded from prompt builders.
3. **Deterministic Risk Supremacy:** All risk limits, capital sizing, and data-freshness gates are enforced by deterministic Python code in `packages/quant-core`, never by LLM reasoning.
4. **Structured, Auditable Runs:** Every future agent invocation will record prompt version, model identifier, input snapshot hash, latency, token usage, and structured output schema in `agent_runs`.
5. **No Fabricated Facts:** When required market or news inputs are missing or stale, agents must output `insufficient_data` rather than hallucinating values.

## 3. Planned Agent Roles (Phase 5)

- **Market Context Analyst:** Summarizes index structure, volatility regime (`INDIAVIX`), and session phase.
- **News Impact Analyst:** Classifies macro/RBI/SEBI/index-constituent headlines by relevance and uncertainty.
- **Options Structure Analyst:** Explains OI concentration, IV skew, and liquidity conditions from deterministic `quant-core` outputs.
- **Briefing Synthesizer:** Produces concise pre-market and intraday intelligence briefs for the human owner.
