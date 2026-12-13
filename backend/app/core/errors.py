"""One plain-language error shape for the whole API.

Every error reaches the browser as {"detail": "<one sentence>"}, which is
what frontend/src/services/api.js shows the user. Without these handlers a
crash would return a bare 500 page and a bad request would return a list of
field paths that the frontend can't show.

Registered once in main.py: register_error_handlers(app).
"""

import logging

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from postgrest.exceptions import APIError

log = logging.getLogger("droplet")


def _field_name(loc: tuple) -> str:
    parts = [str(p) for p in loc if p not in ("body", "query", "path")]
    return parts[-1].replace("_", " ") if parts else "request"


async def _bad_request(request: Request, exc: RequestValidationError) -> JSONResponse:
    first = exc.errors()[0] if exc.errors() else {}
    field = _field_name(tuple(first.get("loc", ())))
    message = first.get("msg", "is not valid")
    return JSONResponse(
        status_code=422,
        content={"detail": f"Check the {field}: {message[0].lower() + message[1:] if message else 'it is not valid'}."},
    )


async def _database_error(request: Request, exc: APIError) -> JSONResponse:
    log.warning("Database error on %s %s: %s", request.method, request.url.path, exc.message)
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"detail": "Droplet couldn't save or load your data just now. Please try again."},
    )


async def _unexpected(request: Request, exc: Exception) -> JSONResponse:
    log.exception("Unexpected error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Something went wrong on our side. Please try again."},
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(RequestValidationError, _bad_request)
    app.add_exception_handler(APIError, _database_error)
    app.add_exception_handler(Exception, _unexpected)