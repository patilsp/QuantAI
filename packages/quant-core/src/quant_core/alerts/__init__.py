"""Pure deterministic Smart Alert evaluator with stale-data suppression (ADR-018)."""

from quant_core.alerts.evaluator import (
    AlertContext,
    AlertEvaluation,
    compute_alert_dedupe_key,
    evaluate_alert_rule,
)

__all__ = [
    "AlertContext",
    "AlertEvaluation",
    "compute_alert_dedupe_key",
    "evaluate_alert_rule",
]
