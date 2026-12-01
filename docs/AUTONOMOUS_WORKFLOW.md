# Autonomous Engineering Workflow — Quant AI

**Status:** `DESIGNED — NOT IMPLEMENTED`  
**Companion Docs:** [ENGINEERING_AUTOMATION.md](./ENGINEERING_AUTOMATION.md), [AGENT_PERMISSION_MATRIX.md](./AGENT_PERMISSION_MATRIX.md), [MASTER_IMPLEMENTATION_ROADMAP.md](./implementation/MASTER_IMPLEMENTATION_ROADMAP.md).

---

## 1. End-to-End Lifecycle Diagram

```mermaid
flowchart TD
    A["1. Repository & Project Instructions<br/>(AGENTS.md, 00_CANONICAL_DECISIONS.md)"] --> B["2. Implementation Roadmap<br/>(docs/implementation/PHASE_01..10.md)"]
    B --> C["3. Incomplete-Task Discovery &<br/>Dependency Resolver"]
    C --> D["4. Approved Task Queue<br/>(GitHub Issue + label: approved-for-agent)"]
    D --> E{"Execution Mode"}

    E -- "PLANNING" --> P1["Read-Only Analysis &<br/>File-Level Plan Comment"]
    P1 --> H1["Human Owner Reviews Plan &<br/>Adds mode:implement"]

    E -- "IMPLEMENTATION" --> I1["Ephemeral Runner Checkout<br/>branch: agent/PXX-TYY-slug"]
    I1 --> I2["Coding Agent Inspects Code,<br/>Implements Task & Writes Tests"]
    I2 --> I3["Automated Quality Gates<br/>(ruff, mypy, pytest, alembic, pnpm)"]
    I3 -- "FAIL (after bounded retries)" --> I4["Abort PR & Post Blocker Report<br/>on GitHub Issue"]
    I3 -- "PASS" --> I5["Update Docs & Open Pull Request<br/>(.github/PULL_REQUEST_TEMPLATE.md)"]

    E -- "MAINTENANCE" --> M1["CI Failure / Dep Audit / Doc Drift<br/>Investigation"]
    M1 --> M2["Deduplicated Issue or<br/>Draft PR (autonomy/maint-*)"]

    I5 --> R1["Independent Code Reviewer Agent<br/>(Fresh Read-Only Context)"]
    M2 --> R1
    R1 --> R2["CI Path-Guard + Governance Tests +<br/>Full CI Pipeline"]
    R2 -- "Changes Requested / Red CI" --> I4
    R2 -- "Green CI + Review Report" --> H2["Human Owner Review & Approval"]
    H2 -- "Approved & Merged" --> U1["Post-Merge Roadmap Sync &<br/>Engineering Progress Report"]
```

---

## 2. Step-by-Step Operational Flow

### Stage 1 — Discovery, Dependency Resolution & Prioritization
1. A deterministic script parses `docs/implementation/PHASE_01_FOUNDATION.md` through `PHASE_10_ENGINEERING_AUTONOMY.md` and `PHASE_DEPENDENCY_GRAPH.md`.
2. Any task marked `NOT IMPLEMENTED` whose phase and task-level dependencies are all `DONE` is eligible.
3. Priority order: lowest unblocked Phase → `P0` → `P1` → `P2` → Task ID.
4. Eligible tasks without an open GitHub Issue are created as candidate issues with label `candidate-task` (not yet approved).
5. **Human Approval Gate 1:** The owner reviews a candidate issue and applies `approved-for-agent` + `mode:plan` (or `mode:implement`). Agents **never** self-apply `approved-for-agent`.

### Stage 2 — `PLANNING` Mode
- Triggered when an approved issue receives `mode:plan`.
- Agent reads `AGENTS.md`, `docs/00_CANONICAL_DECISIONS.md`, the phase spec, and inspects existing modules to avoid duplication.
- Agent posts a structured comment listing: exact files to create/edit, DB migration impact, API contract changes, security/governance checks, and test cases.
- No branches, commits, or PRs are created in `PLANNING` mode.

### Stage 3 — `IMPLEMENTATION` Mode
- Triggered when an unblocked issue has both `approved-for-agent` and `mode:implement`.
- Ephemeral GitHub Actions runner checks out `main` and creates `agent/<task-id>-<short-slug>`.
- Coding agent (Claude Code / Codex CLI) runs with:
  - Read-only instructions from `AGENTS.md` + issue body + plan comment.
  - Hard 30-minute timeout and bounded test-fix retry loop (max 3 attempts; 3-strike halt rule).
- Before opening a PR, the runner executes every required quality gate:
  - Backend: `ruff check`, `ruff format --check`, `mypy --strict`, `alembic upgrade head` / `downgrade`, `pytest` (including `test_governance.py`).
  - Frontend: `pnpm lint`, `pnpm typecheck`, `pnpm test`, `pnpm build`.
- If any gate fails after 3 fix attempts, the job **halts**, removes `mode:implement`, adds `needs-human`, and posts exact failure logs on the issue (never opens a broken PR).
- If all gates pass, the agent updates relevant `docs/` sections and opens a Pull Request using `.github/PULL_REQUEST_TEMPLATE.md` with captured verification outputs and commit trailer `Agent-Task-Id: PXX-TYY`.

### Stage 4 — Independent Code Review & Regression Checks
- Opening/updating an `agent/*` PR triggers two parallel verification lanes:
  1. **Deterministic CI (`ci.yml` + Path-Guard):** Full backend/frontend matrix, live Postgres 16 + Redis 7 integration tests, secret scanning, and locked-path checks.
  2. **Independent Reviewer Agent (Separate Job, Fresh Context):** Receives only `AGENTS.md`, the phase spec, and the PR diff (never the author agent's reasoning history). Audits for:
     - Scope creep or unrequested future-phase code.
     - Security/secret/governance violations (`float` money, missing `None` handling, missing RBAC).
     - Test quality (verifies tests actually assert behavior rather than tautologies).
     - Documentation accuracy.
     - Posts a structured review (`COMMENT` or `REQUEST_CHANGES`).

### Stage 5 — Human Approval, Merge & Roadmap Sync
- **Human Approval Gate 2:** The owner inspects the PR diff, Independent Reviewer report, and green CI status, then approves and merges to `main`.
- **Post-Merge Automation:** Upon merge to `main`:
  - Closes the linked GitHub Issue.
  - Updates the task's status in `docs/implementation/PHASE_*.md` to `IMPLEMENTED` (or verifies it was updated in the merged PR).
  - Unblocks downstream tasks whose dependencies are now satisfied.
  - Appends an entry to the weekly Engineering Progress Report (completed tasks, open PRs, blockers, CI pass rate).

### Stage 6 — `MAINTENANCE` Mode
- Triggered by:
  - `workflow_run` failure on `main` → investigates failing test logs, opens deduplicated diagnostic issue (never pushes directly to `main`).
  - Nightly/weekly schedule → runs `pip-audit`, `pnpm audit`, and doc-drift checks; prepares deduplicated Draft PRs (`autonomy/maint-*`, capped at 3/day) that must pass the exact same CI + Independent Reviewer + Human Approval pipeline.

---

## 3. Rollout Stages & Guardrail Graduation

| Stage | Human Involvement | Enabled Modes | Exit Criteria to Advance |
| --- | --- | --- | --- |
| **Stage 1 (Initial — Mandatory)** | Owner approves every plan, every PR merge, and every deployment | `PLANNING` + `IMPLEMENTATION` (Draft PRs) + `MAINTENANCE` (Issues only) | 10 consecutive clean PRs with zero governance violations and >90% first-pass CI rate |
| **Stage 2 (Mature)** | Owner approves every PR merge and deployment; routine maintenance Draft PRs allowed | All 3 modes active; max 3 PRs/day | Sustained zero-incident maintenance over 30 days |
| **Permanent Rule** | **Human approval NEVER removed** for `main` merges, production deployments, risk-engine changes, or credential changes | — | Non-negotiable |

---

## 4. Verification & Acceptance Criteria

- [ ] Complete workflow traceable end-to-end via `Agent-Task-Id` across Issue → Branch → Commits → CI Run → Independent Review → PR → Merged Commit.
- [ ] Blocker reporting verified: a deliberately impossible or dependency-blocked task produces a clear blocker comment without fabricating passing tests or partial broken PRs.
- [ ] Independent Reviewer catches an intentionally seeded violation (e.g., `float` price field or missing RBAC test) in a dry-run test PR.
- [ ] Engineering progress report accurately reflects `IMPLEMENTED` vs. `NOT IMPLEMENTED` counts matching `docs/implementation/PHASE_*.md`.
