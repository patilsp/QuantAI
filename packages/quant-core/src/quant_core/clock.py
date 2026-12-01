"""Injectable UTC/IST clock and NSE equity derivatives session phase helper."""

from datetime import UTC, datetime, time
from typing import Protocol
from zoneinfo import ZoneInfo

from quant_core.enums import SessionPhase

IST = ZoneInfo("Asia/Kolkata")

_PRE_OPEN_START = time(9, 0)
_MARKET_OPEN = time(9, 15)
_CLOSING_START = time(15, 15)
_MARKET_CLOSE = time(15, 30)


class MarketClock(Protocol):
    """Protocol for injectable clocks so deterministic code never calls datetime.now()."""

    def now_utc(self) -> datetime: ...


class SystemClock:
    """Default wall-clock implementation returning timezone-aware UTC datetimes."""

    def now_utc(self) -> datetime:
        return datetime.now(tz=UTC)


def to_ist(utc_dt: datetime) -> datetime:
    """Convert a timezone-aware datetime to Asia/Kolkata."""
    if utc_dt.tzinfo is None:
        raise ValueError("Naive datetime is forbidden; pass a timezone-aware UTC datetime.")
    return utc_dt.astimezone(IST)


def get_nse_session_phase(utc_dt: datetime) -> SessionPhase:
    """Determine the NSE F&O session phase from a timezone-aware UTC instant.

    Note: Exchange holiday calendar lookup is deferred to Phase 2; weekends
    always evaluate as CLOSED.
    """
    ist_dt = to_ist(utc_dt)
    if ist_dt.weekday() >= 5:
        return SessionPhase.CLOSED

    local_time = ist_dt.time()
    if _PRE_OPEN_START <= local_time < _MARKET_OPEN:
        return SessionPhase.PRE_OPEN
    if _MARKET_OPEN <= local_time < _CLOSING_START:
        return SessionPhase.OPEN
    if _CLOSING_START <= local_time < _MARKET_CLOSE:
        return SessionPhase.CLOSING
    return SessionPhase.CLOSED
