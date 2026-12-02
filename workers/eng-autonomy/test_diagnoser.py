"""Automated CI test-failure log diagnoser (P10-T04)."""

from __future__ import annotations

import re
from dataclasses import dataclass

_PYTEST_FAIL_RE = re.compile(r"FAILED\s+([^\s]+)")
_MYPY_ERR_RE = re.compile(r"([^\s:]+\.py):(\d+):\s+error:\s+(.+)")


@dataclass(frozen=True, slots=True)
class FailureDiagnosis:
    tool: str
    failing_targets: tuple[str, ...]
    root_cause_summary: str


def diagnose_test_failure_log(log_text: str) -> FailureDiagnosis:
    """Extract failing pytest/mypy targets and produce a structured root-cause summary."""
    pytest_hits = _PYTEST_FAIL_RE.findall(log_text)
    if pytest_hits:
        unique = tuple(dict.fromkeys(pytest_hits))
        return FailureDiagnosis(
            tool="pytest",
            failing_targets=unique,
            root_cause_summary=(
                f"Detected {len(unique)} failing pytest node(s): {', '.join(unique[:5])}."
            ),
        )

    mypy_hits = _MYPY_ERR_RE.findall(log_text)
    if mypy_hits:
        targets = tuple(f"{f}:{line}" for f, line, _ in mypy_hits[:10])
        return FailureDiagnosis(
            tool="mypy",
            failing_targets=targets,
            root_cause_summary=f"Detected {len(mypy_hits)} strict mypy type error(s).",
        )

    return FailureDiagnosis(
        tool="unknown",
        failing_targets=(),
        root_cause_summary="CI failure detected; manual log inspection required.",
    )
