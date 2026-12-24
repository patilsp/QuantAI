"""Structured GitHub issue generator with SHA-256 deduplication (P10-T03)."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class IssueDraft:
    dedupe_key: str
    title: str
    body: str
    labels: tuple[str, ...]


def compute_issue_dedupe_key(*, workflow_name: str, target_id: str, commit_sha: str) -> str:
    raw = (
        f"{workflow_name.strip().lower()}|{target_id.strip().lower()}|{commit_sha.strip().lower()}"
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


def build_deduplicated_issue(
    *,
    workflow_name: str,
    target_id: str,
    commit_sha: str,
    summary: str,
    affected_files: list[str],
    existing_dedupe_keys: set[str],
) -> IssueDraft | None:
    """Return an IssueDraft unless an identical dedupe_key already exists."""
    key = compute_issue_dedupe_key(
        workflow_name=workflow_name, target_id=target_id, commit_sha=commit_sha
    )
    if key in existing_dedupe_keys:
        return None

    files_md = "\n".join(f"- `{p}`" for p in affected_files) or "- None detected"
    body = (
        f"### Automated Maintenance Finding\n\n"
        f"- **Workflow:** `{workflow_name}`\n"
        f"- **Target:** `{target_id}`\n"
        f"- **Commit:** `{commit_sha}`\n"
        f"- **Dedupe Key:** `autonomy-key:{key}`\n\n"
        f"### Summary\n{summary}\n\n"
        f"### Affected Files\n{files_md}\n"
    )
    return IssueDraft(
        dedupe_key=key,
        title=f"[Autonomy] {workflow_name}: {target_id}",
        body=body,
        labels=("autonomy", "maintenance"),
    )


def issue_to_github_payload(draft: IssueDraft) -> dict[str, Any]:
    return {
        "title": draft.title,
        "body": draft.body,
        "labels": list(draft.labels),
    }
