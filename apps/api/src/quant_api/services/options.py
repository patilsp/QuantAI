"""Phase 7 Options Intelligence service layer.

Responsibilities:
- Archive raw DhanHQ option chain JSON verbatim to Polars ZSTD Parquet.
- Cross-validate/compute independent Black-Scholes IV & Greeks in quant-core.
- Compute OI analytics (PCR, OI walls, Max Pain, ATM straddle) and liquidity flags.
- Persist OptionChainSnapshot + OptionContractQuote rows in PostgreSQL.
- Serve active expiries, full option chain matrix, and deterministic BUY candidates.
"""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal

import polars as pl
from sqlalchemy import desc, distinct, select
from sqlalchemy.ext.asyncio import AsyncSession

from broker_dhan.option_chain import ParsedOptionChainSnapshot
from quant_api.db.models import OptionChainSnapshot, OptionContractQuote
from quant_core.options import (
    BuyCandidate,
    ChainAnalyticsSummary,
    ExpiryRiskContext,
    OptionQuoteInput,
    assess_expiry_risk,
    compute_black_scholes_greeks,
    compute_chain_analytics,
    compute_time_to_expiry_years,
    is_contract_liquid,
    select_buy_candidates,
)


def archive_raw_option_chain_parquet(
    *,
    snapshot: ParsedOptionChainSnapshot,
    archive_dir: Path,
) -> Path:
    """Persist raw DhanHQ option chain JSON verbatim into a ZSTD-compressed Parquet file."""
    day_dir = archive_dir / snapshot.underlying / snapshot.expiry_date.isoformat()
    day_dir.mkdir(parents=True, exist_ok=True)
    ts_label = snapshot.received_ts.strftime("%Y%m%dT%H%M%SZ")
    out_path = day_dir / f"option_chain_{ts_label}.parquet"

    df = pl.DataFrame(
        {
            "underlying": [snapshot.underlying],
            "expiry_date": [snapshot.expiry_date.isoformat()],
            "snapshot_exchange_ts": [snapshot.snapshot_exchange_ts.isoformat()],
            "received_ts": [snapshot.received_ts.isoformat()],
            "raw_json": [json.dumps(snapshot.raw_payload, separators=(",", ":"), default=str)],
        }
    )
    df.write_parquet(out_path, compression="zstd")
    return out_path


async def ingest_option_chain_snapshot(
    db: AsyncSession,
    *,
    parsed: ParsedOptionChainSnapshot,
    data_quality: str = "valid",
    source: str = "dhanhq_v2",
    risk_free_rate: float = 0.065,
    archive_dir: Path | None = None,
) -> tuple[OptionChainSnapshot, list[OptionContractQuote]]:
    """Enrich parsed option chain with independent Black-Scholes Greeks & persist."""
    if archive_dir is not None:
        archive_raw_option_chain_parquet(snapshot=parsed, archive_dir=archive_dir)

    tte_years = compute_time_to_expiry_years(
        now_utc=parsed.snapshot_exchange_ts,
        expiry_date=parsed.expiry_date,
    )

    quote_inputs: list[OptionQuoteInput] = []
    enriched_rows: list[dict[str, Any]] = []

    for leg in parsed.legs:
        bs = compute_black_scholes_greeks(
            spot=parsed.spot_price,
            strike=leg.strike_price,
            time_to_expiry_years=tte_years,
            option_type=leg.option_type,
            rate=risk_free_rate,
            sigma=None,
            market_price=leg.ltp,
        )
        # Prefer independent quant-core Black-Scholes values; fall back to broker only if BS is None
        iv = bs.iv if bs.iv is not None else leg.broker_iv
        delta = bs.delta if bs.delta is not None else leg.broker_delta
        gamma = bs.gamma if bs.gamma is not None else leg.broker_gamma
        theta = bs.theta if bs.theta is not None else leg.broker_theta
        vega = bs.vega if bs.vega is not None else leg.broker_vega

        liquid, spread_pct, _reasons = is_contract_liquid(
            ltp=leg.ltp,
            bid=leg.bid,
            ask=leg.ask,
            volume=leg.volume,
            oi=leg.oi,
        )

        quote_inputs.append(
            OptionQuoteInput(
                strike_price=leg.strike_price,
                option_type=leg.option_type,
                ltp=leg.ltp,
                bid=leg.bid,
                ask=leg.ask,
                volume=leg.volume,
                oi=leg.oi,
                oi_change=leg.oi_change,
                iv=iv,
                delta=delta,
                gamma=gamma,
                theta=theta,
                vega=vega,
            )
        )
        enriched_rows.append(
            {
                "strike_price": leg.strike_price,
                "option_type": leg.option_type,
                "ltp": leg.ltp,
                "bid": leg.bid,
                "ask": leg.ask,
                "spread_pct": spread_pct,
                "volume": leg.volume,
                "oi": leg.oi,
                "oi_change": leg.oi_change,
                "iv": iv,
                "delta": delta,
                "gamma": gamma,
                "theta": theta,
                "vega": vega,
                "is_liquid": liquid,
            }
        )

    analytics = compute_chain_analytics(spot_price=parsed.spot_price, quotes=quote_inputs)

    snapshot_row = OptionChainSnapshot(
        underlying=parsed.underlying,
        expiry_date=parsed.expiry_date,
        spot_price=parsed.spot_price,
        snapshot_exchange_ts=parsed.snapshot_exchange_ts,
        received_ts=parsed.received_ts,
        atm_strike=analytics.atm_strike,
        atm_straddle_price=analytics.atm_straddle_price,
        pcr_oi=analytics.pcr_oi,
        pcr_volume=analytics.pcr_volume,
        max_pain_strike=analytics.max_pain_strike,
        data_quality=data_quality,
        source=source,
    )
    db.add(snapshot_row)
    await db.flush()

    quote_rows: list[OptionContractQuote] = []
    for row in enriched_rows:
        q_row = OptionContractQuote(
            snapshot_id=snapshot_row.id,
            strike_price=row["strike_price"],
            option_type=row["option_type"],
            ltp=row["ltp"],
            bid=row["bid"],
            ask=row["ask"],
            spread_pct=row["spread_pct"],
            volume=row["volume"],
            oi=row["oi"],
            oi_change=row["oi_change"],
            iv=row["iv"],
            delta=row["delta"],
            gamma=row["gamma"],
            theta=row["theta"],
            vega=row["vega"],
            is_liquid=bool(row["is_liquid"]),
        )
        db.add(q_row)
        quote_rows.append(q_row)

    await db.commit()
    await db.refresh(snapshot_row)
    return snapshot_row, quote_rows


async def list_active_expiries(
    db: AsyncSession, *, underlying: Literal["NIFTY", "BANKNIFTY"]
) -> list[date]:
    rows = (
        (
            await db.execute(
                select(distinct(OptionChainSnapshot.expiry_date))
                .where(OptionChainSnapshot.underlying == underlying)
                .order_by(OptionChainSnapshot.expiry_date)
            )
        )
        .scalars()
        .all()
    )
    return list(rows)


async def get_latest_chain_with_analytics(
    db: AsyncSession,
    *,
    underlying: Literal["NIFTY", "BANKNIFTY"],
    expiry_date: date | None = None,
    now_utc: datetime | None = None,
) -> tuple[
    OptionChainSnapshot | None,
    list[OptionContractQuote],
    ChainAnalyticsSummary | None,
    ExpiryRiskContext | None,
]:
    stmt = select(OptionChainSnapshot).where(OptionChainSnapshot.underlying == underlying)
    if expiry_date is not None:
        stmt = stmt.where(OptionChainSnapshot.expiry_date == expiry_date)
    snapshot = (
        await db.execute(stmt.order_by(desc(OptionChainSnapshot.snapshot_exchange_ts)).limit(1))
    ).scalar_one_or_none()
    if snapshot is None:
        return None, [], None, None

    quotes = list(
        (
            await db.execute(
                select(OptionContractQuote)
                .where(OptionContractQuote.snapshot_id == snapshot.id)
                .order_by(OptionContractQuote.strike_price, OptionContractQuote.option_type)
            )
        )
        .scalars()
        .all()
    )

    inputs = [
        OptionQuoteInput(
            strike_price=q.strike_price,
            option_type=q.option_type,  # type: ignore[arg-type]
            ltp=q.ltp,
            bid=q.bid,
            ask=q.ask,
            volume=q.volume,
            oi=q.oi,
            oi_change=q.oi_change,
            iv=q.iv,
            delta=q.delta,
            gamma=q.gamma,
            theta=q.theta,
            vega=q.vega,
        )
        for q in quotes
    ]
    summary = compute_chain_analytics(spot_price=snapshot.spot_price, quotes=inputs)
    risk = assess_expiry_risk(
        now_utc=now_utc or datetime.now(UTC), expiry_date=snapshot.expiry_date
    )
    return snapshot, quotes, summary, risk


async def get_buy_contract_candidates(
    db: AsyncSession,
    *,
    underlying: Literal["NIFTY", "BANKNIFTY"],
    option_type: Literal["CE", "PE"],
    expiry_date: date | None = None,
    min_abs_delta: Decimal = Decimal("0.30"),
    max_abs_delta: Decimal = Decimal("0.70"),
    limit: int = 5,
) -> tuple[OptionChainSnapshot | None, list[BuyCandidate]]:
    snapshot, quotes, _summary, _risk = await get_latest_chain_with_analytics(
        db, underlying=underlying, expiry_date=expiry_date
    )
    if snapshot is None:
        return None, []

    inputs = [
        OptionQuoteInput(
            strike_price=q.strike_price,
            option_type=q.option_type,  # type: ignore[arg-type]
            ltp=q.ltp,
            bid=q.bid,
            ask=q.ask,
            volume=q.volume,
            oi=q.oi,
            oi_change=q.oi_change,
            iv=q.iv,
            delta=q.delta,
            gamma=q.gamma,
            theta=q.theta,
            vega=q.vega,
        )
        for q in quotes
    ]
    candidates = select_buy_candidates(
        spot_price=snapshot.spot_price,
        option_type=option_type,
        quotes=inputs,
        min_abs_delta=min_abs_delta,
        max_abs_delta=max_abs_delta,
        limit=limit,
    )
    return snapshot, candidates
