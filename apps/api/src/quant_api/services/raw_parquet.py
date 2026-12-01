"""Immutable raw-first Parquet archival for DhanHQ v2 payloads (ADR-011)."""

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import polars as pl
from uuid6 import uuid7


@dataclass(frozen=True, slots=True)
class RawMarketRecord:
    received_ts: datetime
    payload_type: str  # e.g. 'ws_binary_tick', 'rest_chart_json', 'scrip_master_csv'
    raw_bytes: bytes
    source: str = "dhanhq_v2"
    schema_version: int = 1


def write_raw_records_parquet(
    records: list[RawMarketRecord],
    *,
    base_dir: Path,
) -> Path | None:
    """Append a new immutable Parquet batch file partitioned by UTC date.

    Never overwrites existing raw files; each flush writes a unique UUIDv7 file.
    """
    if not records:
        return None

    first_utc = records[0].received_ts.astimezone(UTC)
    partition_dir = base_dir / "dhanhq" / f"date={first_utc.strftime('%Y-%m-%d')}"
    partition_dir.mkdir(parents=True, exist_ok=True)
    target_path = partition_dir / f"batch_{uuid7()}.parquet"

    df = pl.DataFrame(
        {
            "received_ts_utc": [r.received_ts.astimezone(UTC) for r in records],
            "source": [r.source for r in records],
            "schema_version": [r.schema_version for r in records],
            "payload_type": [r.payload_type for r in records],
            "raw_bytes": [r.raw_bytes for r in records],
        }
    )
    df.write_parquet(target_path, compression="zstd")
    return target_path
