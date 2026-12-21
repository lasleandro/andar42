"""Telemetry is off unless explicitly enabled, and spans never carry credentials (ported from Kirya Core)."""

from types import SimpleNamespace

from fastapi import FastAPI

from backend.app import observability


def test_setup_tracing_disabled_by_default_does_nothing():
    assert observability.setup_tracing(FastAPI(), SimpleNamespace(otel_enabled=False, otel_exporter_otlp_endpoint="x", otel_service_name="k")) is False


def test_setup_tracing_enabled_without_an_endpoint_stays_off():
    settings = SimpleNamespace(otel_enabled=True, otel_exporter_otlp_endpoint=" ", otel_service_name="k")
    assert observability.setup_tracing(FastAPI(), settings) is False


def test_setup_tracing_missing_packages_stays_off(monkeypatch):
    import builtins

    real_import = builtins.__import__

    def refuse(name, *args, **kwargs):
        if name.startswith("opentelemetry"):
            raise ImportError(name)
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", refuse)
    settings = SimpleNamespace(otel_enabled=True, otel_exporter_otlp_endpoint="http://collector:4318/v1/traces", otel_service_name="k")
    assert observability.setup_tracing(FastAPI(), settings) is False


class _Span:
    """The part of an OpenTelemetry span the request hook touches."""

    def __init__(self, recording=True):
        self.attributes = {}
        self._recording = recording

    def is_recording(self):
        return self._recording

    def set_attribute(self, key, value):
        self.attributes[key] = value


def _scope(path, query="", host="app.andar42.test", scheme="https"):
    return {"type": "http", "scheme": scheme, "path": path, "query_string": query.encode(),
            "headers": [(b"host", host.encode())], "server": (host, 443)}


def test_span_request_hook_invitation_token_in_the_path_is_not_exported():
    span = _Span()
    observability.redact_span_url(span, _scope("/api/invitations/INVITE-SECRET", "lang=pt"))

    assert "INVITE-SECRET" not in " ".join(str(value) for value in span.attributes.values())
    assert span.attributes["url.path"] == "/api/invitations/[redacted]"
    assert span.attributes["http.target"] == "/api/invitations/[redacted]?lang=pt"


def test_span_request_hook_token_parameter_is_redacted_and_others_are_kept():
    span = _Span()
    observability.redact_span_url(span, _scope("/reset-password", "lang=pt&token=SECRET"))

    assert span.attributes["http.target"] == "/reset-password?lang=pt&token=[redacted]"
    assert span.attributes["url.query"] == "lang=pt&token=[redacted]"


def test_span_request_hook_plain_request_keeps_its_url_and_a_span_that_is_not_recording_is_untouched():
    plain = _Span()
    observability.redact_span_url(plain, _scope("/api/people", "page=2"))
    assert plain.attributes["http.target"] == "/api/people?page=2"
    assert plain.attributes["http.url"] == "https://app.andar42.test/api/people?page=2"

    idle = _Span(recording=False)
    observability.redact_span_url(idle, _scope("/api/invitations/SECRET", "token=x"))
    assert idle.attributes == {}


def test_setup_tracing_registers_the_redacting_hook(monkeypatch):
    import sys
    from unittest.mock import MagicMock

    for name in ("opentelemetry", "opentelemetry.trace", "opentelemetry.exporter", "opentelemetry.exporter.otlp",
                 "opentelemetry.exporter.otlp.proto", "opentelemetry.exporter.otlp.proto.http",
                 "opentelemetry.exporter.otlp.proto.http.trace_exporter", "opentelemetry.instrumentation",
                 "opentelemetry.instrumentation.fastapi", "opentelemetry.sdk", "opentelemetry.sdk.resources",
                 "opentelemetry.sdk.trace", "opentelemetry.sdk.trace.export"):
        monkeypatch.setitem(sys.modules, name, MagicMock())
    instrument = sys.modules["opentelemetry.instrumentation.fastapi"].FastAPIInstrumentor.instrument_app
    settings = SimpleNamespace(otel_enabled=True, otel_exporter_otlp_endpoint="http://collector:4318/v1/traces", otel_service_name="k")

    assert observability.setup_tracing(FastAPI(), settings) is True
    assert instrument.call_args.kwargs["server_request_hook"] is observability.redact_span_url
