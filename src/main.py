from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from src.api import agents, analytics, auth, calls, health, policies, reviews, stream
from src.core.config import get_settings
from src.core.logging import configure_logging, get_logger
from src.core.security import rate_limiter
from src.persistence.database import init_db, session_scope
from src.policy_engine.loader import sync_policies_to_db

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    configure_logging(settings.log_level, redact_pii=settings.redact_pii_in_logs)
    init_db()
    with session_scope() as db:
        bundle_ver = sync_policies_to_db(db)
        logger.info("Initialized policy bundle", extra={"bundle_version": bundle_ver})
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="VoiceGuard AI — Voice Agent Safety & Invariant Verification Platform",
        version="2.0.0",
        description="Continuous safety auditing, invariant verification, risk scoring, and monitoring platform for autonomous voice agents.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def rate_limit_and_payload_guard(request: Request, call_next):
        client_host = request.client.host if request.client else "unknown"
        if request.url.path.startswith("/api/") and not rate_limiter.check(
            client_host, settings.rate_limit_per_minute
        ):
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={
                    "error": "RATE_LIMIT_EXCEEDED",
                    "detail": "Rate limit exceeded. Please retry after a short interval.",
                },
            )

        content_len = request.headers.get("content-length")
        if content_len and content_len.isdigit() and int(content_len) > settings.max_payload_bytes:
            return JSONResponse(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                content={
                    "error": "PAYLOAD_TOO_LARGE",
                    "detail": f"Request exceeds maximum allowed size of {settings.max_payload_bytes} bytes.",
                },
            )
        if request.method in {"POST", "PUT", "PATCH"}:
            body = await request.body()
            if len(body) > settings.max_payload_bytes:
                return JSONResponse(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    content={
                        "error": "PAYLOAD_TOO_LARGE",
                        "detail": f"Request exceeds maximum allowed size of {settings.max_payload_bytes} bytes.",
                    },
                )
        return await call_next(request)

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(_request: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=jsonable_encoder(
                {
                    "error": "VALIDATION_ERROR",
                    "detail": "Malformed or invalid request payload.",
                    "errors": exc.errors(),
                }
            ),
        )

    @app.get("/metrics", include_in_schema=False)
    def prometheus_metrics() -> Response:
        return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(agents.router)
    app.include_router(calls.router)
    app.include_router(policies.router)
    app.include_router(reviews.router)
    app.include_router(analytics.router)
    app.include_router(stream.router)

    return app


app = create_app()
