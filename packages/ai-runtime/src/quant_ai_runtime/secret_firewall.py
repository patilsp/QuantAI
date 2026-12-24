"""Secret Firewall (ADR-015) for Quant AI Agent Workforce.

Guarantees that broker credentials, access tokens, DB URLs, session secrets,
and sensitive key-value fields never enter LLM prompts or agent state.
"""

from __future__ import annotations

import re
from typing import Any

REDACTED_PLACEHOLDER = "[REDACTED_BY_SECRET_FIREWALL]"

FORBIDDEN_KEY_FRAGMENTS: tuple[str, ...] = (
    "access_token",
    "dhan_token",
    "dhan_client_id",
    "client_id",
    "api_key",
    "secret",
    "password",
    "passwd",
    "session_token",
    "cookie",
    "authorization",
    "bearer",
    "bot_token",
    "vault",
    "private_key",
    "database_url",
    "redis_url",
    "credential",
    "encrypted_payload",
)

_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("jwt_token", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{8,}\b")),
    ("bearer_header", re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{8,}")),
    (
        "db_or_redis_url",
        re.compile(r"(?i)\b(?:postgresql(?:\+\w+)?|postgres|rediss?|amqp)://[^\s\"']+"),
    ),
    ("openai_or_sk_key", re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b")),
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b")),
    ("telegram_bot_token", re.compile(r"\b\d{6,12}:[A-Za-z0-9_-]{20,}\b")),
    ("fernet_token", re.compile(r"\bgAAAAA[A-Za-z0-9_-]{20,}\b")),
    (
        "dhan_client_pattern",
        re.compile(r"(?i)\bdhan[_-]?(?:client[_-]?id|access[_-]?token)\s*[:=]\s*\S+"),
    ),
)


class SecretFirewallError(ValueError):
    """Raised when strict secret-firewall validation detects leaked credentials."""


def is_forbidden_key(key: str) -> bool:
    lowered = key.strip().lower()
    return any(fragment in lowered for fragment in FORBIDDEN_KEY_FRAGMENTS)


def detect_secret_patterns(text: str) -> list[str]:
    """Return names of any secret patterns found in text."""
    hits: list[str] = []
    for name, pattern in _SECRET_PATTERNS:
        if pattern.search(text):
            hits.append(name)
    return hits


def redact_text(text: str) -> str:
    """Redact all recognized secret patterns in a string."""
    cleaned = text
    for _, pattern in _SECRET_PATTERNS:
        cleaned = pattern.sub(REDACTED_PLACEHOLDER, cleaned)
    return cleaned


def sanitize_for_llm(payload: Any, *, strict: bool = False) -> Any:
    """Recursively strip forbidden keys and redact secret patterns before prompt assembly.

    When ``strict=True``, raises ``SecretFirewallError`` if any forbidden key or
    credential pattern is encountered instead of redacting.
    """
    if payload is None or isinstance(payload, bool | int | float):
        return payload

    if isinstance(payload, str):
        hits = detect_secret_patterns(payload)
        if hits and strict:
            raise SecretFirewallError(
                f"Blocked secret pattern(s) from entering agent context: {', '.join(hits)}"
            )
        return redact_text(payload) if hits else payload

    if isinstance(payload, list):
        return [sanitize_for_llm(item, strict=strict) for item in payload]

    if isinstance(payload, tuple):
        return [sanitize_for_llm(item, strict=strict) for item in payload]

    if isinstance(payload, dict):
        sanitized: dict[str, Any] = {}
        for raw_key, raw_value in payload.items():
            key_str = str(raw_key)
            if is_forbidden_key(key_str):
                if strict:
                    raise SecretFirewallError(
                        f"Blocked forbidden credential key '{key_str}' from entering agent context."
                    )
                continue
            sanitized[key_str] = sanitize_for_llm(raw_value, strict=strict)
        return sanitized

    text_repr = str(payload)
    hits = detect_secret_patterns(text_repr)
    if hits and strict:
        raise SecretFirewallError(
            f"Blocked secret pattern(s) in serialized value: {', '.join(hits)}"
        )
    return redact_text(text_repr) if hits else text_repr


def assert_clean_prompt(prompt: str) -> None:
    """Verify a final assembled prompt contains zero credential patterns."""
    hits = detect_secret_patterns(prompt)
    if hits:
        raise SecretFirewallError(
            f"Assembled prompt failed secret firewall check: {', '.join(hits)}"
        )
