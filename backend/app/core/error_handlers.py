from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.core.errors import CerlumeError
from app.core.logging import get_logger, trace_id_var

logger = get_logger(__name__)


async def handle_cerlume_error(_: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, CerlumeError):
        raise exc
    logger.warning("domain error %s: %s", exc.code, exc)
    body = {"error": exc.code, "message": str(exc), "trace_id": trace_id_var.get()}
    return JSONResponse(status_code=exc.status_code, content=body)


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(CerlumeError, handle_cerlume_error)
