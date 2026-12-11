import asyncpg
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from app.core.config import Settings
from app.core.tracing import setup_tracing, teardown_tracing
from tests.llm_support import ScriptedTransport, build_llm, chat_response, json_request

ATTRIBUTE = "cerlume.trace_id"


def test_tracing_off_when_no_endpoint(settings: Settings) -> None:
    assert setup_tracing(settings) is None
    teardown_tracing(None)


async def test_llm_call_emits_span(settings: Settings, pool: asyncpg.Pool, trace_id: str) -> None:
    exporter = InMemorySpanExporter()
    provider = setup_tracing(settings, exporter)
    assert provider is not None
    try:
        transport = ScriptedTransport([chat_response('{"colour": "walnut"}')])
        llm, _ = build_llm(settings, pool, transport)
        await llm.complete_json(json_request(settings))
        provider.force_flush()
        spans = exporter.get_finished_spans()
        assert len(spans) >= 1
        attributes = spans[0].attributes
        assert attributes is not None
        assert attributes[ATTRIBUTE] == trace_id
    finally:
        teardown_tracing(provider)
