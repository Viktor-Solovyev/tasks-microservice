import logging
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


class AppError(Exception):
    """Base application error with HTTP status code."""

    def __init__(self, status_code: int, error: str, message: str) -> None:
        self.status_code = status_code
        self.error = error
        self.message = message
        super().__init__(message)


class NotFoundError(AppError):
    def __init__(self, resource: str, identifier: Any) -> None:
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            error="not_found",
            message=f"{resource} with id={identifier} was not found",
        )


class ConflictError(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            error="conflict",
            message=message,
        )


class BadRequestError(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            error="bad_request",
            message=message,
        )


def _format_validation_errors(errors: list[Any]) -> list[dict[str, str]]:
    formatted: list[dict[str, str]] = []
    for err in errors:
        loc = ".".join(str(part) for part in err.get("loc", []))
        formatted.append(
            {
                "field": loc or "body",
                "message": str(err.get("msg", "Invalid value")),
                "type": str(err.get("type", "validation_error")),
            }
        )
    return formatted


def register_exception_handlers(app: FastAPI) -> None:
    """Attach global exception handlers so malformed requests never crash the service."""

    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": exc.error, "message": exc.message},
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        raw_errors = list(exc.errors())
        is_invalid_json = any(err.get("type") == "json_invalid" for err in raw_errors)
        status_code = (
            status.HTTP_400_BAD_REQUEST
            if is_invalid_json
            else status.HTTP_422_UNPROCESSABLE_CONTENT
        )
        error_code = "bad_request" if is_invalid_json else "validation_error"
        message = (
            "Malformed JSON payload"
            if is_invalid_json
            else "Request validation failed"
        )
        return JSONResponse(
            status_code=status_code,
            content={
                "error": error_code,
                "message": message,
                "details": _format_validation_errors(raw_errors),
            },
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(
        _request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": "http_error", "message": str(exc.detail)},
        )

    @app.exception_handler(IntegrityError)
    async def handle_integrity_error(
        _request: Request, exc: IntegrityError
    ) -> JSONResponse:
        logger.warning("Database integrity error: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={
                "error": "conflict",
                "message": "Database constraint violation (duplicate or invalid relation)",
            },
        )

    @app.exception_handler(SQLAlchemyError)
    async def handle_sqlalchemy_error(
        _request: Request, exc: SQLAlchemyError
    ) -> JSONResponse:
        logger.error("Database error: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "error": "database_error",
                "message": "Database operation failed or database is unavailable",
            },
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(
        _request: Request, exc: Exception
    ) -> JSONResponse:
        logger.exception("Unhandled error: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": "internal_error",
                "message": "An unexpected internal error occurred",
            },
        )
