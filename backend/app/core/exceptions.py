"""Custom domain exceptions and FastAPI exception handlers."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class NiveshSetuError(Exception):
    """Base domain exception for NiveshSetu AI."""

    status_code: int = 400
    error_code: str = "NIVESHSETU_ERROR"

    def __init__(self, message: str, *, details: dict | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class ResourceNotFoundError(NiveshSetuError):
    status_code = 404
    error_code = "RESOURCE_NOT_FOUND"


class InvalidInputError(NiveshSetuError):
    status_code = 400
    error_code = "INVALID_INPUT"


class ConsentRequiredError(NiveshSetuError):
    status_code = 400
    error_code = "CONSENT_REQUIRED"


class SensitiveDataError(NiveshSetuError):
    status_code = 422
    error_code = "SENSITIVE_DATA_REJECTED"


class ExternalAIServiceError(NiveshSetuError):
    status_code = 502
    error_code = "EXTERNAL_AI_ERROR"


def register_exception_handlers(app: FastAPI) -> None:
    """Attach consistent JSON error handlers to the FastAPI application."""

    @app.exception_handler(NiveshSetuError)
    async def handle_domain_error(request: Request, exc: NiveshSetuError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "feature": "system",
                "status": "error",
                "error_code": exc.error_code,
                "message": exc.message,
                "details": exc.details,
                "is_simulation": True,
            },
        )
