"""Pure Black-Scholes pricing, Greeks, and implied volatility solver (P07-T01).

Strictly deterministic, zero I/O, and null-safe:
- Guards against T -> 0 (0DTE near close) and degenerate/non-positive inputs.
- Returns None cleanly instead of NaN, Inf, or fabricated 0 values.
- Quantizes outputs to 6 decimal places for PostgreSQL NUMERIC(9, 6) compatibility.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

OptionTypeStr = Literal["CE", "PE"]

_SQRT_2 = math.sqrt(2.0)
_SQRT_2PI = math.sqrt(2.0 * math.pi)
_MIN_TIME_YEARS = 1e-6  # ~31 seconds; avoids 0DTE division-by-zero blowup
_MIN_SIGMA = 1e-4
_MAX_SIGMA = 5.0
_GREEK_QUANT = Decimal("0.000001")
_PRICE_QUANT = Decimal("0.0001")


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / _SQRT_2))


def _norm_pdf(x: float) -> float:
    return math.exp(-0.5 * x * x) / _SQRT_2PI


def _q_greek(value: float) -> Decimal | None:
    if not math.isfinite(value):
        return None
    return Decimal(str(value)).quantize(_GREEK_QUANT)


def _q_price(value: float) -> Decimal | None:
    if not math.isfinite(value):
        return None
    return Decimal(str(value)).quantize(_PRICE_QUANT)


@dataclass(frozen=True, slots=True)
class BlackScholesGreeks:
    theoretical_price: Decimal | None
    iv: Decimal | None
    delta: Decimal | None
    gamma: Decimal | None
    theta: Decimal | None  # per calendar day
    vega: Decimal | None   # per 1% IV move


def black_scholes_price(
    *,
    spot: float,
    strike: float,
    time_to_expiry_years: float,
    rate: float,
    sigma: float,
    option_type: OptionTypeStr,
) -> float | None:
    """Compute European Black-Scholes option price; returns None for degenerate inputs."""
    if (
        spot <= 0.0
        or strike <= 0.0
        or time_to_expiry_years < _MIN_TIME_YEARS
        or sigma < _MIN_SIGMA
        or not (
            math.isfinite(spot)
            and math.isfinite(strike)
            and math.isfinite(time_to_expiry_years)
            and math.isfinite(rate)
            and math.isfinite(sigma)
        )
    ):
        return None

    sqrt_t = math.sqrt(time_to_expiry_years)
    d1 = (math.log(spot / strike) + (rate + 0.5 * sigma * sigma) * time_to_expiry_years) / (
        sigma * sqrt_t
    )
    d2 = d1 - sigma * sqrt_t
    disc = math.exp(-rate * time_to_expiry_years)

    if option_type == "CE":
        price = spot * _norm_cdf(d1) - strike * disc * _norm_cdf(d2)
    else:
        price = strike * disc * _norm_cdf(-d2) - spot * _norm_cdf(-d1)

    return price if math.isfinite(price) and price >= 0.0 else None


def solve_implied_volatility(
    *,
    market_price: float,
    spot: float,
    strike: float,
    time_to_expiry_years: float,
    rate: float,
    option_type: OptionTypeStr,
    tol: float = 1e-6,
    max_iter: int = 80,
) -> float | None:
    """Invert Black-Scholes for annualized implied volatility using safeguarded bisection.

    Returns None when time_to_expiry_years < floor, market_price violates no-arbitrage
    intrinsic bounds, or inputs are non-finite.
    """
    if (
        market_price <= 0.0
        or spot <= 0.0
        or strike <= 0.0
        or time_to_expiry_years < _MIN_TIME_YEARS
        or not (
            math.isfinite(market_price)
            and math.isfinite(spot)
            and math.isfinite(strike)
            and math.isfinite(time_to_expiry_years)
            and math.isfinite(rate)
        )
    ):
        return None

    disc = math.exp(-rate * time_to_expiry_years)
    intrinsic = (
        max(0.0, spot - strike * disc)
        if option_type == "CE"
        else max(0.0, strike * disc - spot)
    )
    upper_bound = spot if option_type == "CE" else strike * disc
    if market_price < intrinsic + 1e-8 or market_price >= upper_bound:
        return None

    low = _MIN_SIGMA
    high = _MAX_SIGMA
    p_low = black_scholes_price(
        spot=spot,
        strike=strike,
        time_to_expiry_years=time_to_expiry_years,
        rate=rate,
        sigma=low,
        option_type=option_type,
    )
    p_high = black_scholes_price(
        spot=spot,
        strike=strike,
        time_to_expiry_years=time_to_expiry_years,
        rate=rate,
        sigma=high,
        option_type=option_type,
    )
    if p_low is None or p_high is None or market_price < p_low or market_price > p_high:
        return None

    for _ in range(max_iter):
        mid = 0.5 * (low + high)
        p_mid = black_scholes_price(
            spot=spot,
            strike=strike,
            time_to_expiry_years=time_to_expiry_years,
            rate=rate,
            sigma=mid,
            option_type=option_type,
        )
        if p_mid is None:
            return None
        diff = p_mid - market_price
        if (high - low) <= tol or abs(diff) <= 1e-12:
            return mid
        if diff > 0.0:
            high = mid
        else:
            low = mid
    return 0.5 * (low + high)


def compute_black_scholes_greeks(
    *,
    spot: Decimal | None,
    strike: Decimal,
    time_to_expiry_years: float,
    option_type: OptionTypeStr,
    rate: float = 0.065,
    sigma: float | None = None,
    market_price: Decimal | None = None,
) -> BlackScholesGreeks:
    """Compute independent Black-Scholes IV and Greeks with strict None preservation."""
    if spot is None or spot <= Decimal("0") or strike <= Decimal("0"):
        return BlackScholesGreeks(None, None, None, None, None, None)

    if time_to_expiry_years < _MIN_TIME_YEARS:
        return BlackScholesGreeks(None, None, None, None, None, None)

    s = float(spot)
    k = float(strike)
    vol = sigma
    if vol is None and market_price is not None and market_price > Decimal("0"):
        vol = solve_implied_volatility(
            market_price=float(market_price),
            spot=s,
            strike=k,
            time_to_expiry_years=time_to_expiry_years,
            rate=rate,
            option_type=option_type,
        )

    if vol is None or vol < _MIN_SIGMA or not math.isfinite(vol):
        return BlackScholesGreeks(None, None, None, None, None, None)

    theo = black_scholes_price(
        spot=s,
        strike=k,
        time_to_expiry_years=time_to_expiry_years,
        rate=rate,
        sigma=vol,
        option_type=option_type,
    )
    if theo is None:
        return BlackScholesGreeks(None, None, None, None, None, None)

    sqrt_t = math.sqrt(time_to_expiry_years)
    d1 = (math.log(s / k) + (rate + 0.5 * vol * vol) * time_to_expiry_years) / (vol * sqrt_t)
    d2 = d1 - vol * sqrt_t
    pdf_d1 = _norm_pdf(d1)
    disc = math.exp(-rate * time_to_expiry_years)

    if option_type == "CE":
        delta = _norm_cdf(d1)
        theta_annual = -(s * pdf_d1 * vol) / (2.0 * sqrt_t) - rate * k * disc * _norm_cdf(d2)
    else:
        delta = _norm_cdf(d1) - 1.0
        theta_annual = -(s * pdf_d1 * vol) / (2.0 * sqrt_t) + rate * k * disc * _norm_cdf(-d2)

    gamma = pdf_d1 / (s * vol * sqrt_t)
    theta_daily = theta_annual / 365.0
    vega_per_pct = (s * pdf_d1 * sqrt_t) / 100.0

    return BlackScholesGreeks(
        theoretical_price=_q_price(theo),
        iv=_q_greek(vol),
        delta=_q_greek(delta),
        gamma=_q_greek(gamma),
        theta=_q_greek(theta_daily),
        vega=_q_greek(vega_per_pct),
    )
