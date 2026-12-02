"""Technical Analyst Advisory Agent (P06-T03).

Summarizes deterministic VWAP, Opening Range, market structure, and MTF
alignment from Phase 3. Short-circuits to insufficient_data on stale/missing inputs.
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
    "You are the Quant AI Technical Analyst Advisory Agent. "
    "Summarize deterministic Phase 3 indicator snapshots without inventing prices. "
    "Return JSON with keys: verdict (bullish|bearish|neutral|no_signal|insufficient_data), "
    "confidence_band (low|medium|high|none), summary."
)


class TechnicalAnalystAgent:
    name: AgentName = AgentName.TECHNICAL_ANALYST_AGENT
    prompt_version: str = "technical-v1.0.0"

    async def run(
        self,
        *,
        instrument: str,
        sanitized_context: dict[str, Any],
        tool_registry: ToolRegistry,
        llm_client: LLMClient | None,
        model_id: str,
    ) -> tuple[list[AssessmentDraft], list[ApprovalProposalDraft], int, int]:
        indicators = await tool_registry.invoke(
            agent_name=self.name.value,
            tool_name="read_technical_indicators",
            arguments={"instrument": instrument},
        )
        raw_quality = str(indicators.get("data_quality", "unavailable")).lower()
        try:
            data_quality = AgentDataQuality(raw_quality)
        except ValueError:
            data_quality = AgentDataQuality.UNAVAILABLE

        if data_quality in (AgentDataQuality.STALE, AgentDataQuality.UNAVAILABLE) or not indicators.get(
            "has_snapshot"
        ):
            return (
                [
                    AssessmentDraft(
                        instrument=instrument,
                        verdict=AssessmentVerdict.INSUFFICIENT_DATA,
                        confidence_band=ConfidenceBand.NONE,
                        summary=(
                            f"Technical indicators for {instrument} are {data_quality.value}; "
                            "short-circuiting to insufficient_data (ADR-018)."
                        ),
                        evidence_json={
                            "data_quality": data_quality.value,
                            "has_snapshot": bool(indicators.get("has_snapshot")),
                        },
                        data_quality=data_quality,
                    )
                ],
                [],
                0,
                0,
            )

        mtf_bias = str(indicators.get("mtf_bias", "neutral")).lower()
        structure = str(indicators.get("structure_regime", "ranging")).lower()
        if mtf_bias == "bullish":
            verdict = AssessmentVerdict.BULLISH
            confidence = ConfidenceBand.HIGH if structure == "uptrend" else ConfidenceBand.MEDIUM
        elif mtf_bias == "bearish":
            verdict = AssessmentVerdict.BEARISH
            confidence = ConfidenceBand.HIGH if structure == "downtrend" else ConfidenceBand.MEDIUM
        else:
            verdict = AssessmentVerdict.NEUTRAL
            confidence = ConfidenceBand.LOW

        summary = (
            f"{instrument} technical structure is {structure} with MTF bias '{mtf_bias}'. "
            f"VWAP={indicators.get('vwap')}, EMA20={indicators.get('ema_20')}, "
            f"RSI14={indicators.get('rsi_14')}."
        )

        tok_in = 0
        tok_out = 0
        if llm_client is not None:
            user_prompt = json.dumps(
                {
                    "instrument": instrument,
                    "indicators": indicators,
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

        return (
            [
                AssessmentDraft(
                    instrument=instrument,
                    verdict=verdict,
                    confidence_band=confidence,
                    summary=summary,
                    evidence_json={
                        "mtf_bias": mtf_bias,
                        "structure_regime": structure,
                        "vwap": indicators.get("vwap"),
                        "ema_20": indicators.get("ema_20"),
                        "rsi_14": indicators.get("rsi_14"),
                    },
                    data_quality=data_quality,
                )
            ],
            [],
            tok_in,
            tok_out,
        )
