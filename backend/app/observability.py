"""Opt-in OpenTelemetry export.

Disabled by default. Traces leave the deployment only when ``OTEL_ENABLED=true`` and
``OTEL_EXPORTER_OTLP_ENDPOINT`` points at a collector the operator chose (for example Azure Monitor / an OTLP
collector). When the OpenTelemetry packages are missing the application logs a warning and runs without telemetry.
Ported from Kirya Core.
"""

from __future__ import annotations

import logging

from .log_redaction import redact_path, redact_query

logger = logging.getLogger(__name__)


def redact_span_url(span, scope: dict) -> None:
    """Request hook of the FastAPI instrumentation: overwrite every URL attribute of the span with a version that
    has no credentials. The instrumentation records the full URL, query string included, which would send the
    authorization code and state of a sign-in callback, `token` parameters and the invitation token that travels
    in a path to the collector: the same values the access log already redacts
    (backend/app/log_redaction.py)."""
    if not span.is_recording():
        return
    path = scope.get("path") or "/"
    query_string = scope.get("query_string") or b""
    query = query_string.decode("latin-1") if isinstance(query_string, bytes) else str(query_string)
    safe_path, safe_query = redact_path(path), redact_query(path, query)
    target = f"{safe_path}?{safe_query}" if safe_query else safe_path
    headers = {key.lower(): value for key, value in scope.get("headers") or []}
    host = headers.get(b"host", b"").decode("latin-1") or "{}:{}".format(*(scope.get("server") or ("localhost", 0)))
    url = f"{scope.get('scheme', 'http')}://{host}{target}"
    for key, value in (("http.target", target), ("http.url", url), ("url.full", url), ("url.path", safe_path)):
        span.set_attribute(key, value)
    if safe_query:
        span.set_attribute("url.query", safe_query)


def setup_tracing(app, settings) -> bool:
    """Instrument ``app`` when telemetry is enabled and configured. Returns whether tracing is active."""
    if not settings.otel_enabled:
        return False
    endpoint = settings.otel_exporter_otlp_endpoint.strip()
    if not endpoint:
        logger.warning("OTEL_ENABLED is true but OTEL_EXPORTER_OTLP_ENDPOINT is empty; telemetry stays off")
        return False
    try:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
    except ImportError:
        logger.warning("OpenTelemetry packages are not installed; telemetry stays off")
        return False
    provider = TracerProvider(resource=Resource.create({"service.name": settings.otel_service_name}))
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint)))
    trace.set_tracer_provider(provider)
    # Health probes are noise; request bodies and headers are never recorded, and `redact_span_url` keeps
    # credentials out of the recorded URL.
    FastAPIInstrumentor.instrument_app(app, excluded_urls="health/live,health/ready",
                                       server_request_hook=redact_span_url)
    logger.info("OpenTelemetry tracing enabled")
    return True
