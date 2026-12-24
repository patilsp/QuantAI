"""Phase 6 AI Agent Workforce tests.

Covers:
- Secret firewall redaction and strict blocking (ADR-015).
- Tool registry declarative allowlists and forbidden-tool rejection.
- All 6 specialized advisory agents with mock LLM and stale/missing inputs.
- Timeout enforcement (status='timed_out').
- REST API RBAC (viewer cannot trigger briefings or approve proposals).
- Daily token budget enforcement (429 AGENT_BUDGET_EXCEEDED).
- Queued worker execution path (process_queued_agent_runs).
"""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, date, datetime
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from quant_ai_runtime.agents import build_default_agents
from quant_ai_runtime.langgraph_adapter import LangGraphAgentRuntime
from quant_ai_runtime.runtime import (
    AgentName,
    AgentRunRequest,
    AgentRunStatus,
    AssessmentVerdict,
    LLMCompletion,
)
from quant_ai_runtime.secret_firewall import (
    REDACTED_PLACEHOLDER,
    SecretFirewallError,
    sanitize_for_llm,
)
from quant_ai_runtime.tool_registry import ToolPermissionError, ToolRegistry
from quant_api.auth.passwords import hash_password
from quant_api.config import Settings
from quant_api.db.base import Base
from quant_api.db.models import (
    AgentRun,
    IndicatorSnapshot,
    InstrumentMaster,
    NewsItem,
    NewsSource,
    User,
)
from quant_api.db.session import DatabaseManager
from quant_api.factory import create_app
from quant_api.services.agents import process_queued_agent_runs


class _OfflineRedis:
    async def ping(self) -> bool:
        return False

    async def get(self, _key: str) -> None:
        return None

    async def set(self, _key: str, _value: str, ex: int | None = None) -> None:
        return None

    async def delete(self, _key: str) -> None:
        return None

    async def close(self) -> None:
        return None


class _MockLLMClient:
    def __init__(self, payload: dict[str, Any], *, delay_seconds: float = 0.0) -> None:
        self._payload = payload
        self._delay_seconds = delay_seconds

    async def complete(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        model_id: str,
    ) -> LLMCompletion:
        if self._delay_seconds > 0:
            await asyncio.sleep(self._delay_seconds)
        return LLMCompletion(
            text=json.dumps(self._payload),
            token_input=120,
            token_output=60,
            model_id=model_id,
        )


def _make_stub_registry(*, stale: bool = False, with_news: bool = True) -> ToolRegistry:
    reg = ToolRegistry()

    async def read_market_snapshot(_args: dict[str, Any]) -> dict[str, Any]:
        return {
            "instrument": "NIFTY",
            "available": not stale,
            "data_quality": "stale" if stale else "fresh",
            "vwap": "24550.00",
        }

    async def read_technical_indicators(_args: dict[str, Any]) -> dict[str, Any]:
        if stale:
            return {"instrument": "NIFTY", "has_snapshot": False, "data_quality": "stale"}
        return {
            "instrument": "NIFTY",
            "has_snapshot": True,
            "data_quality": "fresh",
            "vwap": "24550.00",
            "ema_20": "24540.00",
            "rsi_14": "61.5",
            "structure_regime": "uptrend",
            "mtf_bias": "bullish",
        }

    async def read_news_digest(_args: dict[str, Any]) -> dict[str, Any]:
        if not with_news:
            return {"instrument": "NIFTY", "items": []}
        return {
            "instrument": "NIFTY",
            "items": [
                {
                    "id": "n-1",
                    "title": "RBI keeps repo rate unchanged; NIFTY banks steady",
                    "category": "rbi",
                    "impact_level": "high",
                }
            ],
        }

    async def read_options_summary(_args: dict[str, Any]) -> dict[str, Any]:
        return {"instrument": "NIFTY", "available": False, "data_quality": "unavailable"}

    async def read_system_health(_args: dict[str, Any]) -> dict[str, Any]:
        return {"db_status": "healthy", "redis_status": "healthy", "feed_status": "disconnected"}

    reg.register(name="read_market_snapshot", description="snap", handler=read_market_snapshot)
    reg.register(
        name="read_technical_indicators", description="tech", handler=read_technical_indicators
    )
    reg.register(name="read_news_digest", description="news", handler=read_news_digest)
    reg.register(name="read_options_summary", description="opt", handler=read_options_summary)
    reg.register(name="read_system_health", description="health", handler=read_system_health)
    return reg


def test_secret_firewall_redacts_and_blocks_credentials() -> None:
    raw_context = {
        "instrument": "NIFTY",
        "dhan_client_id": "1100223344",
        "access_token": (
            "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.abcdef123456"
        ),
        "database_url": "postgresql+asyncpg://quantai:supersecret@db.neon.tech/quantai",
        "note": "Bearer super_secret_token_value and postgresql://user:pass@host/db",
    }

    sanitized = sanitize_for_llm(raw_context, strict=False)
    assert "dhan_client_id" not in sanitized
    assert "access_token" not in sanitized
    assert "database_url" not in sanitized
    assert "supersecret" not in str(sanitized)
    assert REDACTED_PLACEHOLDER in sanitized["note"]

    with pytest.raises(SecretFirewallError):
        sanitize_for_llm({"api_key": "sk-1234567890abcdefghijklmnop"}, strict=True)

    with pytest.raises(SecretFirewallError):
        sanitize_for_llm("postgres://admin:secret@localhost:5432/quantai", strict=True)


@pytest.mark.asyncio
async def test_tool_registry_blocks_execution_tools_and_enforces_allowlists() -> None:
    registry = _make_stub_registry()

    async def noop(args: dict[str, Any]) -> dict[str, Any]:
        return args

    with pytest.raises(ToolPermissionError):
        registry.register(name="place_order", description="forbidden", handler=noop)

    with pytest.raises(ToolPermissionError):
        registry.register(
            name="read_market_snapshot", description="mut", handler=noop, read_only=False
        )

    with pytest.raises(ToolPermissionError):
        await registry.invoke(
            agent_name=AgentName.NEWS_INTELLIGENCE_AGENT.value,
            tool_name="read_system_health",
            arguments={},
        )


@pytest.mark.asyncio
async def test_all_six_agents_mock_llm_and_stale_insufficient_data() -> None:
    runtime = LangGraphAgentRuntime(build_default_agents())
    mock_llm = _MockLLMClient(
        {"verdict": "bullish", "confidence_band": "medium", "summary": "Mock verified summary."}
    )
    fresh_registry = _make_stub_registry(stale=False, with_news=True)

    for agent_name in AgentName:
        result = await runtime.execute(
            AgentRunRequest(agent_name=agent_name, instrument="NIFTY"),
            tool_registry=fresh_registry,
            llm_client=mock_llm,
        )
        assert result.status == AgentRunStatus.SUCCEEDED
        assert len(result.assessments) == 1
        if agent_name == AgentName.OPTIONS_ANALYST_AGENT:
            # Phase 7 options data unavailable -> must return insufficient_data without calling LLM
            assert result.assessments[0].verdict == AssessmentVerdict.INSUFFICIENT_DATA
        else:
            assert result.assessments[0].verdict in set(AssessmentVerdict)

    # Stale technical & absent news -> Chief and Technical must short-circuit to insufficient_data
    stale_registry = _make_stub_registry(stale=True, with_news=False)
    tech_stale = await runtime.execute(
        AgentRunRequest(agent_name=AgentName.TECHNICAL_ANALYST_AGENT, instrument="NIFTY"),
        tool_registry=stale_registry,
        llm_client=mock_llm,
    )
    assert tech_stale.assessments[0].verdict == AssessmentVerdict.INSUFFICIENT_DATA

    chief_stale = await runtime.execute(
        AgentRunRequest(agent_name=AgentName.CHIEF_MARKET_ANALYST, instrument="NIFTY"),
        tool_registry=stale_registry,
        llm_client=mock_llm,
    )
    assert chief_stale.assessments[0].verdict == AssessmentVerdict.INSUFFICIENT_DATA


@pytest.mark.asyncio
async def test_runtime_enforces_timeout() -> None:
    runtime = LangGraphAgentRuntime(build_default_agents())
    slow_llm = _MockLLMClient(
        {"verdict": "neutral", "confidence_band": "low", "summary": "slow"},
        delay_seconds=2.0,
    )
    result = await runtime.execute(
        AgentRunRequest(
            agent_name=AgentName.TECHNICAL_ANALYST_AGENT,
            instrument="NIFTY",
            timeout_seconds=1,
        ),
        tool_registry=_make_stub_registry(stale=False),
        llm_client=slow_llm,
    )
    assert result.status == AgentRunStatus.TIMED_OUT
    assert result.error_code == "AGENT_TIMED_OUT"


async def _build_test_app_with_users(
    *, daily_budget: int = 250_000
) -> tuple[Any, DatabaseManager, User, User]:
    db_manager = DatabaseManager("sqlite+aiosqlite:///:memory:")
    async with db_manager.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    settings = Settings(
        quant_env="test",
        quant_log_format="console",
        quant_log_level="WARNING",
        quant_cors_origins=["http://testserver"],
        quant_agent_daily_token_budget=daily_budget,
    )
    app = create_app(
        settings=settings,
        db_manager=db_manager,
        redis_manager=_OfflineRedis(),  # type: ignore[arg-type]
    )
    async for session in db_manager.session():
        owner = User(
            email="owner@quant.in",
            display_name="Owner",
            password_hash=hash_password("OwnerPass123!"),
            role="owner_admin",
            status="active",
        )
        viewer = User(
            email="viewer@quant.in",
            display_name="Viewer",
            password_hash=hash_password("ViewerPass123!"),
            role="viewer",
            status="active",
        )
        nifty = InstrumentMaster(
            exchange="NSE",
            segment="IDX_I",
            security_id="13",
            underlying="NIFTY",
            instrument_type="INDEX",
            trading_symbol="NIFTY",
            valid_from=date(2026, 1, 1),
        )
        rbi_source = NewsSource(
            name="RBI Press Releases",
            source_tier="official",
            base_url="https://rbi.org.in/rss",
        )
        session.add_all([owner, viewer, nifty, rbi_source])
        await session.flush()

        session.add(
            IndicatorSnapshot(
                instrument_id=nifty.id,
                timeframe="5m",
                bar_exchange_ts=datetime.now(UTC),
                indicators_json={
                    "vwap": "24550.00",
                    "ema_20": "24540.00",
                    "ema_50": "24500.00",
                    "rsi_14": "60.50",
                    "atr_14": "42.00",
                    "structure_regime": "uptrend",
                    "mtf_bias": "bullish",
                },
                data_quality="valid",
            )
        )
        session.add(
            NewsItem(
                source_id=rbi_source.id,
                dedupe_key="hash-rbi-1",
                title="RBI holds policy rate steady",
                source_url="https://rbi.org.in/press-release-1",
                raw_payload_json={"title": "RBI holds policy rate steady"},
                published_ts=datetime.now(UTC),
                category="rbi",
                impact_level="high",
                instruments_json=["NIFTY"],
                verification_status="verified_official",
            )
        )
        await session.commit()
        await session.refresh(owner)
        await session.refresh(viewer)
    return app, db_manager, owner, viewer


@pytest.mark.asyncio
async def test_agents_api_rbac_approvals_and_worker_flow() -> None:
    app, db_manager, _owner, _viewer = await _build_test_app_with_users()
    transport = ASGITransport(app=app)
    headers = {"origin": "http://testserver"}

    try:
        async with AsyncClient(transport=transport, base_url="http://testserver") as owner_client:
            login_resp = await owner_client.post(
                "/api/v1/auth/login",
                json={"email": "owner@quant.in", "password": "OwnerPass123!"},
                headers=headers,
            )
            assert login_resp.status_code == 200

            # Run Chief Market Analyst briefing
            run_resp = await owner_client.post(
                "/api/v1/agents/briefings/run",
                json={
                    "agent_name": "chief_market_analyst",
                    "instrument": "NIFTY",
                    "execute_now": True,
                },
                headers=headers,
            )
            assert run_resp.status_code == 201
            body = run_resp.json()
            assert body["run"]["status"] == "succeeded"
            assert len(body["assessments"]) == 1
            assert body["assessments"][0]["verdict"] == "bullish"
            assert len(body["approvals"]) == 1
            approval_id = body["approvals"][0]["id"]
            run_id = body["run"]["id"]

            # Inspect run detail & list endpoints
            detail_resp = await owner_client.get(f"/api/v1/agents/runs/{run_id}")
            assert detail_resp.status_code == 200
            assert detail_resp.json()["run"]["id"] == run_id

            runs_resp = await owner_client.get("/api/v1/agents/runs")
            assert runs_resp.status_code == 200
            assert runs_resp.json()["observability"]["total_runs"] >= 1

            assess_resp = await owner_client.get("/api/v1/agents/assessments?instrument=NIFTY")
            assert assess_resp.status_code == 200
            assert len(assess_resp.json()["assessments"]) >= 1

            # Queue a run for worker execution (execute_now=False)
            queued_resp = await owner_client.post(
                "/api/v1/agents/briefings/run",
                json={
                    "agent_name": "strategy_research_agent",
                    "instrument": "BANKNIFTY",
                    "execute_now": False,
                },
                headers=headers,
            )
            assert queued_resp.status_code == 201
            assert queued_resp.json()["run"]["status"] == "queued"

        async for session in db_manager.session():
            processed = await process_queued_agent_runs(session, limit=5)
            assert processed == 1

        # Viewer must be blocked from triggering runs or approving proposals
        async with AsyncClient(transport=transport, base_url="http://testserver") as viewer_client:
            v_login = await viewer_client.post(
                "/api/v1/auth/login",
                json={"email": "viewer@quant.in", "password": "ViewerPass123!"},
                headers=headers,
            )
            assert v_login.status_code == 200

            v_run = await viewer_client.post(
                "/api/v1/agents/briefings/run",
                json={"agent_name": "chief_market_analyst", "instrument": "NIFTY"},
                headers=headers,
            )
            assert v_run.status_code == 403

            v_approve = await viewer_client.post(
                f"/api/v1/agents/approvals/{approval_id}/decision",
                json={"decision": "approved_by_human", "review_note": "viewer attempt"},
                headers=headers,
            )
            assert v_approve.status_code == 403

        # Owner approves proposal
        async with AsyncClient(transport=transport, base_url="http://testserver") as owner_client:
            await owner_client.post(
                "/api/v1/auth/login",
                json={"email": "owner@quant.in", "password": "OwnerPass123!"},
                headers=headers,
            )
            approve_resp = await owner_client.post(
                f"/api/v1/agents/approvals/{approval_id}/decision",
                json={"decision": "approved_by_human", "review_note": "Looks solid"},
                headers=headers,
            )
            assert approve_resp.status_code == 200
            assert approve_resp.json()["status"] == "approved_by_human"
    finally:
        await db_manager.dispose()


@pytest.mark.asyncio
async def test_daily_token_budget_returns_429() -> None:
    app, db_manager, owner, _viewer = await _build_test_app_with_users(daily_budget=100)
    transport = ASGITransport(app=app)
    headers = {"origin": "http://testserver"}

    try:
        async for session in db_manager.session():
            session.add(
                AgentRun(
                    user_id=owner.id,
                    agent_name="chief_market_analyst",
                    trigger_type="manual",
                    status="succeeded",
                    model_id="test-model",
                    prompt_version="v1",
                    input_snapshot_hash="a" * 64,
                    token_input=80,
                    token_output=40,
                    latency_ms=10,
                )
            )
            await session.commit()

        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            await client.post(
                "/api/v1/auth/login",
                json={"email": "owner@quant.in", "password": "OwnerPass123!"},
                headers=headers,
            )
            resp = await client.post(
                "/api/v1/agents/briefings/run",
                json={"agent_name": "chief_market_analyst", "instrument": "NIFTY"},
                headers=headers,
            )
            assert resp.status_code == 429
            assert resp.json()["error"]["code"] == "AGENT_BUDGET_EXCEEDED"
    finally:
        await db_manager.dispose()
