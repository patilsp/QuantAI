"""Dependency & vulnerability audit parser (P10-T03)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class VulnerabilityFinding:
    ecosystem: str
    package: str
    advisory_id: str
    severity: str


def parse_pip_audit_json(payload: list[dict[str, Any]]) -> list[VulnerabilityFinding]:
    findings: list[VulnerabilityFinding] = []
    for pkg in payload:
        name = str(pkg.get("name", "unknown"))
        for vuln in pkg.get("vulns", []) or []:
            findings.append(
                VulnerabilityFinding(
                    ecosystem="pypi",
                    package=name,
                    advisory_id=str(vuln.get("id", "UNKNOWN")),
                    severity=str(vuln.get("severity", "unknown")).lower(),
                )
            )
    return findings
