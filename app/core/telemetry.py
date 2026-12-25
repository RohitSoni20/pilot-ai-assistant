from contextlib import contextmanager
from typing import Iterator

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider

from app.core.config import settings

_provider: TracerProvider | None = None


def configure_telemetry() -> None:
    global _provider
    if _provider is not None:
        return
    if settings.azure_monitor_connection_string:
        try:
            from azure.monitor.opentelemetry import configure_azure_monitor
            configure_azure_monitor(connection_string=settings.azure_monitor_connection_string)
            _provider = trace.get_tracer_provider()  # type: ignore[assignment]
            return
        except Exception:
            pass
    _provider = TracerProvider(resource=Resource.create({
        "service.name": "pilot-backend",
        "deployment.environment": settings.app_env,
    }))
    trace.set_tracer_provider(_provider)


def get_tracer():
    return trace.get_tracer("pilot.backend")


@contextmanager
def trace_operation(name: str, attributes: dict | None = None) -> Iterator:
    with get_tracer().start_as_current_span(name) as span:
        for key, value in (attributes or {}).items():
            if value is not None:
                span.set_attribute(key, value)
        yield span
