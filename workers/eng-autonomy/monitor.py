"""CLI entrypoint for Quant AI Engineering Autonomy maintenance checks."""

from __future__ import annotations

from pathlib import Path

from doc_drift_checker import detect_migration_doc_drift


def main() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    findings = detect_migration_doc_drift(repo_root=repo_root)
    if not findings:
        print("OK: zero migration documentation drift detected.")
        return
    for item in findings:
        print(f"DRIFT [{item.category}] {item.item}: {item.message}")


if __name__ == "__main__":
    main()
