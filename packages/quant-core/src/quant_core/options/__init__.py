"""Pure quantitative options analytics engine for NIFTY & BANKNIFTY (Phase 7)."""

from quant_core.options.black_scholes import (
    BlackScholesGreeks,
    black_scholes_price,
    compute_black_scholes_greeks,
    solve_implied_volatility,
)
from quant_core.options.contract_selector import BuyCandidate, select_buy_candidates
from quant_core.options.expiry import (
    NSE_INTRADAY_SQUARE_OFF_IST,
    NSE_MARKET_CLOSE_IST,
    ExpiryRiskContext,
    assess_expiry_risk,
    compute_time_to_expiry_years,
)
from quant_core.options.liquidity import (
    LiquidityPolicy,
    compute_bid_ask_spread_pct,
    is_contract_liquid,
)
from quant_core.options.oi_analytics import (
    ChainAnalyticsSummary,
    OptionQuoteInput,
    compute_atm_strike,
    compute_chain_analytics,
    compute_max_pain,
)

__all__ = [
    "NSE_INTRADAY_SQUARE_OFF_IST",
    "NSE_MARKET_CLOSE_IST",
    "BlackScholesGreeks",
    "BuyCandidate",
    "ChainAnalyticsSummary",
    "ExpiryRiskContext",
    "LiquidityPolicy",
    "OptionQuoteInput",
    "assess_expiry_risk",
    "black_scholes_price",
    "compute_atm_strike",
    "compute_bid_ask_spread_pct",
    "compute_black_scholes_greeks",
    "compute_chain_analytics",
    "compute_max_pain",
    "compute_time_to_expiry_years",
    "is_contract_liquid",
    "select_buy_candidates",
    "solve_implied_volatility",
]
