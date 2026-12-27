"""One error format for the whole API: {error, message, request_id, details}."""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from backend.logging_config import request_id_var
from backend.schemas import ErrorOut

logger = logging.getLogger("filingiq")

CODES = {
    400: "bad_request", 401: "unauthenticated", 403: "forbidden", 404: "not_found",
    405: "method_not_allowed", 409: "conflict", 422: "invalid_input", 502: "agent_failed",
    503: "llm_unavailable", 504: "timeout",
}

# Shown in Swagger for every endpoint
ERROR_RESPONSES = {
    code: {"model": ErrorOut, "description": text}
    for code, text in {401: "Not signed in", 403: "Wrong role", 404: "Not found",
                       422: "Invalid input", 500: "Unexpected error"}.items()
}


def error_response(status: int, message: str, details=None, headers=None) -> JSONResponse:
    request_id = request_id_var.get()
    body = ErrorOut(error=CODES.get(status, "server_error" if status >= 500 else "error"),
                    message=message, request_id=request_id, details=details or [])
    return JSONResponse(body.model_dump(), status, {**(headers or {}), "X-Request-ID": request_id})


async def http_error(request: Request, exc: HTTPException):
    return error_response(exc.status_code, str(exc.detail), headers=exc.headers)


async def invalid_input(request: Request, exc: RequestValidationError):
    details = [f"{e['loc'][-1]}: {e['msg']}" for e in exc.errors()]
    return error_response(422, "Some fields are not valid", details)


async def unexpected_error(request: Request, exc: Exception):
    logger.exception("unhandled error", exc_info=exc)
    return error_response(500, "Something went wrong on the server")


def register(app: FastAPI):
    app.add_exception_handler(HTTPException, http_error)
    app.add_exception_handler(RequestValidationError, invalid_input)
    app.add_exception_handler(Exception, unexpected_error)
