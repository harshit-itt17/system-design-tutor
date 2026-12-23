"""FastAPI entrypoint."""

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.responses import Response

from app.api.v1 import (
    admin_routes,
    auth_routes,
    chat_routes,
    concept_routes,
    health_routes,
    learner_routes,
    session_routes,
)
from app.auth.auth_handler import AuthenticationError
from app.auth.login_throttle import LoginThrottle
from app.auth.permissions import PermissionDeniedError
from app.config.settings import get_settings
from app.constants.app import APP_NAME
from app.core.bootstrap import bootstrap
from app.core.exceptions import (
    ConfigurationError,
    ConflictError,
    NotFoundError,
    StepTimeoutError,
    TutorError,
    ValidationError,
)
from app.services.auth_service import AuthService
from app.services.tracing import flush_tracing
from app.utils.logger import configure_logging, get_logger

logger = get_logger(__name__)

_ERROR_STATUS: dict[type[TutorError], int] = {
    NotFoundError: status.HTTP_404_NOT_FOUND,
    ValidationError: status.HTTP_422_UNPROCESSABLE_CONTENT,
    ConflictError: status.HTTP_409_CONFLICT,
    AuthenticationError: status.HTTP_401_UNAUTHORIZED,
    PermissionDeniedError: status.HTTP_403_FORBIDDEN,
    ConfigurationError: status.HTTP_503_SERVICE_UNAVAILABLE,
    StepTimeoutError: status.HTTP_504_GATEWAY_TIMEOUT,
}

_SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
}


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    configure_logging(settings.log_level)
    container, persistence = bootstrap(settings)
    auth_service = AuthService(settings, container.learners, LoginThrottle())
    auth_service.ensure_bootstrap_admin()
    app.state.container = container
    app.state.auth_service = auth_service
    resumed = container.library.resume_unfinished()
    logger.info(
        "Tutor ready: llm=%s embeddings=%s, %d interrupted book job(s) resumed",
        container.llm.model,
        container.embedding_model.model_id,
        resumed,
    )
    yield
    for queue in container.queues:
        queue.shutdown()
    flush_tracing()
    persistence.close()
    container.database.dispose()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=APP_NAME,
        version="1.0.0",
        lifespan=lifespan,
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allowed_origins,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.middleware("http")
    async def security_headers(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        response: Response = await call_next(request)
        if not request.url.path.startswith("/docs") and request.url.path != "/openapi.json":
            response.headers.update(_SECURITY_HEADERS)
        return response

    @app.exception_handler(TutorError)
    async def tutor_error_handler(_: Request, error: TutorError) -> JSONResponse:
        status_code = next(
            (code for kind, code in _ERROR_STATUS.items() if isinstance(error, kind)), status.HTTP_400_BAD_REQUEST
        )
        return JSONResponse(status_code=status_code, content={"detail": str(error)})

    @app.exception_handler(Exception)
    async def unexpected_error_handler(request: Request, error: Exception) -> JSONResponse:
        logger.exception("Unhandled error on %s %s", request.method, request.url.path, exc_info=error)
        return JSONResponse(status_code=500, content={"detail": "Something went wrong. Please try again."})

    routers = (
        health_routes,
        auth_routes,
        learner_routes,
        session_routes,
        chat_routes,
        concept_routes,
        admin_routes,
    )
    for module in routers:
        app.include_router(module.router, prefix="/api/v1")
    return app


app = create_app()
