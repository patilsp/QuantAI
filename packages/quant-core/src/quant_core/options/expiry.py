"""Expiry-day (0DTE) and NSE intraday square-off cutoff awareness (P07-T02)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time

from quant_core.clock import to_ist

NSE_INTRADAY_SQUARE_OFF_IST = time(15, 15)
NSE_MARKET_CLOSE_IST = time(15, 30)


@dataclass(frozen=True, slots=True)
class ExpiryRiskContext:
    is_expiry_day: bool
    days_to_expiry: int
    is_past_square_off_cutoff: bool
    gamma_risk_elevated: bool
    note: str


def compute_time_to_expiry_years(*, now_utc: datetime, expiry_date: date) -> float:
    """Compute remaining time to 15:30 IST on expiry_date in years (clamped >= 0)."""
    now_ist = to_ist(now_utc)
    expiry_ist = datetime.combine(expiry_date, NSE_MARKET_CLOSE_IST, tzinfo=now_ist.tzinfo)
    delta_seconds = (expiry_ist - now_ist).total_seconds()
    if delta_seconds <= 0.0:
        return 0.0
    return delta_seconds / (365.0 * 24.0 * 3600.0)


def assess_expiry_risk(*, now_utc: datetime, expiry_date: date) -> ExpiryRiskContext:
    now_ist = to_ist(now_utc)
    dte = (expiry_date - now_ist.date()).days
    is_0dte = dte == 0
    past_cutoff = now_ist.time() >= NSE_INTRADAY_SQUARE_OFF_IST
    gamma_elevated = is_0dte or dte == 1

    if is_0dte and past_cutoff:
        note = "0DTE past 15:15 IST square-off cutoff; avoid new intraday option buying."
    elif is_0dte:
        note = "0DTE Expiry Day: elevated gamma and rapid theta decay."
    elif past_cutoff:
        note = "Past 15:15 IST intraday square-off window."
    else:
        note = f"{max(dte, 0)} day(s) to expiry."

    return ExpiryRiskContext(
        is_expiry_day=is_0dte,
        days_to_expiry=dte,
        is_past_square_off_cutoff=past_cutoff,
        gamma_risk_elevated=gamma_elevated,
        note=note,
    )
