import asyncpg
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from app.core.errors import CerlumeError, DatabaseTimeout
from app.core.logging import get_logger, trace_id_var

logger = get_logger(__name__)


async def handle_cerlume_error(_: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, CerlumeError):
        raise exc
    logger.warning("domain error %s: %s", exc.code, exc)
    body = {"error": exc.code, "message": exc.client_message(), "trace_id": trace_id_var.get()}
    return JSONResponse(status_code=exc.status_code, content=body)


async def handle_db_timeout(request: Request, exc: Exception) -> JSONResponse:
    return await handle_cerlume_error(request, DatabaseTimeout(type(exc).__name__))


def describe(error: ValidationError | RequestValidationError) -> str:
    problems: list[str] = []
    for problem in error.errors():
        parts: list[str] = []
        for part in problem["loc"]:
            parts.append(str(part))
        problems.append(f"{'.'.join(parts)}: {problem['msg']}")
    return "; ".join(problems)


async def handle_validation_error(_: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, RequestValidationError):
        raise exc
    body = {
        "error": "invalid_request",
        "message": describe(exc),
        "trace_id": trace_id_var.get(),
    }
    return JSONResponse(status_code=422, content=body)


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(CerlumeError, handle_cerlume_error)
    app.add_exception_handler(TimeoutError, handle_db_timeout)
    app.add_exception_handler(asyncpg.QueryCanceledError, handle_db_timeout)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
