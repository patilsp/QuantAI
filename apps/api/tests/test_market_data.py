"""Phase 2 tests: DataQuality, DhanHQ CSV/WS/REST adapters, Parquet archival, and Market APIs."""

import struct
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import httpx
import polars as pl
import pytest
from httpx import ASGITransport, AsyncClient

from broker_dhan.auth import DhanCredentials, redact_dhan_url
from broker_dhan.historical import DhanHistoricalClient
from broker_dhan.instrument_master import parse_dhan_scrip_master_csv
from broker_dhan.rate_limiter import AsyncTokenBucket
from broker_dhan.websocket_feed import (
    build_subscription_frames,
    build_ws_url,
    parse_binary_packet,
)
from quant_api.cli.provision_owner import provision_owner_user
from quant_api.config import Settings
from quant_api.db.base import Base
from quant_api.db.models import FeedHealthEvent
from quant_api.db.session import DatabaseManager
from quant_api.factory import create_app
from quant_api.services.market_data import sync_instruments_to_db, upsert_candles_to_db
from quant_api.services.raw_parquet import RawMarketRecord, write_raw_records_parquet
from quant_core.data_quality import compute_clock_skew_ms, evaluate_data_quality
from quant_core.enums import DataQuality, FeedStatus, SessionPhase


class FixedClock:
    def __init__(self, dt: datetime) -> None:
        self._dt = dt

    def now_utc(self) -> datetime:
        return self._dt


class OfflineRedisManager:
    async def ping(self) -> tuple[bool, float | None, str | None]:
        return False, None, "redis_unreachable"

    async def close(self) -> None:
        return None


SAMPLE_DHAN_CSV = """SEM_EXM_EXCH_ID,SEGMENT,SEM_SMST_SECURITY_ID,UNDERLYING_SYMBOL,SEM_INSTRUMENT_NAME,SEM_TRADING_SYMBOL,SEM_EXPIRY_DATE,SEM_STRIKE_PRICE,SEM_OPTION_TYPE,SEM_LOT_UNITS,SEM_TICK_SIZE
NSE,I,13,NIFTY,INDEX,NIFTY 50,,0,,1,0.05
NSE,I,25,BANKNIFTY,INDEX,NIFTY BANK,,0,,1,0.05
NSE,I,21,INDIA VIX,INDEX,INDIA VIX,,0,,1,0.05
NSE,D,49001,NIFTY,OPTIDX,NIFTY-Dec2026-24500-CE,2026-12-03 14:30:00,24500.00,CE,75,0.05
NSE,D,49002,NIFTY,FUTIDX,NIFTY-Dec2026-FUT,2026-12-31 14:30:00,0,XX,75,0.05
NSE,D,49003,FINNIFTY,OPTIDX,FINNIFTY-Dec2026-23000-CE,2026-12-03 14:30:00,23000.00,CE,65,0.05
NSE,E,1333,HDFCBANK,EQUITY,HDFCBANK,,0,,1,0.05
"""


def test_data_quality_freshness_and_clock_skew() -> None:
    now = datetime(2026, 12, 1, 5, 0, 0, tzinfo=UTC)
    assert compute_clock_skew_ms(now - timedelta(milliseconds=250), now) == 250

    assert (
        evaluate_data_quality(
            now_utc=now,
            last_received_ts=now - timedelta(seconds=2),
            last_exchange_ts=now - timedelta(seconds=2),
            feed_status=FeedStatus.CONNECTED,
            session_phase=SessionPhase.OPEN,
        )
        is DataQuality.VALID
    )
    assert (
        evaluate_data_quality(
            now_utc=now,
            last_received_ts=now - timedelta(seconds=7),
            last_exchange_ts=now - timedelta(seconds=7),
            feed_status=FeedStatus.CONNECTED,
            session_phase=SessionPhase.OPEN,
        )
        is DataQuality.DELAYED
    )
    assert (
        evaluate_data_quality(
            now_utc=now,
            last_received_ts=now - timedelta(seconds=20),
            last_exchange_ts=now - timedelta(seconds=20),
            feed_status=FeedStatus.CONNECTED,
            session_phase=SessionPhase.OPEN,
        )
        is DataQuality.STALE
    )
    assert (
        evaluate_data_quality(
            now_utc=now,
            last_received_ts=None,
            last_exchange_ts=None,
            feed_status=FeedStatus.DISCONNECTED,
            session_phase=SessionPhase.OPEN,
        )
        is DataQuality.UNKNOWN
    )


def test_dhan_credentials_redaction_and_ws_batching() -> None:
    creds = DhanCredentials(client_id="1100998877", access_token="super_secret_token_value")
    assert "super_secret_token_value" not in repr(creds)
    assert "1100998877" not in repr(creds)

    raw_url = build_ws_url(creds)
    safe_url = redact_dhan_url(raw_url)
    assert "super_secret_token_value" not in safe_url
    assert "1100998877" not in safe_url
    assert "REDACTED" in safe_url

    instruments = [("NSE_FNO", str(50000 + i)) for i in range(250)]
    frames = build_subscription_frames(instruments, request_code=15)
    assert [f["InstrumentCount"] for f in frames] == [100, 100, 50]


def test_parse_dhan_scrip_master_filters_strictly_to_nifty_banknifty_indiavix() -> None:
    parsed = parse_dhan_scrip_master_csv(SAMPLE_DHAN_CSV)
    assert len(parsed) == 4
    by_id = {p.security_id: p for p in parsed}
    assert set(by_id.keys()) == {"13", "25", "21", "49001"}
    assert by_id["49001"].option_type == "CE"
    assert by_id["49001"].strike_price == Decimal("24500.00")
    assert by_id["49001"].lot_size == 75
    assert by_id["13"].strike_price is None


def test_parse_binary_ws_ticker_and_quote_packets() -> None:
    rx = datetime(2026, 12, 1, 5, 0, 1, tzinfo=UTC)
    ltt_epoch = int(datetime(2026, 12, 1, 5, 0, 0, tzinfo=UTC).timestamp())

    # Ticker packet: code=2, len=16, seg=0 (IDX_I), sec_id=13, ltp=24512.5, ltt=ltt_epoch
    ticker_bytes = struct.pack("<BHBIfI", 2, 16, 0, 13, 24512.5, ltt_epoch)
    pkt = parse_binary_packet(ticker_bytes, rx)
    assert pkt.exchange_segment == "IDX_I"
    assert pkt.security_id == "13"
    assert pkt.ltp == Decimal("24512.5000")
    assert pkt.volume is None

    # Quote packet: code=4, seg=2 (NSE_FNO), sec_id=49001, volume=0 -> None (never 0)
    quote_bytes = struct.pack(
        "<BHBIfHIfIffff",
        4,
        50,
        2,
        49001,
        142.25,
        75,
        ltt_epoch,
        140.0,
        0,
        140.0,
        145.0,
        135.0,
        141.0,
    )
    qpkt = parse_binary_packet(quote_bytes, rx)
    assert qpkt.exchange_segment == "NSE_FNO"
    assert qpkt.ltp == Decimal("142.2500")
    assert qpkt.volume is None


async def test_dhan_historical_client_retries_rl001_and_preserves_null_volume() -> None:
    attempts = 0
    bar_ts = int(datetime(2026, 12, 1, 4, 0, 0, tzinfo=UTC).timestamp())

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(
                400,
                json={
                    "status": "failure",
                    "errorType": "RATE_LIMIT_ERROR",
                    "errorCode": "RL001",
                    "errorMessage": "Too many requests",
                },
            )
        return httpx.Response(
            200,
            json={
                "open": [24500.25],
                "high": [24520.50],
                "low": [24490.00],
                "close": [24515.75],
                "timestamp": [bar_ts],
                "volume": [None],
                "open_interest": [None],
            },
        )

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as http_client:
        client = DhanHistoricalClient(
            DhanCredentials(client_id="cid", access_token="tok"),
            rate_limiter=AsyncTokenBucket(rate_per_second=100.0, capacity=10),
            http_client=http_client,
        )
        rx = datetime(2026, 12, 1, 5, 0, 0, tzinfo=UTC)
        _raw, candles = await client.fetch_intraday(
            security_id="13",
            exchange_segment="IDX_I",
            instrument="INDEX",
            interval="5",
            from_date="2026-12-01",
            to_date="2026-12-01",
            received_ts=rx,
        )

    assert attempts == 2
    assert len(candles) == 1
    assert candles[0].close == Decimal("24515.75")
    assert candles[0].volume is None
    assert candles[0].open_interest is None


def test_raw_parquet_archival_round_trip(tmp_path: Path) -> None:
    rx = datetime(2026, 12, 1, 5, 0, 0, tzinfo=UTC)
    out_path = write_raw_records_parquet(
        [
            RawMarketRecord(
                received_ts=rx,
                payload_type="ws_binary_tick",
                raw_bytes=b"\x02\x10\x00\x00",
            )
        ],
        base_dir=tmp_path,
    )
    assert out_path is not None
    assert "date=2026-12-01" in str(out_path)
    df = pl.read_parquet(out_path)
    assert df.height == 1
    assert df["source"][0] == "dhanhq_v2"
    assert df["raw_bytes"][0] == b"\x02\x10\x00\x00"


@pytest.fixture
async def market_api_env() -> AsyncIterator[tuple[AsyncClient, DatabaseManager]]:
    db_manager = DatabaseManager("sqlite+aiosqlite:///:memory:")
    async with db_manager.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    clock = FixedClock(datetime(2026, 12, 1, 5, 0, 0, tzinfo=UTC))
    settings = Settings(
        quant_env="test",
        quant_log_format="console",
        quant_log_level="WARNING",
    )
    app = create_app(
        settings=settings,
        db_manager=db_manager,
        redis_manager=OfflineRedisManager(),  # type: ignore[arg-type]
        clock=clock,
    )

    async for session in db_manager.session():
        await provision_owner_user(
            db=session,
            email="owner@quant.in",
            display_name="Owner",
            password="OwnerStrongPassword!123",
        )
        parsed = parse_dhan_scrip_master_csv(SAMPLE_DHAN_CSV)
        inserted = await sync_instruments_to_db(
            db=session, instruments=parsed, valid_from=date(2026, 12, 1)
        )
        assert inserted == 4
        # Idempotent second sync inserts 0
        assert (
            await sync_instruments_to_db(
                db=session, instruments=parsed, valid_from=date(2026, 12, 1)
            )
            == 0
        )
        session.add(
            FeedHealthEvent(
                feed_status=FeedStatus.CONNECTED.value,
                data_quality=DataQuality.VALID.value,
                clock_skew_ms=120,
                reconnect_count=0,
                details_json={},
                occurred_at=datetime(2026, 12, 1, 4, 59, 58, tzinfo=UTC),
            )
        )
        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        yield client, db_manager

    await db_manager.dispose()


async def test_market_data_endpoints_and_dhan_token_vault(
    market_api_env: tuple[AsyncClient, DatabaseManager],
) -> None:
    client, db_manager = market_api_env

    # Feed status works and sets X-Data-Quality header
    status_res = await client.get("/api/v1/market/feed/status")
    assert status_res.status_code == 200
    assert status_res.headers["x-data-quality"] == "valid"
    assert status_res.json()["dhan_token_configured"] is False

    # Owner logs in and stores encrypted DhanHQ token (never echoed back)
    await client.post(
        "/api/v1/auth/login",
        json={"email": "owner@quant.in", "password": "OwnerStrongPassword!123"},
    )
    tok_res = await client.post(
        "/api/v1/admin/dhan/token",
        json={
            "client_id": "1100998877",
            "access_token": "real_dhan_access_token_never_echoed_123456",
            "ttl_hours": 24,
        },
    )
    assert tok_res.status_code == 200
    assert "real_dhan_access_token_never_echoed_123456" not in tok_res.text
    assert tok_res.json()["configured"] is True

    # List NIFTY instruments
    inst_res = await client.get("/api/v1/market/instruments?underlying=NIFTY")
    assert inst_res.status_code == 200
    items = inst_res.json()["items"]
    assert len(items) == 2
    nifty_id = items[0]["id"]

    # Upsert candle with volume=None and verify API preserves null + X-Data-Quality
    from uuid import UUID

    from broker_dhan.historical import NormalizedCandle

    async for session in db_manager.session():
        await upsert_candles_to_db(
            db=session,
            instrument_id=UUID(nifty_id),
            candles=[
                NormalizedCandle(
                    security_id="13",
                    exchange_segment="IDX_I",
                    timeframe="5m",
                    open=Decimal("24500.0000"),
                    high=Decimal("24520.0000"),
                    low=Decimal("24495.0000"),
                    close=Decimal("24510.5000"),
                    volume=None,
                    open_interest=None,
                    candle_exchange_ts=datetime(2026, 12, 1, 4, 55, 0, tzinfo=UTC),
                    received_ts=datetime(2026, 12, 1, 4, 55, 1, tzinfo=UTC),
                )
            ],
        )
        await session.commit()

    candle_res = await client.get(f"/api/v1/market/candles?instrument_id={nifty_id}&timeframe=5m")
    assert candle_res.status_code == 200
    assert candle_res.headers["x-data-quality"] == "valid"
    bars = candle_res.json()["items"]
    assert len(bars) == 1
    assert bars[0]["volume"] is None
    assert Decimal(bars[0]["close"]) == Decimal("24510.5000")
