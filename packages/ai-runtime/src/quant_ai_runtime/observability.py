"""OpenTelemetry span helpers and deterministic input hashing for agent runs."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from opentelemetry import trace
from opentelemetry.trace import Span

_tracer = trace.get_tracer("quant.ai_runtime")


def compute_input_snapshot_hash(sanitized_context: dict[str, Any]) -> str:
    """Compute a deterministic SHA-256 hash of a sanitized agent context snapshot."""
    canonical = json.dumps(
        sanitized_context,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@contextmanager
def start_agent_span(
    *,
    agent_name: str,
    model_id: str,
    prompt_version: str,
    input_snapshot_hash: str,
) -> Iterator[Span]:
    """Start an OpenTelemetry span for an advisory agent execution."""
    with _tracer.start_as_current_span(f"quant.agent.{agent_name}") as span:
        span.set_attribute("quant.agent.name", agent_name)
        span.set_attribute("quant.agent.model_id", model_id)
        span.set_attribute("quant.agent.prompt_version", prompt_version)
        span.set_attribute("quant.agent.input_hash", input_snapshot_hash)
        yield span
