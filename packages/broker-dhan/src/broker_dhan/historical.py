"""DhanHQ API v2 read-only Historical Data client (/v2/charts/historical & /intraday)."""

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import httpx

from broker_dhan.auth import DhanCredentials
from broker_dhan.rate_limiter import AsyncTokenBucket, DhanRateLimitError

DHAN_API_BASE_URL = "https://api.dhan.co"


@dataclass(frozen=True, slots=True)
class NormalizedCandle:
    security_id: str
    exchange_segment: str
    timeframe: str
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int | None
    open_interest: int | None
    candle_exchange_ts: datetime
    received_ts: datetime


def _opt_int(values: list[Any] | None, index: int) -> int | None:
    if values is None or index >= len(values):
        return None
    val = values[index]
    if val is None:
        return None
    return int(val)


def parse_dhan_chart_response(
    *,
    payload: dict[str, Any],
    security_id: str,
    exchange_segment: str,
    timeframe: str,
    received_ts: datetime,
) -> list[NormalizedCandle]:
    """Convert DhanHQ parallel-array chart JSON into exact-Decimal NormalizedCandles."""
    opens = payload.get("open") or []
    highs = payload.get("high") or []
    lows = payload.get("low") or []
    closes = payload.get("close") or []
    timestamps = payload.get("timestamp") or []
    volumes = payload.get("volume")
    ois = payload.get("open_interest")

    count = min(len(opens), len(highs), len(lows), len(closes), len(timestamps))
    candles: list[NormalizedCandle] = []
    for idx in range(count):
        candles.append(
            NormalizedCandle(
                security_id=security_id,
                exchange_segment=exchange_segment,
                timeframe=timeframe,
                open=Decimal(str(opens[idx])),
                high=Decimal(str(highs[idx])),
                low=Decimal(str(lows[idx])),
                close=Decimal(str(closes[idx])),
                volume=_opt_int(volumes, idx),
                open_interest=_opt_int(ois, idx),
                candle_exchange_ts=datetime.fromtimestamp(int(timestamps[idx]), tz=UTC),
                received_ts=received_ts,
            )
        )
    return candles


class DhanHistoricalClient:
    """Read-only DhanHQ v2 historical candle client with 5 req/sec rate limiting & RL001 backoff."""

    def __init__(
        self,
        credentials: DhanCredentials,
        *,
        base_url: str = DHAN_API_BASE_URL,
        rate_limiter: AsyncTokenBucket | None = None,
        http_client: httpx.AsyncClient | None = None,
        max_retries: int = 3,
    ) -> None:
        self._credentials = credentials
        self._base_url = base_url.rstrip("/")
        self._rate_limiter = rate_limiter or AsyncTokenBucket(rate_per_second=5.0, capacity=5)
        self._http_client = http_client
        self._max_retries = max_retries

    async def _post_with_retry(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        url = f"{self._base_url}{path}"
        owned_client = self._http_client is None
        client = self._http_client or httpx.AsyncClient(timeout=15.0)
        try:
            for attempt in range(self._max_retries + 1):
                await self._rate_limiter.acquire()
                response = await client.post(url, json=body, headers=self._credentials.headers())
                if response.status_code == 429:
                    if attempt >= self._max_retries:
                        raise DhanRateLimitError("DhanHQ HTTP 429 rate limit exceeded.")
                    await asyncio.sleep(0.5 * (2**attempt))
                    continue

                data: dict[str, Any] = response.json()
                if (
                    response.status_code >= 400
                    and data.get("errorType") == "RATE_LIMIT_ERROR"
                ):
                    if attempt >= self._max_retries:
                        raise DhanRateLimitError(str(data.get("errorMessage", "RL001")))
                    await asyncio.sleep(0.5 * (2**attempt))
                    continue

                response.raise_for_status()
                return data
            raise DhanRateLimitError("Exhausted retries on DhanHQ historical endpoint.")
        finally:
            if owned_client:
                await client.aclose()

    async def fetch_intraday(
        self,
        *,
        security_id: str,
        exchange_segment: str,
        instrument: str,
        interval: str,
        from_date: str,
        to_date: str,
        received_ts: datetime,
        include_oi: bool = True,
    ) -> tuple[dict[str, Any], list[NormalizedCandle]]:
        """Fetch intraday candles via POST /v2/charts/intraday and return (raw_json, candles)."""
        raw = await self._post_with_retry(
            "/v2/charts/intraday",
            {
                "securityId": security_id,
                "exchangeSegment": exchange_segment,
                "instrument": instrument,
                "interval": interval,
                "oi": include_oi,
                "fromDate": from_date,
                "toDate": to_date,
            },
        )
        candles = parse_dhan_chart_response(
            payload=raw,
            security_id=security_id,
            exchange_segment=exchange_segment,
            timeframe=f"{interval}m",
            received_ts=received_ts,
        )
        return raw, candles

    async def fetch_daily(
        self,
        *,
        security_id: str,
        exchange_segment: str,
        instrument: str,
        from_date: str,
        to_date: str,
        received_ts: datetime,
        include_oi: bool = True,
    ) -> tuple[dict[str, Any], list[NormalizedCandle]]:
        """Fetch daily candles via POST /v2/charts/historical and return (raw_json, candles)."""
        raw = await self._post_with_retry(
            "/v2/charts/historical",
            {
                "securityId": security_id,
                "exchangeSegment": exchange_segment,
                "instrument": instrument,
                "oi": include_oi,
                "fromDate": from_date,
                "toDate": to_date,
            },
        )
        candles = parse_dhan_chart_response(
            payload=raw,
            security_id=security_id,
            exchange_segment=exchange_segment,
            timeframe="1d",
            received_ts=received_ts,
        )
        return raw, candles
