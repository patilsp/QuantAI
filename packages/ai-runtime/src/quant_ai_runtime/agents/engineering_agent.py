"""Engineering Maintenance Advisory Agent (P06-T04).

Reads read-only health/feed/CI telemetry and drafts diagnostic summaries for
human review. Never mutates code, commits, or deploys.
"""

from __future__ import annotations

import json
from typing import Any

from quant_ai_runtime.runtime import (
    AgentDataQuality,
    AgentName,
    ApprovalProposalDraft,
    AssessmentDraft,
    AssessmentVerdict,
    ConfidenceBand,
    LLMClient,
)
from quant_ai_runtime.secret_firewall import assert_clean_prompt
from quant_ai_runtime.tool_registry import ToolRegistry

_SYSTEM_PROMPT = (
    "You are the Quant AI Engineering Maintenance Agent (read-only). "
    "Review system health telemetry and summarize any operational anomalies for human engineers. "
    "Return JSON with keys: verdict (neutral|no_signal|insufficient_data), confidence_band, summary."
)


class EngineeringMaintenanceAgent:
    name: AgentName = AgentName.ENGINEERING_MAINTENANCE_AGENT
    prompt_version: str = "engineering-v1.0.0"

    async def run(
        self,
        *,
        instrument: str,
        sanitized_context: dict[str, Any],
        tool_registry: ToolRegistry,
        llm_client: LLMClient | None,
        model_id: str,
    ) -> tuple[list[AssessmentDraft], list[ApprovalProposalDraft], int, int]:
        health = await tool_registry.invoke(
            agent_name=self.name.value,
            tool_name="read_system_health",
            arguments={},
        )
        feed_status = str(health.get("feed_status", "unknown")).lower()
        degraded = feed_status not in ("healthy", "connected", "fresh")

        summary = (
            f"System telemetry review: feed_status={feed_status}, "
            f"db_status={health.get('db_status', 'unknown')}, "
            f"redis_status={health.get('redis_status', 'unknown')}."
        )
        verdict = AssessmentVerdict.NO_SIGNAL if degraded else AssessmentVerdict.NEUTRAL
        confidence = ConfidenceBand.MEDIUM if health else ConfidenceBand.NONE
        data_quality = AgentDataQuality.FRESH if health else AgentDataQuality.UNAVAILABLE

        tok_in = 0
        tok_out = 0
        if llm_client is not None:
            user_prompt = json.dumps(
                {
                    "health": health,
                    "context": sanitized_context.get("session_state", "unknown"),
                },
                default=str,
            )
            assert_clean_prompt(user_prompt)
            completion = await llm_client.complete(
                system_prompt=_SYSTEM_PROMPT,
                user_prompt=user_prompt,
                model_id=model_id,
            )
            tok_in = completion.token_input
            tok_out = completion.token_output
            try:
                parsed = json.loads(completion.text)
                verdict = AssessmentVerdict(str(parsed.get("verdict", verdict.value)))
                confidence = ConfidenceBand(
                    str(parsed.get("confidence_band", confidence.value))
                )
                summary = str(parsed.get("summary", summary)).strip()[:1800] or summary
            except Exception:
                pass

        proposals: list[ApprovalProposalDraft] = []
        if degraded:
            proposals.append(
                ApprovalProposalDraft(
                    proposal_type="maintenance_diagnostic",
                    payload_json={
                        "component": "market_feed",
                        "feed_status": feed_status,
                        "recommended_action": "Inspect DhanHQ feed connection and token expiry.",
                    },
                )
            )

        return (
            [
                AssessmentDraft(
                    instrument=instrument,
                    verdict=verdict,
                    confidence_band=confidence,
                    summary=summary,
                    evidence_json=dict(health),
                    data_quality=data_quality,
                )
            ],
            proposals,
            tok_in,
            tok_out,
        )
