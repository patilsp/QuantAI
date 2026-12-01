"""OpenTelemetry-ready instrumentation hooks."""

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider

from quant_api.config import Settings
from quant_api.logging import get_logger

logger = get_logger(__name__)

_TELEMETRY_INITIALIZED = False


def configure_telemetry(settings: Settings) -> trace.Tracer:
    """Initialize an OpenTelemetry TracerProvider once per process.

    When OTEL_EXPORTER_OTLP_ENDPOINT is configured in production, an OTLP
    span exporter can be attached without changing application call sites.
    """
    global _TELEMETRY_INITIALIZED
    if not _TELEMETRY_INITIALIZED:
        resource = Resource.create(
            {
                "service.name": settings.otel_service_name,
                "deployment.environment": settings.quant_env,
            }
        )
        provider = TracerProvider(resource=resource)
        trace.set_tracer_provider(provider)
        _TELEMETRY_INITIALIZED = True
        logger.info(
            "telemetry_initialized",
            service_name=settings.otel_service_name,
            otlp_configured=bool(settings.otel_exporter_otlp_endpoint),
        )
    return trace.get_tracer(settings.otel_service_name)
