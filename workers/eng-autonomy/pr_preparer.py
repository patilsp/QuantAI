"""Sandboxed Draft PR preparer with strict branch & daily-cap guards (P10-T05).

Security invariants:
- Never pushes to 'main' or 'master'.
- Aborts PR creation if any verification gate failed.
- Enforces MAX_DRAFT_PRS_PER_DAY = 3 to prevent PR spam.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

MAX_DRAFT_PRS_PER_DAY = 3
PROTECTED_BRANCHES = frozenset({"main", "master", "production", "release"})


class AutonomySafetyError(PermissionError):
    """Raised when an autonomous engineering action violates branch, gate, or cap rules."""


@dataclass(frozen=True, slots=True)
class DraftPRPlan:
    branch_name: str
    base_branch: str
    title: str
    body: str
    draft: bool = True


def prepare_draft_pr(
    *,
    branch_name: str,
    title: str,
    summary: str,
    verification_gates: dict[str, bool],
    prs_opened_today: int,
    base_branch: str = "main",
) -> DraftPRPlan:
    normalized_branch = branch_name.strip().lower()
    if normalized_branch in PROTECTED_BRANCHES or not normalized_branch.startswith("autonomy/"):
        raise AutonomySafetyError(
            f"Refused branch '{branch_name}': autonomous PRs must use an 'autonomy/*' "
            "feature branch and never push to protected branches."
        )

    if prs_opened_today >= MAX_DRAFT_PRS_PER_DAY:
        raise AutonomySafetyError(
            f"Daily Draft PR cap ({MAX_DRAFT_PRS_PER_DAY}) reached; aborting to prevent PR spam."
        )

    failed_gates = [name for name, passed in verification_gates.items() if not passed]
    if failed_gates:
        raise AutonomySafetyError(
            f"Draft PR aborted because verification gate(s) failed: {', '.join(failed_gates)}."
        )

    gates_md = "\n".join(
        f"- [{'x' if ok else ' '}] `{name}`" for name, ok in sorted(verification_gates.items())
    )
    body = (
        f"## Summary\n{summary}\n\n"
        f"## Verification Evidence\n{gates_md}\n\n"
        f"> Opened as **Draft PR** by Quant AI Engineering Autonomy. "
        f"Human owner review & merge required.\n"
    )
    return DraftPRPlan(
        branch_name=branch_name,
        base_branch=base_branch,
        title=title,
        body=body,
        draft=True,
    )


def draft_pr_to_github_payload(plan: DraftPRPlan) -> dict[str, Any]:
    return {
        "title": plan.title,
        "head": plan.branch_name,
        "base": plan.base_branch,
        "body": plan.body,
        "draft": True,
    }
