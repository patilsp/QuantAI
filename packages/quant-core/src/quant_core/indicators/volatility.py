"""Pure deterministic ATR and Wilder RSI calculators (warm-up bars return None)."""

from decimal import ROUND_HALF_UP, Decimal

from quant_core.indicators.market_structure import Bar

_PRICE_QUANT = Decimal("0.0001")
_PCT_QUANT = Decimal("0.01")
_HUNDRED = Decimal("100")


def compute_atr(bars: list[Bar], period: int = 14) -> list[Decimal | None]:
    """Compute Wilder's Average True Range; returns None until `period` bars exist."""
    if period < 1:
        raise ValueError("period must be >= 1.")
    if not bars:
        return []

    ordered = sorted(bars, key=lambda b: b.exchange_ts)
    true_ranges: list[Decimal] = []
    for idx, bar in enumerate(ordered):
        if idx == 0:
            tr = bar.high - bar.low
        else:
            prev_close = ordered[idx - 1].close
            tr = max(
                bar.high - bar.low,
                abs(bar.high - prev_close),
                abs(bar.low - prev_close),
            )
        true_ranges.append(tr)

    if len(true_ranges) < period:
        return [None] * len(true_ranges)

    out: list[Decimal | None] = [None] * (period - 1)
    atr = sum(true_ranges[:period], Decimal("0")) / Decimal(period)
    out.append(atr.quantize(_PRICE_QUANT, rounding=ROUND_HALF_UP))

    period_dec = Decimal(period)
    prev_weight = Decimal(period - 1)
    for tr in true_ranges[period:]:
        atr = ((atr * prev_weight) + tr) / period_dec
        out.append(atr.quantize(_PRICE_QUANT, rounding=ROUND_HALF_UP))
    return out


def compute_rsi(closes: list[Decimal], period: int = 14) -> list[Decimal | None]:
    """Compute Wilder's Relative Strength Index (0–100); returns None for warm-up bars."""
    if period < 1:
        raise ValueError("period must be >= 1.")
    if len(closes) <= period:
        return [None] * len(closes)

    gains: list[Decimal] = []
    losses: list[Decimal] = []
    for idx in range(1, len(closes)):
        delta = closes[idx] - closes[idx - 1]
        gains.append(delta if delta > Decimal("0") else Decimal("0"))
        losses.append(-delta if delta < Decimal("0") else Decimal("0"))

    out: list[Decimal | None] = [None] * period
    avg_gain = sum(gains[:period], Decimal("0")) / Decimal(period)
    avg_loss = sum(losses[:period], Decimal("0")) / Decimal(period)

    def _rsi_from_avgs(g: Decimal, l_val: Decimal) -> Decimal:
        if l_val == Decimal("0"):
            return _HUNDRED if g > Decimal("0") else Decimal("50.00")
        rs = g / l_val
        val = _HUNDRED - (_HUNDRED / (Decimal("1") + rs))
        return val.quantize(_PCT_QUANT, rounding=ROUND_HALF_UP)

    out.append(_rsi_from_avgs(avg_gain, avg_loss))
    period_dec = Decimal(period)
    prev_weight = Decimal(period - 1)
    for idx in range(period, len(gains)):
        avg_gain = ((avg_gain * prev_weight) + gains[idx]) / period_dec
        avg_loss = ((avg_loss * prev_weight) + losses[idx]) / period_dec
        out.append(_rsi_from_avgs(avg_gain, avg_loss))
    return out
