"""Strict instrument allowlist enforcement for Quant AI."""

from quant_core.enums import Instrument

TRADEABLE_INSTRUMENTS: frozenset[Instrument] = frozenset(
    {Instrument.NIFTY, Instrument.BANKNIFTY}
)
CONTEXT_ONLY_INSTRUMENTS: frozenset[Instrument] = frozenset({Instrument.INDIAVIX})


class UnsupportedInstrumentError(ValueError):
    """Raised when an instrument outside the NIFTY/BANKNIFTY allowlist is requested."""

    code: str = "UNSUPPORTED_INSTRUMENT"

    def __init__(self, symbol: str) -> None:
        super().__init__(
            f"Instrument '{symbol}' is not tradeable. Allowed: NIFTY, BANKNIFTY."
        )
        self.symbol = symbol


def validate_tradeable_instrument(symbol: str | Instrument) -> Instrument:
    """Validate that a symbol is in the tradeable NIFTY/BANKNIFTY allowlist."""
    raw = symbol.value if isinstance(symbol, Instrument) else symbol.strip().upper()
    try:
        instrument = Instrument(raw)
    except ValueError as exc:
        raise UnsupportedInstrumentError(raw) from exc

    if instrument not in TRADEABLE_INSTRUMENTS:
        raise UnsupportedInstrumentError(raw)
    return instrument
