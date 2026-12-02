"""Options Analyst Advisory Agent (P06-T03).

Explains deterministic option chain OI, IV skew, and liquidity from Phase 7.
Always outputs verdict='insufficient_data' when Phase 7 data is absent or stale.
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
    "You are the Quant AI Options Analyst Advisory Agent. "
    "Summarize deterministic option chain OI, PCR, and IV skew for intraday option buying context. "
    "Never recommend selling options or placing orders. "
    "Return JSON with keys: verdict, confidence_band, summary."
)


class OptionsAnalystAgent:
    name: AgentName = AgentName.OPTIONS_ANALYST_AGENT
    prompt_version: str = "options-v1.0.0"

    async def run(
        self,
        *,
        instrument: str,
        sanitized_context: dict[str, Any],
        tool_registry: ToolRegistry,
        llm_client: LLMClient | None,
        model_id: str,
    ) -> tuple[list[AssessmentDraft], list[ApprovalProposalDraft], int, int]:
        options_data = await tool_registry.invoke(
            agent_name=self.name.value,
            tool_name="read_options_summary",
            arguments={"instrument": instrument},
        )
        raw_quality = str(options_data.get("data_quality", "unavailable")).lower()
        try:
            data_quality = AgentDataQuality(raw_quality)
        except ValueError:
            data_quality = AgentDataQuality.UNAVAILABLE

        if (
            not options_data.get("available")
            or data_quality in (AgentDataQuality.STALE, AgentDataQuality.UNAVAILABLE)
        ):
            return (
                [
                    AssessmentDraft(
                        instrument=instrument,
                        verdict=AssessmentVerdict.INSUFFICIENT_DATA,
                        confidence_band=ConfidenceBand.NONE,
                        summary=(
                            f"Option chain analytics for {instrument} are currently unavailable or "
                            "stale (awaiting Phase 7 live snapshots); returning insufficient_data."
                        ),
                        evidence_json={
                            "available": False,
                            "data_quality": data_quality.value,
                        },
                        data_quality=data_quality,
                    )
                ],
                [],
                0,
                0,
            )

        pcr_raw = options_data.get("pcr_oi")
        pcr = float(pcr_raw) if isinstance(pcr_raw, (int, float)) else None
        if pcr is not None and pcr >= 1.15:
            verdict = AssessmentVerdict.BULLISH
            confidence = ConfidenceBand.MEDIUM
        elif pcr is not None and pcr <= 0.85:
            verdict = AssessmentVerdict.BEARISH
            confidence = ConfidenceBand.MEDIUM
        else:
            verdict = AssessmentVerdict.NEUTRAL
            confidence = ConfidenceBand.LOW

        summary = (
            f"{instrument} option chain snapshot: PCR(OI)={options_data.get('pcr_oi')}, "
            f"ATM IV={options_data.get('atm_iv')}, Max Pain={options_data.get('max_pain')}."
        )

        tok_in = 0
        tok_out = 0
        if llm_client is not None:
            user_prompt = json.dumps(
                {
                    "instrument": instrument,
                    "options_summary": options_data,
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
                        "pcr_oi": options_data.get("pcr_oi"),
                        "atm_iv": options_data.get("atm_iv"),
                        "max_pain": options_data.get("max_pain"),
                    },
                    data_quality=data_quality,
                )
            ],
            [],
            tok_in,
            tok_out,
        )
