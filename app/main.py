from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.api.bootstrap import router as bootstrap_router
from app.api.v1 import router as v1_router
from app.api.v1 import chat as chat_module
from app.api.v1.health import health
from app.api.v2 import router as v2_router
from app.core.config import settings
from app.core.telemetry import configure_telemetry
from app.db.session import create_schema, engine
from app.seed import seed_demo_data
from app.services.llm_service import llm_service
from app.services.vector_store import azure_search


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response: Response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        if settings.app_env in {"uat", "prod"}:
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        response.headers.setdefault("Cache-Control", "no-store" if request.url.path.endswith("stream") else "no-cache")
        return response


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_telemetry()
    try:
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        if not getattr(app, "_is_instrumented_by_opentelemetry", False):
            FastAPIInstrumentor.instrument_app(app)
    except Exception:
        pass
    if settings.auto_create_db:
        await create_schema()
    await seed_demo_data()
    yield
    await llm_service.close()
    await azure_search.close()
    await engine.dispose()


app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept", "X-Dev-Token", "X-Dev-User", "X-Dev-Role", "Idempotency-Key"],
)
app.add_middleware(SecurityHeadersMiddleware)
app.include_router(v1_router, prefix="/api/v1")
app.include_router(v2_router)
app.include_router(bootstrap_router)
app.include_router(chat_module.router)
app.add_api_route("/api/health", health, methods=["GET"], tags=["health"])


@app.get("/")
async def root():
    return {"name": settings.app_name, "docs": "/docs", "version": "1.0.0"}



