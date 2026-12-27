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
from app.core.rate_limit import (
    RateLimiter,
    RateLimitStore,
    build_rate_limit_store,
    resolve_client_ip,
)
from app.core.security_middleware import (
    DISALLOWED_HTTP_METHODS,
    AbuseTracker,
    BodySizeLimitMiddleware,
    build_content_security_policy,
    check_request_limits,
    is_suspicious_scanner_path,
    validate_host_header,
)
from app.scheduler import start_scheduler, stop_scheduler
from app.schemas.common import ApiRootResponse
from app.schemas.health import HealthResponse
from app.services.health_service import HealthService
from app.web.legacy_routes import legacy_router
from app.web.legal_routes import legal_router
from app.web.public_routes import STATIC_DIR, public_router, render_public_home_html

logger = logging.getLogger(__name__)
_SAFE_REQ_ID = re.compile(r"^[A-Za-z0-9._\-]{1,64}$")


_API_CLIENT_UA_TOKENS = (
    "testclient",
    "okhttp",
    "python-httpx",
    "python-requests",
    "curl/",
    "wget/",
    "postman",
    "insomnia",
    "httpie",
    "aiohttp",
)


def _prefers_html(request: Request) -> bool:
    """Tarayıcı ve Google/AdSense doğrulama botlarına varsayılan olarak HTML sunar;
    yalnızca açıkça JSON isteyen veya bilinen API/test istemcilerine JSON döndürür."""
    accept = (request.headers.get("accept") or "").lower().strip()
    ua = (request.headers.get("user-agent") or "").lower().strip()

    if "application/json" in accept and (
        "text/html" not in accept or accept.startswith("application/json")
    ):
        return False
    if "text/html" not in accept and any(tok in ua for tok in _API_CLIENT_UA_TOKENS):
        return False
    return True


def _apply_security_headers(response, *, path: str, api_prefix: str, is_production: bool) -> None:
    """Tüm HTTP yanıtlarına standart güvenlik başlıklarını ekler."""
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    response.headers["Content-Security-Policy"] = build_content_security_policy(
        path=path,
        api_prefix=api_prefix,
        is_production=is_production,
    )
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin-allow-popups"
    response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    response.headers["X-Permitted-Cross-Domain-Policies"] = "none"
    response.headers["X-Download-Options"] = "noopen"
    response.headers["X-DNS-Prefetch-Control"] = "off"
    response.headers["Origin-Agent-Cluster"] = "?1"

    sensitive_prefixes = (
        f"{api_prefix}/auth",
        f"{api_prefix}/users",
        f"{api_prefix}/admin",
        f"{api_prefix}/bookmarks",
        f"{api_prefix}/preferences",
        f"{api_prefix}/devices",
        f"{api_prefix}/notifications",
        "/dashboard",
        "/sources",
        "/listing/",
        "/email-preview",
        "/actions/",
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
    abuse_tracker = AbuseTracker(
        threshold=cfg.scanner_ban_threshold,
        window_seconds=300,
        ban_seconds=cfg.scanner_ban_seconds,
    )
    application.state.rate_limit_store = store
    application.state.rate_limiter = rate_limiter
    application.state.abuse_tracker = abuse_tracker

    if cfg.cors_origins:
        application.add_middleware(
            CORSMiddleware,
            allow_origins=cfg.cors_origins,
            allow_credentials=cfg.cors_allow_credentials,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        )

    _abuse_exempt_paths = frozenset(
        {"/health", "/healthz", f"{cfg.api_v1_prefix.rstrip('/')}/health"}
    )

    @application.middleware("http")
    async def request_context_and_security_middleware(request: Request, call_next):
        incoming = (request.headers.get("x-request-id") or "").strip()
        req_id = incoming if _SAFE_REQ_ID.match(incoming) else uuid.uuid4().hex
        token = request_id_ctx.set(req_id)
        started = time.perf_counter()
        try:
            raw_path_bytes = request.scope.get("raw_path") or b""
            raw_path_str = (
                raw_path_bytes.decode("latin-1", errors="ignore")
                if isinstance(raw_path_bytes, (bytes, bytearray))
                else str(raw_path_bytes)
            )
            client_ip = resolve_client_ip(request, cfg.trusted_proxies)
            path_norm = request.url.path.rstrip("/") or "/"
            ban_remaining = (
                0 if path_norm in _abuse_exempt_paths else abuse_tracker.is_banned(client_ip)
            )
            limit_err = check_request_limits(
                request,
                max_body_bytes=cfg.max_request_body_bytes,
                max_url_length=cfg.max_url_length,
            )
            if request.method.upper() in DISALLOWED_HTTP_METHODS:
                response = JSONResponse(
                    status_code=status.HTTP_405_METHOD_NOT_ALLOWED,
                    content=_error_payload(
                        code="METHOD_NOT_ALLOWED",
                        message="Bu HTTP metodu desteklenmiyor.",
                        request_id=req_id,
                    ),
                )
            elif ban_remaining > 0:
                response = JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    content=_error_payload(
                        code="TEMPORARILY_BLOCKED",
                        message="Çok fazla geçersiz istek algılandı. Lütfen daha sonra tekrar deneyin.",
                        request_id=req_id,
                    ),
                    headers={"Retry-After": str(ban_remaining)},
                )
            elif limit_err is not None:
                err_status, err_code, err_msg = limit_err
                response = JSONResponse(
                    status_code=err_status,
                    content=_error_payload(
                        code=err_code,
                        message=err_msg,
                        request_id=req_id,
                    ),
                )
            elif is_suspicious_scanner_path(request.url.path) or (
                raw_path_str and is_suspicious_scanner_path(raw_path_str)
            ):
                triggered_ban = abuse_tracker.record_strike(client_ip)
                if triggered_ban > 0:
                    logger.warning(
                        "Tekrarlanan zafiyet taraması nedeniyle IP geçici olarak engellendi (süre=%ss).",
                        triggered_ban,
                    )
                    response = JSONResponse(
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        content=_error_payload(
                            code="TEMPORARILY_BLOCKED",
                            message="Çok fazla geçersiz istek algılandı. Lütfen daha sonra tekrar deneyin.",
                            request_id=req_id,
                        ),
                        headers={"Retry-After": str(triggered_ban)},
                    )
                else:
                    response = JSONResponse(
                        status_code=status.HTTP_404_NOT_FOUND,
                        content=_error_payload(
                            code="NOT_FOUND",
                            message="İstenen kaynak bulunamadı.",
                            request_id=req_id,
                        ),
                    )
            elif not validate_host_header(
                request.headers.get("host", ""),
                cfg.allowed_hosts,
                is_production=cfg.is_production,
            ):
                response = JSONResponse(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    content=_error_payload(
                        code="INVALID_HOST",
                        message="Geçersiz Host başlığı.",
                        request_id=req_id,
                    ),
                )
            else:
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

    # ASGI gövde boyutu kalkanı (en dış katman: Transfer-Encoding: chunked OOM koruması)
    application.add_middleware(BodySizeLimitMiddleware, max_body_bytes=cfg.max_request_body_bytes)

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
