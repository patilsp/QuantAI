"""DhanHQ API v2 Instrument Master parser filtered strictly to NIFTY, BANKNIFTY, and INDIAVIX."""

import csv
import io
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

import httpx

DHAN_SCRIP_MASTER_DETAILED_URL = "https://images.dhan.co/api-data/api-scrip-master-detailed.csv"

_ALLOWED_UNDERLYINGS = frozenset({"NIFTY", "BANKNIFTY", "INDIAVIX"})
_ALLOWED_OPTION_TYPES = frozenset({"CE", "PE"})
_ALLOWED_SEGMENTS = frozenset({"IDX_I", "NSE_FNO"})


@dataclass(frozen=True, slots=True)
class ParsedInstrument:
    exchange: str
    segment: str
    security_id: str
    underlying: str
    instrument_type: str
    trading_symbol: str
    expiry_date: date | None
    strike_price: Decimal | None
    option_type: str | None
    lot_size: int | None
    tick_size: Decimal | None


def _parse_decimal(raw: str | None) -> Decimal | None:
    if raw is None:
        return None
    cleaned = raw.strip()
    if not cleaned or cleaned in {"NA", "N/A", "null", "-"}:
        return None
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return None


def _parse_int(raw: str | None) -> int | None:
    dec = _parse_decimal(raw)
    if dec is None:
        return None
    return int(dec)


def _parse_date(raw: str | None) -> date | None:
    if raw is None:
        return None
    cleaned = raw.strip()
    if not cleaned or cleaned in {"NA", "N/A", "0001-01-01"}:
        return None
    # Dhan detailed CSV may include 'YYYY-MM-DD' or 'YYYY-MM-DD HH:MM:SS'
    date_part = cleaned.split(" ")[0]
    try:
        return date.fromisoformat(date_part)
    except ValueError:
        return None


def _normalize_underlying(row: dict[str, str]) -> str | None:
    symbol = (row.get("UNDERLYING_SYMBOL") or row.get("SEM_TRADING_SYMBOL") or "").strip().upper()
    if symbol in {"NIFTY", "NIFTY 50"}:
        return "NIFTY"
    if symbol in {"BANKNIFTY", "NIFTY BANK"}:
        return "BANKNIFTY"
    if symbol in {"INDIA VIX", "INDIAVIX"}:
        return "INDIAVIX"
    return None


def parse_dhan_scrip_master_csv(csv_text: str) -> list[ParsedInstrument]:
    """Parse DhanHQ detailed scrip master CSV and retain only NIFTY, BANKNIFTY, and INDIAVIX.

    For NSE_FNO, only CE/PE option contracts (OPTIDX) are retained — futures are excluded.
    """
    reader = csv.DictReader(io.StringIO(csv_text))
    results: list[ParsedInstrument] = []

    for row in reader:
        exchange = (row.get("SEM_EXM_EXCH_ID") or row.get("EXCH_ID") or "").strip().upper()
        segment = (row.get("SEGMENT") or row.get("SEM_SEGMENT") or "").strip().upper()
        if segment == "I":
            segment = "IDX_I"
        elif segment == "D":
            segment = "NSE_FNO"

        if segment not in _ALLOWED_SEGMENTS:
            continue

        underlying = _normalize_underlying(row)
        if underlying not in _ALLOWED_UNDERLYINGS:
            continue

        security_id = (row.get("SEM_SMST_SECURITY_ID") or row.get("SECURITY_ID") or "").strip()
        if not security_id:
            continue

        instrument_type = (
            (row.get("SEM_INSTRUMENT_NAME") or row.get("INSTRUMENT") or "").strip().upper()
        )
        option_type_raw = (
            (row.get("SEM_OPTION_TYPE") or row.get("OPTION_TYPE") or "").strip().upper()
        )
        option_type = option_type_raw if option_type_raw in _ALLOWED_OPTION_TYPES else None

        # Enforce options-only in NSE_FNO (exclude FUTIDX)
        if segment == "NSE_FNO" and (
            underlying == "INDIAVIX" or option_type is None or instrument_type != "OPTIDX"
        ):
            continue

        trading_symbol = (
            row.get("SEM_TRADING_SYMBOL") or row.get("SYMBOL_NAME") or underlying
        ).strip()
        expiry_date = _parse_date(row.get("SEM_EXPIRY_DATE") or row.get("SM_EXPIRY_DATE"))
        strike_raw = _parse_decimal(row.get("SEM_STRIKE_PRICE") or row.get("STRIKE_PRICE"))
        strike_price = (
            strike_raw if (strike_raw is not None and strike_raw > Decimal("0")) else None
        )
        lot_size = _parse_int(row.get("SEM_LOT_UNITS") or row.get("LOT_SIZE"))
        tick_size = _parse_decimal(row.get("SEM_TICK_SIZE") or row.get("TICK_SIZE"))

        results.append(
            ParsedInstrument(
                exchange=exchange or "NSE",
                segment=segment,
                security_id=security_id,
                underlying=underlying,
                instrument_type=instrument_type or ("INDEX" if segment == "IDX_I" else "OPTIDX"),
                trading_symbol=trading_symbol,
                expiry_date=expiry_date,
                strike_price=strike_price,
                option_type=option_type,
                lot_size=lot_size if (lot_size is not None and lot_size > 0) else None,
                tick_size=tick_size
                if (tick_size is not None and tick_size > Decimal("0"))
                else None,
            )
        )

    return results


async def fetch_dhan_scrip_master_csv(
    *,
    url: str = DHAN_SCRIP_MASTER_DETAILED_URL,
    timeout_seconds: float = 30.0,
) -> str:
    """Download the official DhanHQ detailed scrip master CSV."""
    async with httpx.AsyncClient(timeout=timeout_seconds) as client:
        response = await client.get(url)
        response.raise_for_status()
        return response.text
