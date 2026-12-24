"""Pure domain models, canonical enums, instrument allowlist, and IST market clock.

Architectural invariant: this package must never import network, database,
Redis, or LLM SDK modules.
"""

from quant_core.clock import IST, MarketClock, SystemClock, get_nse_session_phase
from quant_core.data_quality import (
    FreshnessThresholds,
    compute_clock_skew_ms,
    evaluate_data_quality,
)
from quant_core.enums import (
    AlertSeverity,
    AlertStatus,
    AssessmentVerdict,
    DataQuality,
    DeliveryChannel,
    FeedStatus,
    Instrument,
    OptionType,
    ProductType,
    RiskBlockReason,
    RiskGateResult,
    Role,
    SessionPhase,
    Side,
    UserStatus,
)
from quant_core.instruments import (
    CONTEXT_ONLY_INSTRUMENTS,
    TRADEABLE_INSTRUMENTS,
    UnsupportedInstrumentError,
    validate_tradeable_instrument,
)

__all__ = [
    "IST",
    "CONTEXT_ONLY_INSTRUMENTS",
    "TRADEABLE_INSTRUMENTS",
    "AlertSeverity",
    "AlertStatus",
    "AssessmentVerdict",
    "DataQuality",
    "DeliveryChannel",
    "FeedStatus",
    "FreshnessThresholds",
    "Instrument",
    "MarketClock",
    "OptionType",
    "ProductType",
    "RiskBlockReason",
    "RiskGateResult",
    "Role",
    "SessionPhase",
    "Side",
    "SystemClock",
    "UnsupportedInstrumentError",
    "UserStatus",
    "compute_clock_skew_ms",
    "evaluate_data_quality",
    "get_nse_session_phase",
    "validate_tradeable_instrument",
]
