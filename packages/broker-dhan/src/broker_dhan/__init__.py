"""Isolated READ-ONLY DhanHQ API v2 market data adapter.

Architectural invariant (ADR-022):
- All DhanHQ HTTP/WebSocket I/O lives here, never inside pure `packages/quant-core`.
- Order placement, modification, cancellation, and `SELL` option-writing APIs are
  PERMANENTLY ABSENT (enforced by AST tests in `apps/api/tests/test_governance.py`).
"""

from broker_dhan.auth import DhanCredentials, redact_dhan_url
from broker_dhan.historical import DhanHistoricalClient, NormalizedCandle
from broker_dhan.instrument_master import (
    DHAN_SCRIP_MASTER_DETAILED_URL,
    ParsedInstrument,
    parse_dhan_scrip_master_csv,
)
from broker_dhan.rate_limiter import AsyncTokenBucket, DhanRateLimitError
from broker_dhan.websocket_feed import (
    DHAN_WS_BASE_URL,
    BinaryTickPacket,
    build_subscription_frames,
    build_ws_url,
    parse_binary_packet,
)

__all__ = [
    "DHAN_SCRIP_MASTER_DETAILED_URL",
    "DHAN_WS_BASE_URL",
    "AsyncTokenBucket",
    "BinaryTickPacket",
    "DhanCredentials",
    "DhanHistoricalClient",
    "DhanRateLimitError",
    "NormalizedCandle",
    "ParsedInstrument",
    "build_subscription_frames",
    "build_ws_url",
    "parse_binary_packet",
    "parse_dhan_scrip_master_csv",
    "redact_dhan_url",
]
