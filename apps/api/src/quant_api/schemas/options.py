"""Pydantic schemas for Phase 7 Options Intelligence endpoints."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel

UnderlyingLiteral = Literal["NIFTY", "BANKNIFTY"]
OptionTypeLiteral = Literal["CE", "PE"]


class ExpiryListResponse(BaseModel):
    underlying: UnderlyingLiteral
    expiries: list[date]


class OptionContractQuoteView(BaseModel):
    strike_price: str
    option_type: OptionTypeLiteral
    ltp: str | None
    bid: str | None
    ask: str | None
    spread_pct: str | None
    volume: int | None
    oi: int | None
    oi_change: int | None
    iv: str | None
    delta: str | None
    gamma: str | None
    theta: str | None
    vega: str | None
    is_liquid: bool


class ExpiryRiskView(BaseModel):
    is_expiry_day: bool
    days_to_expiry: int
    is_past_square_off_cutoff: bool
    gamma_risk_elevated: bool
    note: str


class OptionChainResponse(BaseModel):
    underlying: UnderlyingLiteral
    expiry_date: date | None
    spot_price: str | None
    snapshot_exchange_ts: datetime | None
    received_ts: datetime | None
    atm_strike: str | None
    atm_straddle_price: str | None
    implied_move_pct: str | None
    pcr_oi: str | None
    pcr_volume: str | None
    max_pain_strike: str | None
    call_oi_wall: str | None
    put_oi_wall: str | None
    data_quality: str
    expiry_risk: ExpiryRiskView | None
    quotes: list[OptionContractQuoteView]


class BuyCandidateView(BaseModel):
    strike_price: str
    option_type: OptionTypeLiteral
    side: Literal["BUY"] = "BUY"
    product_type: Literal["INTRADAY"] = "INTRADAY"
    moneyness_bucket: Literal["near_itm", "atm", "near_otm"]
    ltp: str
    spread_pct: str
    oi: int
    volume: int
    iv: str | None
    delta: str | None
    score: str


class BuyCandidatesResponse(BaseModel):
    underlying: UnderlyingLiteral
    option_type: OptionTypeLiteral
    expiry_date: date | None
    spot_price: str | None
    data_quality: str
    candidates: list[BuyCandidateView]
