"""Immutable historical Parquet dataset catalog & SHA-256 verifier (P08-T01).

Fails loudly with DatasetGapError / DatasetIntegrityError on missing ranges or
manifest checksum mismatches — never silently interpolates or fabricates bars.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Literal

import polars as pl


class DatasetGapError(ValueError):
    """Raised when a requested historical date range is missing or incomplete."""

    code = "DATASET_GAP_ERROR"


class DatasetIntegrityError(ValueError):
    """Raised when a Parquet file fails SHA-256 manifest verification."""

    code = "DATASET_INTEGRITY_ERROR"


@dataclass(frozen=True, slots=True)
class OptionBar:
    exchange_ts: datetime
    instrument: Literal["NIFTY", "BANKNIFTY"]
    option_type: Literal["CE", "PE"]
    strike_price: Decimal
    expiry_date: str  # ISO YYYY-MM-DD
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    bid: Decimal | None = None
    ask: Decimal | None = None
    volume: int | None = None
    vwap: Decimal | None = None


def compute_file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_dataset_manifest(*, parquet_path: Path, expected_sha256: str) -> None:
    if not parquet_path.exists():
        raise DatasetGapError(f"Historical Parquet dataset missing at '{parquet_path}'.")
    actual = compute_file_sha256(parquet_path)
    if actual.lower() != expected_sha256.strip().lower():
        raise DatasetIntegrityError(
            f"Manifest SHA-256 mismatch for '{parquet_path}': "
            f"expected {expected_sha256}, got {actual}."
        )


def load_causal_option_bars(
    *,
    parquet_path: Path,
    expected_sha256: str | None = None,
    from_utc: datetime | None = None,
    to_utc: datetime | None = None,
    max_gap_minutes: int | None = None,
) -> list[OptionBar]:
    """Load option bars via Polars, verify manifest/range, and sort by exchange_ts."""
    if not parquet_path.exists():
        raise DatasetGapError(f"Historical Parquet dataset missing at '{parquet_path}'.")
    if expected_sha256 is not None:
        verify_dataset_manifest(parquet_path=parquet_path, expected_sha256=expected_sha256)

    lf = pl.scan_parquet(parquet_path)
    if from_utc is not None:
        lf = lf.filter(pl.col("exchange_ts") >= from_utc)
    if to_utc is not None:
        lf = lf.filter(pl.col("exchange_ts") <= to_utc)

    df = lf.sort("exchange_ts").collect()
    if df.is_empty():
        raise DatasetGapError("No historical bars found in requested date range.")

    bars: list[OptionBar] = []
    for row in df.iter_rows(named=True):
        inst = str(row["instrument"]).upper()
        opt = str(row["option_type"]).upper()
        if inst not in ("NIFTY", "BANKNIFTY") or opt not in ("CE", "PE"):
            raise ValueError(f"Unsupported instrument/option_type in dataset: {inst}/{opt}")
        bars.append(
            OptionBar(
                exchange_ts=row["exchange_ts"],
                instrument=inst,  # type: ignore[arg-type]
                option_type=opt,  # type: ignore[arg-type]
                strike_price=Decimal(str(row["strike_price"])),
                expiry_date=str(row["expiry_date"]),
                open=Decimal(str(row["open"])),
                high=Decimal(str(row["high"])),
                low=Decimal(str(row["low"])),
                close=Decimal(str(row["close"])),
                bid=Decimal(str(row["bid"])) if row.get("bid") is not None else None,
                ask=Decimal(str(row["ask"])) if row.get("ask") is not None else None,
                volume=int(row["volume"]) if row.get("volume") is not None else None,
                vwap=Decimal(str(row["vwap"])) if row.get("vwap") is not None else None,
            )
        )

    if (
        from_utc is not None
        and bars[0].exchange_ts > from_utc
        and (bars[0].exchange_ts - from_utc).total_seconds() > 86400
    ):
        raise DatasetGapError(
            f"Dataset starts at {bars[0].exchange_ts.isoformat()}, "
            f"after requested {from_utc.isoformat()}."
        )
    if (
        to_utc is not None
        and bars[-1].exchange_ts < to_utc
        and (to_utc - bars[-1].exchange_ts).total_seconds() > 86400
    ):
        raise DatasetGapError(
            f"Dataset ends at {bars[-1].exchange_ts.isoformat()}, "
            f"before requested {to_utc.isoformat()}."
        )

    if max_gap_minutes is not None:
        for prev, curr in zip(bars, bars[1:], strict=False):
            if prev.exchange_ts.date() == curr.exchange_ts.date():
                gap_min = (curr.exchange_ts - prev.exchange_ts).total_seconds() / 60.0
                if gap_min > max_gap_minutes:
                    raise DatasetGapError(
                        f"Intraday bar gap of {gap_min:.1f}m exceeds cap ({max_gap_minutes}m) "
                        f"between {prev.exchange_ts.isoformat()} "
                        f"and {curr.exchange_ts.isoformat()}."
                    )
    return bars
