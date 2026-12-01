"""DhanHQ API v2 WebSocket market feed subscription batching & binary packet parser.

Official DhanHQ v2 specifications:
- Endpoint: wss://api-feed.dhan.co?version=2&token=<TOKEN>&clientId=<ID>&authType=2
- Max 100 instruments per JSON subscription frame (RequestCode 15=Ticker, 17=Quote, 21=Full)
- Incoming market packets are little-endian binary frames:
  8-byte header: <B (response_code), H (message_len), B (exchange_segment_code), I (security_id)>
"""

import struct
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from urllib.parse import urlencode

from broker_dhan.auth import DhanCredentials

DHAN_WS_BASE_URL = "wss://api-feed.dhan.co"
MAX_INSTRUMENTS_PER_FRAME = 100

_HEADER_STRUCT = struct.Struct("<BHBI")  # 8 bytes
_TICKER_BODY_STRUCT = struct.Struct("<fI")  # ltp (float32), ltt (uint32 epoch)
_QUOTE_BODY_STRUCT = struct.Struct("<fHIfIffff")  # ltp, ltq, ltt, atp, volume, ...

SEGMENT_CODE_TO_NAME: dict[int, str] = {
    0: "IDX_I",
    1: "NSE_EQ",
    2: "NSE_FNO",
    3: "NSE_CURRENCY",
    4: "BSE_EQ",
    5: "MCX_COMM",
    7: "BSE_CURRENCY",
    8: "BSE_FNO",
}


@dataclass(frozen=True, slots=True)
class BinaryTickPacket:
    response_code: int
    exchange_segment: str
    security_id: str
    ltp: Decimal | None
    exchange_ts: datetime | None
    volume: int | None
    received_ts: datetime
    raw_bytes: bytes


def build_ws_url(credentials: DhanCredentials) -> str:
    """Build the authenticated DhanHQ v2 WebSocket URL (never log unredacted)."""
    query = urlencode(
        {
            "version": "2",
            "token": credentials.access_token,
            "clientId": credentials.client_id,
            "authType": "2",
        }
    )
    return f"{DHAN_WS_BASE_URL}?{query}"


def build_subscription_frames(
    instruments: list[tuple[str, str]],
    *,
    request_code: int = 15,
) -> list[dict[str, Any]]:
    """Batch `(exchange_segment, security_id)` pairs into <=100-instrument JSON frames."""
    if not instruments:
        return []
    frames: list[dict[str, Any]] = []
    for idx in range(0, len(instruments), MAX_INSTRUMENTS_PER_FRAME):
        chunk = instruments[idx : idx + MAX_INSTRUMENTS_PER_FRAME]
        frames.append(
            {
                "RequestCode": request_code,
                "InstrumentCount": len(chunk),
                "InstrumentList": [
                    {"ExchangeSegment": seg, "SecurityId": sec_id}
                    for seg, sec_id in chunk
                ],
            }
        )
    return frames


def _to_decimal_price(raw_float: float) -> Decimal | None:
    if raw_float <= 0.0:
        return None
    return Decimal(f"{raw_float:.4f}")


def parse_binary_packet(payload: bytes, received_ts: datetime) -> BinaryTickPacket:
    """Parse a DhanHQ v2 little-endian binary ticker (code 2) or quote (code 4) packet."""
    if len(payload) < _HEADER_STRUCT.size:
        raise ValueError(f"Binary packet too short: {len(payload)} bytes.")

    response_code, _msg_len, seg_code, sec_id = _HEADER_STRUCT.unpack_from(payload, 0)
    segment = SEGMENT_CODE_TO_NAME.get(seg_code, f"UNKNOWN_{seg_code}")
    body = payload[_HEADER_STRUCT.size :]

    ltp: Decimal | None = None
    exchange_ts: datetime | None = None
    volume: int | None = None

    if response_code == 2 and len(body) >= _TICKER_BODY_STRUCT.size:
        raw_ltp, raw_ltt = _TICKER_BODY_STRUCT.unpack_from(body, 0)
        ltp = _to_decimal_price(raw_ltp)
        exchange_ts = datetime.fromtimestamp(raw_ltt, tz=UTC) if raw_ltt > 0 else None
    elif response_code == 4 and len(body) >= _QUOTE_BODY_STRUCT.size:
        raw_ltp, _ltq, raw_ltt, _atp, raw_vol, *_rest = _QUOTE_BODY_STRUCT.unpack_from(body, 0)
        ltp = _to_decimal_price(raw_ltp)
        exchange_ts = datetime.fromtimestamp(raw_ltt, tz=UTC) if raw_ltt > 0 else None
        volume = int(raw_vol) if raw_vol > 0 else None

    return BinaryTickPacket(
        response_code=response_code,
        exchange_segment=segment,
        security_id=str(sec_id),
        ltp=ltp,
        exchange_ts=exchange_ts,
        volume=volume,
        received_ts=received_ts,
        raw_bytes=payload,
    )
