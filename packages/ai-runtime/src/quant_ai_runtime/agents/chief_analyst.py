"""Chief Market Analyst Advisory Agent (P06-T04).

Synthesizes technical structure, verified news catalysts, and options context
into a bounded pre-market/intraday briefing without ever fabricating prices.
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
    "You are the Chief Market Analyst for Quant AI. "
    "Synthesize deterministic technical, news, and options inputs into a concise advisory briefing."
    " "
    "Never issue buy/sell commands or fabricate missing prices. "
    "Return JSON with keys: verdict (bullish|bearish|neutral|no_signal|insufficient_data), "
    "confidence_band (low|medium|high|none), summary."
)


class ChiefMarketAnalystAgent:
    name: AgentName = AgentName.CHIEF_MARKET_ANALYST
    prompt_version: str = "chief-v1.0.0"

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
        news = await tool_registry.invoke(
            agent_name=self.name.value,
            tool_name="read_news_digest",
            arguments={"instrument": instrument},
        )
        options_data = await tool_registry.invoke(
            agent_name=self.name.value,
            tool_name="read_options_summary",
            arguments={"instrument": instrument},
        )

        raw_quality = str(technical.get("data_quality", "unavailable")).lower()
        try:
            data_quality = AgentDataQuality(raw_quality)
        except ValueError:
            data_quality = AgentDataQuality.UNAVAILABLE

        news_items = news.get("items", [])
        news_count = len(news_items) if isinstance(news_items, list) else 0
        has_tech = bool(technical.get("has_snapshot")) and data_quality in (
            AgentDataQuality.FRESH,
            AgentDataQuality.DELAYED,
        )

        if not has_tech and news_count == 0:
            return (
                [
                    AssessmentDraft(
                        instrument=instrument,
                        verdict=AssessmentVerdict.INSUFFICIENT_DATA,
                        confidence_band=ConfidenceBand.NONE,
                        summary=(
                            f"Chief Market Analyst briefing for {instrument}: both technical "
                            "snapshots and verified news catalysts are unavailable or stale."
                        ),
                        evidence_json={
                            "technical_available": False,
                            "news_count": 0,
                            "options_available": bool(options_data.get("available")),
                        },
                        data_quality=data_quality,
                    )
                ],
                [],
                0,
                0,
            )

        mtf_bias = str(technical.get("mtf_bias", "neutral")).lower() if has_tech else "neutral"
        if has_tech and mtf_bias == "bullish":
            verdict = AssessmentVerdict.BULLISH
            confidence = ConfidenceBand.MEDIUM
        elif has_tech and mtf_bias == "bearish":
            verdict = AssessmentVerdict.BEARISH
            confidence = ConfidenceBand.MEDIUM
        elif has_tech:
            verdict = AssessmentVerdict.NEUTRAL
            confidence = ConfidenceBand.LOW
        else:
            verdict = AssessmentVerdict.NO_SIGNAL
            confidence = ConfidenceBand.LOW

        summary = (
            f"Chief Market Analyst briefing for {instrument}: technical MTF bias={mtf_bias} "
            f"(quality={data_quality.value}), verified news items={news_count}, "
            f"options analytics available={bool(options_data.get('available'))}. "
            "Strictly advisory — manual trader judgment required."
        )

        tok_in = 0
        tok_out = 0
        if llm_client is not None:
            user_prompt = json.dumps(
                {
                    "instrument": instrument,
                    "technical": technical,
                    "news_count": news_count,
                    "top_news": news_items[:5] if isinstance(news_items, list) else [],
                    "options": options_data,
                    "session_state": sanitized_context.get("session_state", "unknown"),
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
                confidence = ConfidenceBand(str(parsed.get("confidence_band", confidence.value)))
                summary = str(parsed.get("summary", summary)).strip()[:1800] or summary
            except Exception:  # noqa: S110
                pass

        proposals: list[ApprovalProposalDraft] = []
        if has_tech and verdict in (AssessmentVerdict.BULLISH, AssessmentVerdict.BEARISH):
            proposals.append(
                ApprovalProposalDraft(
                    proposal_type="alert_rule_suggestion",
                    payload_json={
                        "instrument": instrument,
                        "suggested_direction": verdict.value,
                        "rationale": (
                            f"Monitor {instrument} VWAP/structure continuation ({mtf_bias})."
                        ),
                        "requires_human_approval": True,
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
                    evidence_json={
                        "technical_available": has_tech,
                        "mtf_bias": mtf_bias,
                        "news_count": news_count,
                        "options_available": bool(options_data.get("available")),
                    },
                    data_quality=data_quality,
                )
            ],
            proposals,
            tok_in,
            tok_out,
        )
