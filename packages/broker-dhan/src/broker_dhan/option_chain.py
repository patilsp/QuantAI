"""Isolated READ-ONLY DhanHQ API v2 Option Chain client (P07-T04).

Verified official DhanHQ v2 endpoints:
- POST /v2/optionchain/expirylist
- POST /v2/optionchain
Rate limit: strictly 1 request per 3 seconds per (underlying_scrip, expiry).
Missing bid/ask/OI/LTP values are preserved as None (never coerced to 0).
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Literal

import httpx

DHAN_OPTION_CHAIN_BASE_URL = "https://api.dhan.co"
OPTION_CHAIN_MIN_INTERVAL_SECONDS = 3.0


class OptionChainRateLimitError(RuntimeError):
    """Raised when DhanHQ option chain endpoint returns RL001 / HTTP 429."""


@dataclass(frozen=True, slots=True)
class ParsedOptionLeg:
    strike_price: Decimal
    option_type: Literal["CE", "PE"]
    ltp: Decimal | None
    bid: Decimal | None
    ask: Decimal | None
    volume: int | None
    oi: int | None
    oi_change: int | None
    broker_iv: Decimal | None
    broker_delta: Decimal | None
    broker_gamma: Decimal | None
    broker_theta: Decimal | None
    broker_vega: Decimal | None


@dataclass(frozen=True, slots=True)
class ParsedOptionChainSnapshot:
    underlying: Literal["NIFTY", "BANKNIFTY"]
    expiry_date: date
    spot_price: Decimal | None
    snapshot_exchange_ts: datetime
    received_ts: datetime
    legs: list[ParsedOptionLeg]
    raw_payload: dict[str, Any]


def _to_decimal_or_none(value: Any, *, allow_zero: bool = True) -> Decimal | None:
    if value is None or value == "":
        return None
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    if not dec.is_finite():
        return None
    if not allow_zero and dec <= Decimal("0"):
        return None
    return dec


def _to_int_or_none(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def parse_dhan_option_chain_response(
    *,
    underlying: Literal["NIFTY", "BANKNIFTY"],
    expiry_date: date,
    payload: dict[str, Any],
    received_ts: datetime | None = None,
) -> ParsedOptionChainSnapshot:
    """Parse DhanHQ /v2/optionchain JSON preserving missing fields as None."""
    now = received_ts or datetime.now(UTC)
    data = payload.get("data", payload)
    if not isinstance(data, dict):
        data = {}

    spot_price = _to_decimal_or_none(data.get("last_price"), allow_zero=False)
    oc = data.get("oc", {})
    legs: list[ParsedOptionLeg] = []

    if isinstance(oc, dict):
        for raw_strike, strike_block in oc.items():
            strike_dec = _to_decimal_or_none(raw_strike, allow_zero=False)
            if strike_dec is None or not isinstance(strike_block, dict):
                continue

            for key_name, opt_type in (("ce", "CE"), ("pe", "PE")):
                leg = strike_block.get(key_name)
                if not isinstance(leg, dict):
                    continue
                raw_greeks = leg.get("greeks")
                greeks: dict[str, Any] = raw_greeks if isinstance(raw_greeks, dict) else {}
                oi_val = _to_int_or_none(leg.get("oi"))
                prev_oi_val = _to_int_or_none(leg.get("previous_oi"))
                oi_change = (
                    (oi_val - prev_oi_val)
                    if oi_val is not None and prev_oi_val is not None
                    else _to_int_or_none(leg.get("oi_change"))
                )
                legs.append(
                    ParsedOptionLeg(
                        strike_price=strike_dec,
                        option_type=opt_type,  # type: ignore[arg-type]
                        ltp=_to_decimal_or_none(leg.get("last_price"), allow_zero=False),
                        bid=_to_decimal_or_none(leg.get("top_bid_price"), allow_zero=False),
                        ask=_to_decimal_or_none(leg.get("top_ask_price"), allow_zero=False),
                        volume=_to_int_or_none(leg.get("volume")),
                        oi=oi_val,
                        oi_change=oi_change,
                        broker_iv=_to_decimal_or_none(
                            leg.get("implied_volatility"), allow_zero=False
                        ),
                        broker_delta=_to_decimal_or_none(greeks.get("delta")),
                        broker_gamma=_to_decimal_or_none(greeks.get("gamma")),
                        broker_theta=_to_decimal_or_none(greeks.get("theta")),
                        broker_vega=_to_decimal_or_none(greeks.get("vega")),
                    )
                )

    legs.sort(key=lambda item: (item.strike_price, item.option_type))
    return ParsedOptionChainSnapshot(
        underlying=underlying,
        expiry_date=expiry_date,
        spot_price=spot_price,
        snapshot_exchange_ts=now,
        received_ts=now,
        legs=legs,
        raw_payload=dict(payload),
    )


class DhanOptionChainClient:
    """Strictly READ-ONLY DhanHQ v2 Option Chain client enforcing 1 req / 3 sec."""

    def __init__(
        self,
        *,
        client_id: str,
        access_token: str,
        base_url: str = DHAN_OPTION_CHAIN_BASE_URL,
        min_interval_seconds: float = OPTION_CHAIN_MIN_INTERVAL_SECONDS,
        http_client: httpx.AsyncClient | None = None,
        monotonic_fn: Callable[[], float] = time.monotonic,
    ) -> None:
        self._client_id = client_id
        self._access_token = access_token
        self._base_url = base_url.rstrip("/")
        self._min_interval = min_interval_seconds
        self._http_client = http_client
        self._monotonic = monotonic_fn
        self._last_request_by_key: dict[str, float] = {}

    def _headers(self) -> dict[str, str]:
        return {
            "client-id": self._client_id,
            "access-token": self._access_token,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    async def _respect_rate_limit(self, key: str) -> None:
        last_ts = self._last_request_by_key.get(key)
        now = self._monotonic()
        if last_ts is not None:
            elapsed = now - last_ts
            if elapsed < self._min_interval:
                await asyncio.sleep(self._min_interval - elapsed)
        self._last_request_by_key[key] = self._monotonic()

    async def _post_json(
        self,
        *,
        path: str,
        body: dict[str, Any],
        rate_key: str,
        max_retries: int = 2,
    ) -> dict[str, Any]:
        owns_client = self._http_client is None
        client = self._http_client or httpx.AsyncClient(timeout=10.0)
        try:
            for attempt in range(max_retries + 1):
                await self._respect_rate_limit(rate_key)
                resp = await client.post(
                    f"{self._base_url}{path}",
                    headers=self._headers(),
                    json=body,
                )
                if resp.status_code == 429 or "RL001" in resp.text:
                    if attempt < max_retries:
                        await asyncio.sleep(self._min_interval * (attempt + 1))
                        continue
                    raise OptionChainRateLimitError(
                        f"DhanHQ option chain rate limit (RL001/429) on {path}."
                    )
                resp.raise_for_status()
                parsed = resp.json()
                return parsed if isinstance(parsed, dict) else {"data": parsed}
            raise OptionChainRateLimitError(f"Exhausted retries on {path}.")
        finally:
            if owns_client:
                await client.aclose()

    async def fetch_expiry_list(
        self, *, underlying_scrip: int, underlying_seg: str = "IDX_I"
    ) -> list[date]:
        payload = await self._post_json(
            path="/v2/optionchain/expirylist",
            body={"UnderlyingScrip": underlying_scrip, "UnderlyingSeg": underlying_seg},
            rate_key=f"expirylist:{underlying_scrip}",
        )
        raw_dates = payload.get("data", [])
        expiries: list[date] = []
        if isinstance(raw_dates, list):
            for item in raw_dates:
                try:
                    expiries.append(date.fromisoformat(str(item)))
                except ValueError:
                    continue
        return sorted(set(expiries))

    async def fetch_option_chain(
        self,
        *,
        underlying: Literal["NIFTY", "BANKNIFTY"],
        underlying_scrip: int,
        expiry_date: date,
        underlying_seg: str = "IDX_I",
    ) -> ParsedOptionChainSnapshot:
        payload = await self._post_json(
            path="/v2/optionchain",
            body={
                "UnderlyingScrip": underlying_scrip,
                "UnderlyingSeg": underlying_seg,
                "Expiry": expiry_date.isoformat(),
            },
            rate_key=f"chain:{underlying_scrip}:{expiry_date.isoformat()}",
        )
        return parse_dhan_option_chain_response(
            underlying=underlying,
            expiry_date=expiry_date,
            payload=payload,
        )
