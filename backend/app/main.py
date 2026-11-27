from fastapi import APIRouter, FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded

from app.api.routes import applicants, auth, documents, monitoring, rag, reports, verification
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.rate_limit import limiter
from app.middleware.request_logging import RequestLoggingMiddleware

settings = get_settings()
configure_logging(debug=settings.debug)


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description=(
            "Production-oriented AI-Powered Loan Document Processing & Verification API. "
            "Assists loan officers with OCR, document classification, structured extraction, "
            "cross-document verification, deterministic financial analytics, and grounded RAG Q&A."
        ),
        openapi_url=f"{settings.api_v1_prefix}/openapi.json",
        docs_url="/docs",
        redoc_url="/redoc",
    )

    app.state.limiter = limiter

    @app.exception_handler(RateLimitExceeded)
    async def rate_limit_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content={"detail": "Rate limit exceeded. Please retry later."},
        )

    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health", tags=["System"])
    def health_check() -> dict[str, str]:
        return {"status": "ok", "service": settings.app_name, "environment": settings.app_env}

    api_v1 = APIRouter(prefix=settings.api_v1_prefix)
    api_v1.include_router(auth.router)
    api_v1.include_router(applicants.router)
    api_v1.include_router(documents.router)
    api_v1.include_router(verification.router)
    api_v1.include_router(rag.router)
    api_v1.include_router(reports.router)
    api_v1.include_router(monitoring.router)
    app.include_router(api_v1)

    return app


app = create_app()
