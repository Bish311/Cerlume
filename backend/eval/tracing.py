from collections.abc import Generator
from contextlib import contextmanager

from app.core.logging import trace_id_var


@contextmanager
def traced(trace_id: str) -> Generator[None]:
    token = trace_id_var.set(trace_id)
    try:
        yield
    finally:
        trace_id_var.reset(token)
