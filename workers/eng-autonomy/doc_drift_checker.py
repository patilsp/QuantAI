"""Automated documentation drift checker (P10-T02).

Compares implemented Alembic migration files against docs/DATABASE_DESIGN.md
and returns structured drift findings.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class DriftFinding:
    category: str
    item: str
    message: str


def detect_migration_doc_drift(*, repo_root: Path) -> list[DriftFinding]:
    """Verify every Alembic migration file is documented in docs/DATABASE_DESIGN.md."""
    versions_dir = repo_root / "apps" / "api" / "alembic" / "versions"
    db_doc = repo_root / "docs" / "DATABASE_DESIGN.md"

    if not versions_dir.exists() or not db_doc.exists():
        return [
            DriftFinding(
                category="missing_artifact",
                item="DATABASE_DESIGN.md",
                message="Alembic versions directory or docs/DATABASE_DESIGN.md is missing.",
            )
        ]

    doc_text = db_doc.read_text(encoding="utf-8")
    findings: list[DriftFinding] = []

    for py_file in sorted(versions_dir.glob("*.py")):
        if py_file.name.startswith("__"):
            continue
        if py_file.name not in doc_text:
            findings.append(
                DriftFinding(
                    category="undocumented_migration",
                    item=py_file.name,
                    message=(
                        f"Migration '{py_file.name}' is not documented in docs/DATABASE_DESIGN.md."
                    ),
                )
            )
    return findings
