"""Strategy Research Advisory Agent (P06-T04).

Proposes testable intraday hypotheses and parameter review notes for Phase 8.
Always routes proposals through human approval; never deploys live strategies.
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
    "You are the Quant AI Strategy Research Agent. "
    "Draft a testable intraday options-buying research hypothesis for backtesting review. "
    "Never recommend live deployment or option selling. "
    "Return JSON with keys: verdict, confidence_band, summary, hypothesis_title."
)


class StrategyResearchAgent:
    name: AgentName = AgentName.STRATEGY_RESEARCH_AGENT
    prompt_version: str = "research-v1.0.0"

    async def run(
        self,
        *,
        instrument: str,
        sanitized_context: dict[str, Any],
        tool_registry: ToolRegistry,
        llm_client: LLMClient | None,
        model_id: str,
    ) -> tuple[list[AssessmentDraft], list[ApprovalProposalDraft], int, int]:
        technical = await tool_registry.invoke(
            agent_name=self.name.value,
            tool_name="read_technical_indicators",
            arguments={"instrument": instrument},
        )
        raw_quality = str(technical.get("data_quality", "unavailable")).lower()
        try:
            data_quality = AgentDataQuality(raw_quality)
        except ValueError:
            data_quality = AgentDataQuality.UNAVAILABLE

        structure = str(technical.get("structure_regime", "ranging"))
        hypothesis_title = f"{instrument} {structure} VWAP-pullback study"
        summary = (
            f"Drafted offline research hypothesis '{hypothesis_title}' for Phase 8 backtesting "
            f"(data quality: {data_quality.value}). Pending human review before experiment queueing."
        )
        verdict = (
            AssessmentVerdict.NEUTRAL
            if technical.get("has_snapshot")
            else AssessmentVerdict.INSUFFICIENT_DATA
        )
        confidence = ConfidenceBand.LOW if technical.get("has_snapshot") else ConfidenceBand.NONE

        tok_in = 0
        tok_out = 0
        if llm_client is not None:
            user_prompt = json.dumps(
                {
                    "instrument": instrument,
                    "technical": technical,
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
                hypothesis_title = (
                    str(parsed.get("hypothesis_title", hypothesis_title)).strip()[:160]
                    or hypothesis_title
                )
            except Exception:
                pass

        proposal = ApprovalProposalDraft(
            proposal_type="research_hypothesis",
            payload_json={
                "instrument": instrument,
                "hypothesis_title": hypothesis_title,
                "scope": "backtest_only_phase_8",
                "parameters_to_test": {
                    "structure_regime": structure,
                    "vwap_filter": True,
                    "side": "BUY",
                    "product_type": "INTRADAY",
                },
            },
        )

        return (
            [
                AssessmentDraft(
                    instrument=instrument,
                    verdict=verdict,
                    confidence_band=confidence,
                    summary=summary,
                    evidence_json={"hypothesis_title": hypothesis_title, "structure": structure},
                    data_quality=data_quality,
                )
            ],
            [proposal],
            tok_in,
            tok_out,
        )
