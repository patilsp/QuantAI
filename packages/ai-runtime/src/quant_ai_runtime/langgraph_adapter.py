"""Deterministic LangGraph-compatible state-graph adapter implementing AgentRuntime.

Isolates graph orchestration behind AgentRuntime (ADR-006) with hard wall-clock
timeouts, max-step caps, secret-firewall enforcement, and OpenTelemetry spans.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import Any

from quant_ai_runtime.observability import compute_input_snapshot_hash, start_agent_span
from quant_ai_runtime.runtime import (
    AdvisoryAgent,
    AgentName,
    AgentRunRequest,
    AgentRunResult,
    AgentRunStatus,
    ApprovalProposalDraft,
    AssessmentDraft,
    LLMClient,
)
from quant_ai_runtime.secret_firewall import SecretFirewallError, sanitize_for_llm
from quant_ai_runtime.tool_registry import ToolPermissionError, ToolRegistry


@dataclass
class _GraphState:
    request: AgentRunRequest
    sanitized_context: dict[str, Any] = field(default_factory=dict)
    input_hash: str = ""
    assessments: list[AssessmentDraft] = field(default_factory=list)
    proposals: list[ApprovalProposalDraft] = field(default_factory=list)
    token_input: int = 0
    token_output: int = 0
    steps_executed: int = 0


class LangGraphAgentRuntime:
    """State-graph AgentRuntime orchestrator with bounded steps and timeouts."""

    def __init__(self, agents: dict[AgentName, AdvisoryAgent]) -> None:
        self._agents = dict(agents)

    async def execute(
        self,
        request: AgentRunRequest,
        *,
        tool_registry: ToolRegistry,
        llm_client: LLMClient | None = None,
    ) -> AgentRunResult:
        started = time.perf_counter()
        agent = self._agents.get(request.agent_name)
        if agent is None:
            return AgentRunResult(
                agent_name=request.agent_name,
                status=AgentRunStatus.FAILED,
                model_id=request.model_id,
                prompt_version=request.prompt_version,
                input_snapshot_hash=compute_input_snapshot_hash({}),
                latency_ms=0,
                error_code="AGENT_NOT_REGISTERED",
            )

        sanitized_context = sanitize_for_llm(request.context, strict=False)
        if not isinstance(sanitized_context, dict):
            sanitized_context = {"value": sanitized_context}

        input_hash = compute_input_snapshot_hash(sanitized_context)
        state = _GraphState(
            request=request,
            sanitized_context=sanitized_context,
            input_hash=input_hash,
        )

        prompt_version = agent.prompt_version or request.prompt_version

        with start_agent_span(
            agent_name=request.agent_name.value,
            model_id=request.model_id,
            prompt_version=prompt_version,
            input_snapshot_hash=input_hash,
        ) as span:
            try:
                await asyncio.wait_for(
                    self._run_graph(
                        state=state,
                        agent=agent,
                        tool_registry=tool_registry,
                        llm_client=llm_client,
                    ),
                    timeout=float(request.timeout_seconds),
                )
            except TimeoutError:
                latency_ms = int((time.perf_counter() - started) * 1000)
                span.set_attribute("quant.agent.status", AgentRunStatus.TIMED_OUT.value)
                return AgentRunResult(
                    agent_name=request.agent_name,
                    status=AgentRunStatus.TIMED_OUT,
                    model_id=request.model_id,
                    prompt_version=prompt_version,
                    input_snapshot_hash=input_hash,
                    latency_ms=latency_ms,
                    error_code="AGENT_TIMED_OUT",
                    steps_executed=state.steps_executed,
                )
            except SecretFirewallError:
                latency_ms = int((time.perf_counter() - started) * 1000)
                span.set_attribute("quant.agent.status", AgentRunStatus.FAILED.value)
                return AgentRunResult(
                    agent_name=request.agent_name,
                    status=AgentRunStatus.FAILED,
                    model_id=request.model_id,
                    prompt_version=prompt_version,
                    input_snapshot_hash=input_hash,
                    latency_ms=latency_ms,
                    error_code="SECRET_FIREWALL_BLOCKED",
                    steps_executed=state.steps_executed,
                )
            except ToolPermissionError:
                latency_ms = int((time.perf_counter() - started) * 1000)
                span.set_attribute("quant.agent.status", AgentRunStatus.FAILED.value)
                return AgentRunResult(
                    agent_name=request.agent_name,
                    status=AgentRunStatus.FAILED,
                    model_id=request.model_id,
                    prompt_version=prompt_version,
                    input_snapshot_hash=input_hash,
                    latency_ms=latency_ms,
                    error_code="TOOL_PERMISSION_DENIED",
                    steps_executed=state.steps_executed,
                )
            except Exception:
                latency_ms = int((time.perf_counter() - started) * 1000)
                span.set_attribute("quant.agent.status", AgentRunStatus.FAILED.value)
                return AgentRunResult(
                    agent_name=request.agent_name,
                    status=AgentRunStatus.FAILED,
                    model_id=request.model_id,
                    prompt_version=prompt_version,
                    input_snapshot_hash=input_hash,
                    latency_ms=latency_ms,
                    error_code="AGENT_EXECUTION_ERROR",
                    steps_executed=state.steps_executed,
                )

            latency_ms = int((time.perf_counter() - started) * 1000)
            span.set_attribute("quant.agent.status", AgentRunStatus.SUCCEEDED.value)
            span.set_attribute("quant.agent.token_input", state.token_input)
            span.set_attribute("quant.agent.token_output", state.token_output)
            span.set_attribute("quant.agent.latency_ms", latency_ms)

            return AgentRunResult(
                agent_name=request.agent_name,
                status=AgentRunStatus.SUCCEEDED,
                model_id=request.model_id,
                prompt_version=prompt_version,
                input_snapshot_hash=input_hash,
                token_input=state.token_input,
                token_output=state.token_output,
                latency_ms=latency_ms,
                assessments=state.assessments,
                proposals=state.proposals,
                steps_executed=state.steps_executed,
            )

    async def _run_graph(
        self,
        *,
        state: _GraphState,
        agent: AdvisoryAgent,
        tool_registry: ToolRegistry,
        llm_client: LLMClient | None,
    ) -> None:
        # Node 1: sanitize & validate input state
        state.steps_executed += 1
        if state.steps_executed > state.request.max_steps:
            raise RuntimeError("Max graph steps exceeded.")

        # Node 2: invoke advisory agent with allowlisted tools and sanitized context
        state.steps_executed += 1
        if state.steps_executed > state.request.max_steps:
            raise RuntimeError("Max graph steps exceeded.")

        assessments, proposals, tok_in, tok_out = await agent.run(
            instrument=state.request.instrument,
            sanitized_context=state.sanitized_context,
            tool_registry=tool_registry,
            llm_client=llm_client,
            model_id=state.request.model_id,
        )

        # Node 3: output schema + secret-firewall post-check
        state.steps_executed += 1
        validated_assessments: list[AssessmentDraft] = []
        for draft in assessments:
            clean_evidence = sanitize_for_llm(draft.evidence_json, strict=False)
            clean_summary = sanitize_for_llm(draft.summary, strict=False)
            validated_assessments.append(
                AssessmentDraft(
                    instrument=draft.instrument,
                    verdict=draft.verdict,
                    confidence_band=draft.confidence_band,
                    summary=str(clean_summary),
                    evidence_json=clean_evidence if isinstance(clean_evidence, dict) else {},
                    data_quality=draft.data_quality,
                )
            )

        validated_proposals: list[ApprovalProposalDraft] = []
        for proposal in proposals:
            clean_payload = sanitize_for_llm(proposal.payload_json, strict=False)
            validated_proposals.append(
                ApprovalProposalDraft(
                    proposal_type=proposal.proposal_type,
                    payload_json=clean_payload if isinstance(clean_payload, dict) else {},
                )
            )

        state.assessments = validated_assessments
        state.proposals = validated_proposals
        state.token_input = max(0, tok_in)
        state.token_output = max(0, tok_out)
