"""DhanHQ API v2 credential container with safe repr and URL redaction."""

import re
from dataclasses import dataclass
from datetime import UTC, datetime

_TOKEN_QUERY_RE = re.compile(r"(token=)[^&\s]+", re.IGNORECASE)
_CLIENT_QUERY_RE = re.compile(r"(clientId=)[^&\s]+", re.IGNORECASE)


def redact_dhan_url(url: str) -> str:
    """Redact access token and client ID query parameters before logging."""
    redacted = _TOKEN_QUERY_RE.sub(r"\1***REDACTED***", url)
    return _CLIENT_QUERY_RE.sub(r"\1***REDACTED***", redacted)


@dataclass(frozen=True, slots=True)
class DhanCredentials:
    """In-memory DhanHQ v2 credentials (never logged or serialized to LLMs)."""

    client_id: str
    access_token: str
    expires_at_utc: datetime | None = None

    def headers(self) -> dict[str, str]:
        return {
            "access-token": self.access_token,
            "client-id": self.client_id,
            "Accept": "application/json",
            "Content-Type": "application/json",
        }

    def is_expired(self, now_utc: datetime) -> bool:
        if self.expires_at_utc is None:
            return False
        exp = (
            self.expires_at_utc.replace(tzinfo=UTC)
            if self.expires_at_utc.tzinfo is None
            else self.expires_at_utc.astimezone(UTC)
        )
        return now_utc >= exp

    def __repr__(self) -> str:
        return "DhanCredentials(client_id='***REDACTED***', access_token='***REDACTED***')"
