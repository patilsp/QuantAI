"""Negative-capability governance tests.

Non-negotiable architectural boundaries are enforced in code and verified in CI:
- No live order placement routes exist.
- No public registration routes exist.
- Only BUY and INTRADAY exist in Side / ProductType enums.
- packages/quant-core has zero network, DB, Redis, or LLM imports.
"""

import ast
from pathlib import Path

from quant_core.enums import ProductType, Side

from quant_api.factory import create_app


def test_no_order_placement_or_public_signup_routes_exist() -> None:
    app = create_app()
    paths = [getattr(route, "path", "").lower() for route in app.routes]

    forbidden_fragments = ("/order", "/trade/execute", "/register", "/signup", "/billing")
    for path in paths:
        for fragment in forbidden_fragments:
            assert fragment not in path, f"Forbidden route detected: {path}"


def test_enums_enforce_intraday_options_buying_only() -> None:
    assert [member.value for member in Side] == ["BUY"]
    assert [member.value for member in ProductType] == ["INTRADAY"]


def test_quant_core_has_no_forbidden_io_or_llm_imports() -> None:
    repo_root = Path(__file__).resolve().parents[3]
    quant_core_src = repo_root / "packages" / "quant-core" / "src" / "quant_core"
    forbidden_modules = {
        "fastapi",
        "httpx",
        "requests",
        "redis",
        "sqlalchemy",
        "asyncpg",
        "openai",
        "anthropic",
        "google",
        "langchain",
        "langgraph",
    }

    for py_file in quant_core_src.rglob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root_pkg = alias.name.split(".")[0]
                    assert root_pkg not in forbidden_modules, (
                        f"Forbidden import '{alias.name}' in {py_file}"
                    )
            elif isinstance(node, ast.ImportFrom) and node.module:
                root_pkg = node.module.split(".")[0]
                assert root_pkg not in forbidden_modules, (
                    f"Forbidden import '{node.module}' in {py_file}"
                )


def test_broker_dhan_has_zero_order_placement_capabilities() -> None:
    """Negative-capability guard: packages/broker-dhan must remain strictly read-only."""
    repo_root = Path(__file__).resolve().parents[3]
    broker_src = repo_root / "packages" / "broker-dhan" / "src" / "broker_dhan"
    assert broker_src.exists()

    forbidden_tokens = ("/v2/orders", "place_order", "modify_order", "cancel_order", "super_order")
    for py_file in broker_src.rglob("*.py"):
        source_lower = py_file.read_text(encoding="utf-8").lower()
        for token in forbidden_tokens:
            assert token not in source_lower, (
                f"Forbidden order-placement token '{token}' found in {py_file}"
            )


def test_ai_runtime_tool_registry_has_zero_execution_or_broker_write_tools() -> None:
    """Negative-capability guard: AI agents may never register or receive execution tools."""
    from quant_ai_runtime.runtime import AssessmentVerdict
    from quant_ai_runtime.tool_registry import AGENT_TOOL_ALLOWLISTS

    verdict_values = {v.value for v in AssessmentVerdict}
    assert "buy" not in verdict_values
    assert "sell" not in verdict_values
    assert verdict_values == {"bullish", "bearish", "neutral", "no_signal", "insufficient_data"}

    forbidden = ("order", "execute", "broker_write", "place_", "cancel_", "shell", "vault")
    for agent_name, tools in AGENT_TOOL_ALLOWLISTS.items():
        for tool_name in tools:
            lowered = tool_name.lower()
            for token in forbidden:
                assert token not in lowered, (
                    f"Forbidden tool '{tool_name}' allowlisted for agent '{agent_name}'"
                )
