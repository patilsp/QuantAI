"""Declarative read-only Tool Registry with strict per-agent allowlists.

Negative-capability guarantee:
- No order placement, broker write, risk override, or arbitrary shell tools may
  ever be registered or invoked.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from quant_ai_runtime.secret_firewall import sanitize_for_llm

ToolHandler = Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]

FORBIDDEN_TOOL_FRAGMENTS: tuple[str, ...] = (
    "order",
    "trade_exec",
    "execute_trade",
    "broker_write",
    "place_",
    "modify_",
    "cancel_",
    "shell",
    "bash",
    "powershell",
    "subprocess",
    "risk_override",
    "secret",
    "credential",
    "vault",
)

AGENT_TOOL_ALLOWLISTS: dict[str, frozenset[str]] = {
    "chief_market_analyst": frozenset(
        {
            "read_market_snapshot",
            "read_technical_indicators",
            "read_news_digest",
            "read_options_summary",
            "read_system_health",
        }
    ),
    "news_intelligence_agent": frozenset({"read_news_digest"}),
    "technical_analyst_agent": frozenset(
        {"read_market_snapshot", "read_technical_indicators"}
    ),
    "options_analyst_agent": frozenset({"read_options_summary", "read_market_snapshot"}),
    "strategy_research_agent": frozenset(
        {"read_technical_indicators", "read_news_digest", "read_options_summary"}
    ),
    "engineering_maintenance_agent": frozenset({"read_system_health"}),
}


class ToolPermissionError(PermissionError):
    """Raised when an agent attempts to register or invoke a disallowed tool."""


@dataclass(frozen=True, slots=True)
class ToolDefinition:
    name: str
    description: str
    read_only: bool
    handler: ToolHandler


class ToolRegistry:
    """Strictly read-only tool registry enforcing declarative per-agent allowlists."""

    def __init__(self) -> None:
        self._tools: dict[str, ToolDefinition] = {}

    def register(
        self,
        *,
        name: str,
        description: str,
        handler: ToolHandler,
        read_only: bool = True,
    ) -> None:
        normalized = name.strip().lower()
        if not read_only:
            raise ToolPermissionError(f"Mutable tool '{name}' is forbidden in AI runtime.")
        for fragment in FORBIDDEN_TOOL_FRAGMENTS:
            if fragment in normalized:
                raise ToolPermissionError(
                    f"Tool '{name}' matches forbidden capability fragment '{fragment}'."
                )
        self._tools[normalized] = ToolDefinition(
            name=normalized,
            description=description,
            read_only=True,
            handler=handler,
        )

    def allowed_tools_for(self, agent_name: str) -> frozenset[str]:
        return AGENT_TOOL_ALLOWLISTS.get(agent_name, frozenset())

    def registered_tool_names(self) -> tuple[str, ...]:
        return tuple(sorted(self._tools.keys()))

    async def invoke(
        self,
        *,
        agent_name: str,
        tool_name: str,
        arguments: dict[str, Any],
    ) -> dict[str, Any]:
        normalized = tool_name.strip().lower()
        allowed = self.allowed_tools_for(agent_name)
        if normalized not in allowed:
            raise ToolPermissionError(
                f"Agent '{agent_name}' is not permitted to invoke tool '{normalized}'."
            )
        definition = self._tools.get(normalized)
        if definition is None:
            raise ToolPermissionError(f"Tool '{normalized}' is not registered.")

        safe_args = sanitize_for_llm(arguments, strict=True)
        raw_result = await definition.handler(safe_args)
        sanitized = sanitize_for_llm(raw_result, strict=False)
        return dict(sanitized) if isinstance(sanitized, dict) else {"value": sanitized}
