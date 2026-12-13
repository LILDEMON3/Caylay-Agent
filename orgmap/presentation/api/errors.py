"""Tier: Presentation · Keep exception details, secrets and submitted bodies private."""

from collections.abc import Awaitable, Callable

import structlog
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from orgmap.shared.errors import (
    DatabaseRoutingError,
    EvidenceUnavailable,
    InvalidSubmission,
    JobConflictError,
    RunNotFoundError,
    UnknownStageError,
)

log = structlog.get_logger()


def configure_errors(app: FastAPI, storage_errors: tuple[type[Exception], ...]) -> None:
    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError) -> JSONResponse:
        detail = [{"loc": err["loc"], "type": err["type"]} for err in exc.errors()]
        return JSONResponse(status_code=422, content={"detail": detail})

    @app.middleware("http")
    async def request_errors(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        try:
            return await call_next(request)
        except (RunNotFoundError, UnknownStageError) as exc:
            return JSONResponse({"detail": type(exc).__name__}, status_code=404)
        except EvidenceUnavailable:
            return JSONResponse(
                {
                    "detail": "Research records are unavailable. This stage may be pending or its workspace may have expired."
                },
                status_code=404,
            )
        except InvalidSubmission as exc:
            return JSONResponse({"detail": str(exc)}, status_code=422)
        except JobConflictError as exc:
            return JSONResponse({"detail": str(exc)}, status_code=409)
        except DatabaseRoutingError:
            return JSONResponse({"detail": "Route unavailable"}, status_code=403)
        except storage_errors as exc:
            log.error("request.storage_unavailable", error_type=type(exc).__name__)
            return JSONResponse({"detail": "Storage unavailable"}, status_code=503)
        except Exception as exc:
            log.error("request.failed", error_type=type(exc).__name__)
            return JSONResponse({"detail": "Request failed"}, status_code=500)
