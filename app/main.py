"""Kamu Fırsat FastAPI Backend Ana Uygulama Giriş Noktası.

- REST API sürümleme temeli: /api/v1/*
- Çekirdek uç noktalar: GET /, GET /health, GET /api/v1/health, GET /api/v1/health/database
- Güvenlik katmanları: Rate Limiting (429 + Retry-After + X-RateLimit-*), HTTP güvenlik
  başlıkları, hassas uçlarda Cache-Control: no-store, üretimde HSTS ve sertleştirilmiş CORS.
- Swagger / ReDoc / OpenAPI üretim ortamında API_DOCS_ENABLED ile yapılandırılabilir.
- Mevcut web yönetim paneli ve tarama zamanlayıcısı geriye dönük uyumlu biçimde korunur.
"""
from __future__ import annotations

import logging
import re
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from app.api.v1.router import api_v1_router
from app.core.config import ApiSettings, get_api_settings
from app.core.database import get_db, init_db
from app.core.exceptions import _error_payload, register_exception_handlers
from app.core.logging import configure_logging, request_id_ctx
from app.core.rate_limit import RateLimiter, RateLimitStore, build_rate_limit_store
from app.scheduler import start_scheduler, stop_scheduler
from app.schemas.common import ApiRootResponse
from app.schemas.health import HealthResponse
from app.services.health_service import HealthService
from app.web.legacy_routes import legacy_router
from app.web.legal_routes import legal_router
from app.web.public_routes import STATIC_DIR, public_router, render_public_home_html

logger = logging.getLogger(__name__)
_SAFE_REQ_ID = re.compile(r"^[A-Za-z0-9._\-]{1,64}$")


_WEB_CRAWLER_OR_BROWSER_UA_TOKENS = (
    "mediapartners-google",
    "adsbot-google",
    "googlebot",
    "google-site-verification",
    "google-inspectiontool",
    "google-adwords",
    "googleother",
    "google-read-aloud",
    "bingbot",
    "yandex",
    "duckduckbot",
    "facebookexternalhit",
    "twitterbot",
    "whatsapp",
    "telegrambot",
    "linkedinbot",
    "mozilla/",
)


def _prefers_html(request: Request) -> bool:
    """Tarayıcı / Google tarayıcı HTML isteği ile JSON/API istemcisini güvenle ayırır."""
    accept = (request.headers.get("accept") or "").lower().strip()
    ua = (request.headers.get("user-agent") or "").lower()

    if "text/html" in accept and not accept.startswith("application/json"):
        return True
    if "application/json" not in accept and any(tok in ua for tok in _WEB_CRAWLER_OR_BROWSER_UA_TOKENS):
        return True
    return False


def _apply_security_headers(response, *, path: str, api_prefix: str, is_production: bool) -> None:
    """Tüm HTTP yanıtlarına standart güvenlik başlıklarını ekler."""
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"

    sensitive_prefixes = (
        f"{api_prefix}/auth",
        f"{api_prefix}/users",
        f"{api_prefix}/admin",
        f"{api_prefix}/bookmarks",
        f"{api_prefix}/preferences",
        f"{api_prefix}/devices",
        f"{api_prefix}/notifications",
    )
    if path.startswith(sensitive_prefixes):
        response.headers["Cache-Control"] = "no-store"
        response.headers["Pragma"] = "no-cache"

    if is_production:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    start_scheduler()
    try:
        yield
    finally:
        stop_scheduler()


def create_app(
    api_settings: ApiSettings | None = None,
    *,
    rate_limit_store: RateLimitStore | None = None,
) -> FastAPI:
    """Yapılandırılabilir ve sertleştirilmiş FastAPI uygulama fabrikası."""
    cfg = api_settings or get_api_settings()
    configure_logging(cfg.log_level, json_format=cfg.log_json)

    application = FastAPI(
        title=cfg.app_name,
        description=(
            "Kamu Fırsat Android uygulaması ve kamu personeli ilan takip altyapısı için "
            "sürümlendirilmiş FastAPI REST API çekirdeği."
        ),
        version=cfg.app_version,
        docs_url=cfg.docs_url,
        redoc_url=cfg.redoc_url,
        openapi_url=cfg.openapi_url,
        lifespan=lifespan,
    )

    store = rate_limit_store or build_rate_limit_store(cfg)
    rate_limiter = RateLimiter(cfg, store=store)
    application.state.rate_limit_store = store
    application.state.rate_limiter = rate_limiter

    if cfg.cors_origins:
        application.add_middleware(
            CORSMiddleware,
            allow_origins=cfg.cors_origins,
            allow_credentials=cfg.cors_allow_credentials,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        )

    @application.middleware("http")
    async def request_context_and_security_middleware(request: Request, call_next):
        incoming = (request.headers.get("x-request-id") or "").strip()
        req_id = incoming if _SAFE_REQ_ID.match(incoming) else uuid.uuid4().hex
        token = request_id_ctx.set(req_id)
        started = time.perf_counter()
        try:
            rl_decision = rate_limiter.evaluate(request)
            if rl_decision is not None and not rl_decision.allowed:
                response = JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    content=_error_payload(
                        code="RATE_LIMIT_EXCEEDED",
                        message="Çok fazla istek gönderildi. Lütfen kısa bir süre sonra tekrar deneyin.",
                        request_id=req_id,
                    ),
                )
                for h_key, h_val in rl_decision.headers().items():
                    response.headers[h_key] = h_val
            else:
                response = await call_next(request)
                if rl_decision is not None:
                    for h_key, h_val in rl_decision.headers().items():
                        response.headers[h_key] = h_val

            elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
            response.headers["X-Request-ID"] = req_id
            response.headers["X-API-Version"] = "v1"
            _apply_security_headers(
                response,
                path=request.url.path,
                api_prefix=cfg.api_v1_prefix,
                is_production=cfg.is_production,
            )
            logger.info(
                "%s %s -> %s (%.2f ms)",
                request.method,
                request.url.path,
                response.status_code,
                elapsed_ms,
            )
            return response
        finally:
            request_id_ctx.reset(token)

    register_exception_handlers(application)

    # ---- Kök ve Uygulama Sağlık Uç Noktaları ----
    @application.get(
        "/",
        response_model=ApiRootResponse,
        tags=["System"],
        summary="API Kök Durumu",
        description=(
            "API istemcileri için servisin ayakta olduğunu gösteren JSON yanıtı döndürür. "
            "Tarayıcıdan (Accept: text/html) erişildiğinde halka açık Kamu Fırsat web sitesini açar."
        ),
    )
    def root(request: Request):
        if _prefers_html(request):
            db_dep = request.app.dependency_overrides.get(get_db, get_db)
            db_gen = db_dep()
            db_session = next(db_gen)
            try:
                return render_public_home_html(request, db_session)
            finally:
                try:
                    db_gen.close()
                except Exception:
                    pass
        return HealthService(cfg).get_root_info()

    @application.head("/", include_in_schema=False)
    def root_head(request: Request) -> Response:
        media_type = "text/html; charset=utf-8" if _prefers_html(request) else "application/json"
        return Response(status_code=status.HTTP_200_OK, media_type=media_type)

    @application.get(
        "/health",
        response_model=HealthResponse,
        tags=["Health"],
        summary="Uygulama Sağlık Kontrolü",
        description="FastAPI uygulamasının çalıştığını doğrular; gizli bilgi döndürmez.",
    )
    def app_health() -> HealthResponse:
        return HealthService(cfg).get_app_health()

    # ---- Sürümlendirilmiş REST API (/api/v1/*) ----
    application.include_router(api_v1_router, prefix=cfg.api_v1_prefix)

    # ---- Statik Web & PWA Dosyaları (/static/*) ----
    if STATIC_DIR.exists():
        application.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    # ---- Halka Açık Kamu Fırsat Web Sitesi & PWA/SEO Rotaları (OpenAPI Dışı) ----
    application.include_router(public_router)

    # ---- Kamuya Açık Yasal / KVKK / Play Store Sayfaları (/legal/*, OpenAPI Dışı) ----
    application.include_router(legal_router)

    # ---- Mevcut Web Yönetim Paneli (Geriye Dönük Uyumlu, OpenAPI Dışı) ----
    application.include_router(legacy_router)

    return application


app = create_app()
