# Engineering Automation Architecture — Quant AI

**Status:** `DESIGNED — NOT IMPLEMENTED` (Architecture & Acceptance Criteria for Phase 10+)  
**Scope:** Controlled autonomous software engineering system for the Quant AI repository.  
**Boundary:** This is a **software engineering automation system**, strictly isolated from trading intelligence, broker credentials, and live/paper execution.

---

## 1. Architectural Verdict: GitHub-Native Over Custom Orchestration

Quant AI is maintained by **one primary owner** (with 2–5 future trusted users). Building a custom multi-agent orchestration server, bespoke task queue database, or self-hosted agent control plane would create an unacceptable maintenance burden.

**Architectural Decision:** Use **GitHub-native primitives + existing coding-agent CLIs** rather than a custom orchestration platform:

| Concern | Chosen Primitive | Rejected Alternative | Rationale |
| --- | --- | --- | --- |
| **Approved Task Queue** | GitHub Issues synced with `docs/implementation/PHASE_*.md` task IDs (`P01-T01`…) + labels (`approved-for-agent`, `blocked`, `in-progress`, `mode:plan/implement/maintain`) | Custom Postgres/Redis task scheduler | Native visibility, human approval via label, audit history, and zero extra infrastructure |
| **Execution Triggers** | GitHub Actions (`workflow_dispatch`, `issues: [labeled]`, `schedule`, `workflow_run` on CI failure) | Always-on daemon polling GitHub | Ephemeral, auditable, free/low-cost, built-in concurrency locks and timeouts |
| **Coding Agent Runtime** | Existing CLI coding agents (Claude Code / OpenAI Codex / Antigravity CLI) invoked headlessly in CI | Custom LangGraph coding-agent loop | Frontier coding agents already handle repo navigation, multi-file edits, and test iteration natively |
| **Isolated Execution** | Ephemeral GitHub Actions Ubuntu runners (fresh container per job, zero production network access) | Running agents on owner's laptop or production VPS | Prevents credential leakage, filesystem contamination, and host drift |
| **Automated Verification** | Existing `.github/workflows/ci.yml` (`ruff`, `mypy --strict`, `pytest`, `alembic`, `pnpm lint/typecheck/test/build`) | Agent self-attestation | Deterministic, non-bypassable quality gates enforced by branch protection |
| **Independent Code Review** | Separate GitHub Actions job invoking a fresh, read-only Reviewer Agent (no shared conversation context with the author agent) | Author agent reviewing its own diff | Eliminates self-confirmation bias and checks governance invariants independently |
| **Human Approval & Merge** | GitHub Branch Protection (`main` requires 1 `owner_admin` approval + all CI checks green) + GitHub Environments for deploy | Auto-merge on green CI | Enforces human-in-the-loop control before any merge or production rollout |
| **Audit Logging** | GitHub Actions logs, PR timelines, commit trailers (`Agent-Task-Id`, `Agent-Mode`), and structured JSON artifacts | Unstructured local terminal logs | Immutable, searchable, zero-maintenance audit trail |

---

## 2. Evaluation of the 13 Required Capabilities

| # | Capability | Implementation Mechanism (GitHub-Native) |
| --- | --- | --- |
| 1 | **Repository understanding** | Agent reads `AGENTS.md`, `CLAUDE.md`, `docs/SYSTEM_ARCHITECTURE.md`, and searches codebase before editing. |
| 2 | **Roadmap understanding** | Parses `docs/implementation/MASTER_IMPLEMENTATION_ROADMAP.md`, `PHASE_DEPENDENCY_GRAPH.md`, and `PHASE_01`–`PHASE_10`. |
| 3 | **Incomplete-task discovery** | Scheduled/triggered script scans `docs/implementation/PHASE_*.md` for `NOT IMPLEMENTED` rows without an open GitHub Issue and drafts candidate issues (`mode:plan`). |
| 4 | **Task dependency resolution** | Dependency resolver checks `Dependencies` column + GitHub Issue states; tasks with any non-`DONE` prerequisite are tagged `blocked` and skipped. |
| 5 | **Task prioritization** | Deterministic sort: lowest unblocked Phase number → Priority (`P0` > `P1` > `P2`) → Task ID order. |
| 6 | **Implementation planning** | In `PLANNING` mode, agent inspects existing code and posts a concrete file-level plan + test plan as an Issue comment before any code is written. |
| 7 | **Code generation** | In `IMPLEMENTATION` mode, agent checks out a dedicated branch (`agent/<task-id>-<slug>`), writes minimal typed code following `AGENTS.md`. |
| 8 | **Automated testing** | Agent runs full backend & frontend test suites locally inside the ephemeral runner before pushing; CI re-runs independently on PR open. |
| 9 | **Regression detection** | Existing `test_governance.py`, `pytest`, `mypy --strict`, `alembic` upgrade/downgrade, `vitest`, and `next build` catch functional, type, schema, and safety regressions. |
| 10 | **Documentation updates** | Agent updates `docs/` ("Implemented" vs. "Planned"), `docs/DECISION_LOG.md` (if needed), and task status only after verification passes. |
| 11 | **Pull request creation** | Opens Draft/Ready PR populated with `.github/PULL_REQUEST_TEMPLATE.md` and captured verification outputs. |
| 12 | **Human approval** | Owner reviews PR + Independent Reviewer report and clicks Approve & Merge on GitHub. |
| 13 | **Engineering progress reporting** | Weekly/per-merge GitHub Actions summary updates roadmap progress metrics (tasks `DONE` vs. `NOT IMPLEMENTED`, open blockers, CI health) as a pinned issue or artifact. |

---

## 3. Execution Modes

| Mode | Trigger | Allowed Write Scope | Output Artifact |
| --- | --- | --- | --- |
| **1. `PLANNING`** | `workflow_dispatch` or Issue labeled `mode:plan` | **Read-only** on code; writes Issue comments / candidate Issue drafts only | Dependency-checked implementation plan, affected files, edge cases, and test plan |
| **2. `IMPLEMENTATION`** | Issue labeled `approved-for-agent` + `mode:implement` (and unblocked) | Dedicated feature branch `agent/<task-id>-*` only | Verified commits + Pull Request + Independent Review comment |
| **3. `MAINTENANCE`** | Nightly `schedule` or `workflow_run` (CI failure) or Issue labeled `mode:maintain` | Diagnostic Issues or Draft PRs on `autonomy/maint-*` branches | Root-cause failure diagnosis, dependency audit reports, doc-drift Draft PRs |

---

## 4. Hard Safety Architecture

1. **Credential Air-Gap:** GitHub Actions workflows for engineering agents are configured in a separate environment that **does not mount** `DHAN_CLIENT_ID`, `DHAN_ACCESS_TOKEN`, `QUANT_SESSION_SECRET`, production `DATABASE_URL`, or VPS SSH keys.
2. **Non-Bypassable Branch Protection:** `main` prohibits direct pushes, force pushes, and self-merges. The agent's GitHub App / PAT lacks admin bypass permissions.
3. **Locked Financial & Governance Paths:** A CI path-guard check blocks any agent PR that modifies `packages/quant-core/src/quant_core/risk/`, `apps/api/tests/test_governance.py`, `.github/workflows/`, or `docs/00_CANONICAL_DECISIONS.md` unless the owner explicitly applies a `owner-override:sensitive-path` label.
4. **Anti-Fabrication Gate:** Agent PRs must pass CI on the PR head SHA; agents cannot skip tests (`--no-verify`, `@pytest.mark.skip` on existing tests) or mark tasks `DONE` in `docs/implementation/` before merge (roadmap status updates happen via post-merge automation or in the PR gated by human review).
5. **Blast-Radius & Cost Caps:** Hard concurrency limit (`1` active implementation run at a time), max runtime (`30 min`), max daily PR cap (`3 PRs/day`), and max LLM API spend cap per run.

---

## 5. Acceptance Criteria (Before Enabling Autonomy in Phase 10)

- [ ] **AC-01 (Air-Gap):** Ephemeral runner environment dump confirms zero broker, database, or production secrets exist in agent `env`.
- [ ] **AC-02 (Dependency Enforcement):** Attempting to trigger `IMPLEMENTATION` on a task with an incomplete prerequisite aborts with status `BLOCKED_DEPENDENCY` and creates zero commits.
- [ ] **AC-03 (Self-Merge Prevention):** Attempting `gh pr merge` using the agent token fails with HTTP `403` / branch protection rejection.
- [ ] **AC-04 (Locked Path Protection):** An agent PR modifying `test_governance.py` or risk limits fails the CI sensitive-path guard without explicit owner label.
- [ ] **AC-05 (Independent Review):** Every agent PR receives an automated review from a separate read-only reviewer job before human review is requested.
- [ ] **AC-06 (No Bypass):** Intentionally injecting a failing test causes the agent job to abort PR promotion and report the failure cleanly.
- [ ] **AC-07 (Mode Isolation):** Running in `PLANNING` mode cannot push branches or open PRs (verified by token/workflow permissions).
