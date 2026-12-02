"""Pure deterministic SMA and EMA calculators in exact Decimal (warm-up bars return None)."""

from decimal import ROUND_HALF_UP, Decimal

_QUANT = Decimal("0.0001")


def compute_sma(values: list[Decimal], period: int) -> list[Decimal | None]:
    """Compute Simple Moving Average; returns None for indices < period - 1."""
    if period < 1:
        raise ValueError("period must be >= 1.")
    out: list[Decimal | None] = []
    running_sum = Decimal("0")
    for idx, val in enumerate(values):
        running_sum += val
        if idx >= period:
            running_sum -= values[idx - period]
        if idx < period - 1:
            out.append(None)
        else:
            out.append((running_sum / Decimal(period)).quantize(_QUANT, rounding=ROUND_HALF_UP))
    return out


def compute_ema(values: list[Decimal], period: int) -> list[Decimal | None]:
    """Compute Exponential Moving Average seeded with first `period` SMA; warm-up returns None."""
    if period < 1:
        raise ValueError("period must be >= 1.")
    if not values:
        return []
    if len(values) < period:
        return [None] * len(values)

    multiplier = Decimal("2") / Decimal(period + 1)
    out: list[Decimal | None] = [None] * (period - 1)
    ema = sum(values[:period], Decimal("0")) / Decimal(period)
    out.append(ema.quantize(_QUANT, rounding=ROUND_HALF_UP))

    for val in values[period:]:
        ema = (val - ema) * multiplier + ema
        out.append(ema.quantize(_QUANT, rounding=ROUND_HALF_UP))
    return out
