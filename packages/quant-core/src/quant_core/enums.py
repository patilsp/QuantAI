"""Frozen canonical enumerations matching docs/00_CANONICAL_DECISIONS.md."""

from enum import StrEnum


class Role(StrEnum):
    OWNER_ADMIN = "owner_admin"
    TRADER = "trader"
    VIEWER = "viewer"


class UserStatus(StrEnum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    INVITED = "invited"


class Instrument(StrEnum):
    NIFTY = "NIFTY"
    BANKNIFTY = "BANKNIFTY"
    INDIAVIX = "INDIAVIX"


class OptionType(StrEnum):
    CE = "CE"
    PE = "PE"


class Side(StrEnum):
    """Only BUY is permitted in v1 (intraday options buying only)."""

    BUY = "BUY"


class ProductType(StrEnum):
    """Only INTRADAY is permitted in v1."""

    INTRADAY = "INTRADAY"


class DataQuality(StrEnum):
    VALID = "valid"
    DELAYED = "delayed"
    STALE = "stale"
    UNKNOWN = "unknown"
    INVALID = "invalid"


class FeedStatus(StrEnum):
    CONNECTED = "connected"
    DEGRADED = "degraded"
    RECONNECTING = "reconnecting"
    DISCONNECTED = "disconnected"
    HALTED = "halted"


class SessionPhase(StrEnum):
    PRE_OPEN = "pre_open"
    OPEN = "open"
    CLOSING = "closing"
    CLOSED = "closed"
    HOLIDAY = "holiday"


class RiskGateResult(StrEnum):
    ALLOWED = "allowed"
    BLOCKED = "blocked"


class RiskBlockReason(StrEnum):
    DATA_QUALITY = "data_quality"
    MARKET_SESSION = "market_session"
    DAILY_LOSS_LIMIT = "daily_loss_limit"
    MAX_TRADES_PER_DAY = "max_trades_per_day"
    MAX_CONCURRENT_POSITIONS = "max_concurrent_positions"
    MAX_CONSECUTIVE_LOSSES = "max_consecutive_losses"
    DEPLOYMENT_CAP = "deployment_cap"
    CONTRACT_LIQUIDITY = "contract_liquidity"
    RISK_BUDGET = "risk_budget"
    CLOCK_SKEW = "clock_skew"
    MANUAL_HALT = "manual_halt"


class AlertSeverity(StrEnum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    INFO = "info"


class AlertStatus(StrEnum):
    ACTIVE = "active"
    FIRED = "fired"
    SUPPRESSED = "suppressed"
    EXPIRED = "expired"
    RESOLVED = "resolved"


class DeliveryChannel(StrEnum):
    IN_APP = "in_app"
    BROWSER = "browser"
    TELEGRAM = "telegram"
    EMAIL = "email"


class AssessmentVerdict(StrEnum):
    """Expresses market view only — never an execution order."""

    BULLISH = "bullish"
    BEARISH = "bearish"
    NEUTRAL = "neutral"
    NO_SIGNAL = "no_signal"
    INSUFFICIENT_DATA = "insufficient_data"
