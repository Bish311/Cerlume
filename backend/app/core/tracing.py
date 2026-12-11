from openinference.instrumentation.langchain import LangChainInstrumentor
from openinference.instrumentation.openai import OpenAIInstrumentor
from opentelemetry.context import Context
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import Span, SpanProcessor, TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SpanExporter

from app.core.config import Settings
from app.core.logging import trace_id_var

SERVICE_NAME = "cerlume-backend"
TRACE_ID_ATTRIBUTE = "cerlume.trace_id"


class TraceIdProcessor(SpanProcessor):
    def on_start(self, span: Span, parent_context: Context | None = None) -> None:
        span.set_attribute(TRACE_ID_ATTRIBUTE, trace_id_var.get())


def setup_tracing(
    settings: Settings, exporter: SpanExporter | None = None
) -> TracerProvider | None:
    if exporter is None and not settings.otel_endpoint:
        return None
    sink = exporter if exporter is not None else OTLPSpanExporter(endpoint=settings.otel_endpoint)
    provider = TracerProvider(resource=Resource.create({"service.name": SERVICE_NAME}))
    provider.add_span_processor(TraceIdProcessor())
    provider.add_span_processor(BatchSpanProcessor(sink))
    OpenAIInstrumentor().instrument(tracer_provider=provider)
    LangChainInstrumentor().instrument(tracer_provider=provider)
    return provider


def teardown_tracing(provider: TracerProvider | None) -> None:
    if provider is None:
        return
    LangChainInstrumentor().uninstrument()
    OpenAIInstrumentor().uninstrument()
    provider.shutdown()
