# Agent Permission Matrix — Quant AI

**Status:** `DESIGNED — NOT IMPLEMENTED`  
**Enforcement Layer:** GitHub App / Fine-Grained Token scopes, GitHub Actions `permissions:` blocks, GitHub Branch Protection, CI path-guards, and Ephemeral Runner secret isolation.

---

## 1. Role-by-Role Permission Matrix

| Capability / Resource | Planning Agent (`PLANNING`) | Implementation Agent (`IMPLEMENTATION`) | Independent Reviewer Agent | Maintenance Agent (`MAINTENANCE`) | CI Test Runner | Human Owner (`owner_admin`) |
| --- | --- | --- | --- | --- | --- | --- |
| **Read repository & docs** | Allow | Allow | Allow | Allow | Allow | Allow |
| **Push to feature branch (`agent/*`, `autonomy/*`)** | **DENY** | Allow | **DENY** | Allow (Draft PRs only) | **DENY** | Allow |
| **Push / force-push to `main`** | **DENY** | **DENY** | **DENY** | **DENY** | **DENY** | Protected (PR only) |
| **Open Pull Request** | **DENY** | Allow (Draft/Ready) | **DENY** | Allow (Draft only) | **DENY** | Allow |
| **Post PR Review / Comments** | Allow (Issues only) | Allow (PR body/summary) | Allow (`COMMENT` / `REQUEST_CHANGES`) | Allow (Issues/Draft PR) | Allow (Status checks) | Allow (`APPROVE`) |
| **Approve or Merge Pull Request** | **DENY** | **DENY** | **DENY** | **DENY** | **DENY** | **ALLOW (Exclusive)** |
| **Create / Comment on GitHub Issues** | Allow | Allow (Blocker reports) | **DENY** | Allow (Deduplicated) | **DENY** | Allow |
| **Add `approved-for-agent` label** | **DENY** | **DENY** | **DENY** | **DENY** | **DENY** | **ALLOW (Exclusive)** |
| **Run unit / integration tests in ephemeral CI** | Read-only check | Allow | Read-only check | Allow | Allow | Allow |
| **Access LLM Coding API Key (budget-capped)** | Allow | Allow | Allow | Allow | **DENY** | Allow |
| **Access DhanHQ Broker Credentials** | **NEVER** | **NEVER** | **NEVER** | **NEVER** | **NEVER** | Vault / Prod only |
| **Access Production DB / Redis / VPS SSH** | **NEVER** | **NEVER** | **NEVER** | **NEVER** | **NEVER** | **ALLOW (Exclusive)** |
| **Modify GitHub Secrets / Env Vars** | **NEVER** | **NEVER** | **NEVER** | **NEVER** | **NEVER** | **ALLOW (Exclusive)** |
| **Deploy to Staging / Production** | **NEVER** | **NEVER** | **NEVER** | **NEVER** | **NEVER** | **ALLOW (Manual Gate)** |

---

## 2. File-Path Write-Scope Guardrails (Enforced in CI)

Even on an allowed feature branch (`agent/*` or `autonomy/*`), a deterministic CI path-guard validates `git diff --name-only origin/main...HEAD`:

| Path Pattern | Implementation Agent | Maintenance Agent | Escalation Rule |
| --- | --- | --- | --- |
| `apps/api/src/**`, `apps/web/src/**`, `packages/**` (excluding locked paths) | Allow (scoped to approved task) | Allow (bugfix/dep bump Draft PR) | Standard PR + Independent Review + Owner Approval |
| `apps/api/tests/**`, `apps/web/src/__tests__/**` (excluding `test_governance.py`) | Allow (additive/fix; no deleting/skipping existing tests) | Allow | CI checks test count does not regress |
| `docs/**` (excluding `00_CANONICAL_DECISIONS.md`) | Allow | Allow | Must keep Implemented vs. Planned accurate |
| `packages/quant-core/src/quant_core/risk/**` | **LOCKED** | **LOCKED** | Fails CI unless Owner adds `owner-override:risk-code` label |
| `apps/api/tests/test_governance.py` | **LOCKED** | **LOCKED** | Fails CI unless Owner adds `owner-override:governance` label |
| `docs/00_CANONICAL_DECISIONS.md` | **LOCKED** | **LOCKED** | Frozen decisions — Owner-only edits |
| `.github/workflows/**`, `.github/CODEOWNERS` | **LOCKED** | **LOCKED** | Fails CI unless Owner adds `owner-override:ci-config` label |
| `.env`, `secrets/**`, `*.pem`, `*.key` | **PERMANENTLY BLOCKED** | **PERMANENTLY BLOCKED** | Secret scanner fails build immediately |

---

## 3. GitHub Actions Minimal Token Permissions

- **Planning Workflow:** `contents: read`, `issues: write`, `pull-requests: none`.
- **Implementation Workflow:** `contents: write` (branch-only via GitHub App), `pull-requests: write`, `issues: write`, `deployments: none`.
- **Independent Reviewer Workflow:** `contents: read`, `pull-requests: write` (comment/request-changes only; cannot approve).
- **Maintenance Workflow:** `contents: write` (Draft PRs on `autonomy/*`), `issues: write`, `pull-requests: write`, `security-events: read`.

---

## 4. Non-Negotiable Prohibitions (Zero Exceptions)

No engineering agent in any mode may ever:
1. Read, print, or transmit broker trading credentials (`DHAN_*`).
2. Introduce order-placement routes, broker order methods, or `SELL` option-writing enums.
3. Modify financial risk limits (`max_daily_loss`, `deployment_cap`, `RiskGuardian` vetoes) without explicit owner override.
4. Deploy directly to production or run migrations against a production database.
5. Merge its own pull request or approve its own code.
6. Delete or mutate production data.
7. Modify repository/environment secrets.
8. Bypass, silence, or delete failing tests (`--no-verify`, removing assertions).
9. Mark unimplemented roadmap tasks as `IMPLEMENTED` / `DONE` without verified passing tests.
