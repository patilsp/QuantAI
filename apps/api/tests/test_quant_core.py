"""Unit and property-based tests for packages/quant-core."""

from datetime import UTC, datetime

import numpy as np
import polars as pl
import pytest
from hypothesis import given
from hypothesis import strategies as st
from scipy import stats

from quant_core.clock import get_nse_session_phase, to_ist
from quant_core.enums import Instrument, SessionPhase
from quant_core.instruments import UnsupportedInstrumentError, validate_tradeable_instrument


def test_validate_tradeable_instrument_accepts_nifty_and_banknifty() -> None:
    assert validate_tradeable_instrument("nifty") is Instrument.NIFTY
    assert validate_tradeable_instrument("BANKNIFTY") is Instrument.BANKNIFTY


@pytest.mark.parametrize("symbol", ["INDIAVIX", "FINNIFTY", "RELIANCE", "", "BTCUSD"])
def test_validate_tradeable_instrument_rejects_disallowed(symbol: str) -> None:
    with pytest.raises(UnsupportedInstrumentError):
        validate_tradeable_instrument(symbol)


def test_nse_session_phase_transitions_ist() -> None:
    # Tuesday 2026-12-01:
    # 03:35 UTC == 09:05 IST (PRE_OPEN)
    assert get_nse_session_phase(datetime(2026, 12, 1, 3, 35, tzinfo=UTC)) is SessionPhase.PRE_OPEN
    # 04:00 UTC == 09:30 IST (OPEN)
    assert get_nse_session_phase(datetime(2026, 12, 1, 4, 0, tzinfo=UTC)) is SessionPhase.OPEN
    # 09:50 UTC == 15:20 IST (CLOSING)
    assert get_nse_session_phase(datetime(2026, 12, 1, 9, 50, tzinfo=UTC)) is SessionPhase.CLOSING
    # 10:05 UTC == 15:35 IST (CLOSED)
    assert get_nse_session_phase(datetime(2026, 12, 1, 10, 5, tzinfo=UTC)) is SessionPhase.CLOSED
    # Sunday 2026-12-06 05:00 UTC == 10:30 IST (CLOSED - weekend)
    assert get_nse_session_phase(datetime(2026, 12, 6, 5, 0, tzinfo=UTC)) is SessionPhase.CLOSED


def test_to_ist_rejects_naive_datetime() -> None:
    with pytest.raises(ValueError, match="Naive datetime"):
        to_ist(datetime(2026, 12, 1, 5, 0))


@given(st.text(min_size=1, max_size=20))
def test_property_instrument_allowlist_never_accepts_arbitrary_strings(raw: str) -> None:
    normalized = raw.strip().upper()
    if normalized in {"NIFTY", "BANKNIFTY"}:
        assert validate_tradeable_instrument(raw) in {Instrument.NIFTY, Instrument.BANKNIFTY}
    else:
        with pytest.raises(UnsupportedInstrumentError):
            validate_tradeable_instrument(raw)


def test_quant_computing_baseline_imports_and_null_preservation() -> None:
    """Verify NumPy, Polars, and SciPy work and missing values stay null (never 0)."""
    df = pl.DataFrame({"oi": [12500, None, 0]})
    assert df["oi"].null_count() == 1
    assert df["oi"].to_list() == [12500, None, 0]

    arr = np.array([1.0, 2.0, 3.0], dtype=np.float64)
    assert float(np.mean(arr)) == pytest.approx(2.0)
    assert float(stats.norm.cdf(0.0)) == pytest.approx(0.5)
