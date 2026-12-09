"""Merkezi uygulama hata sınıfları ve FastAPI global hata yakalayıcıları.

- İstemciye asla stack trace, SQL sorgusu, DATABASE_URL veya parola döndürülmez.
- Tüm API hataları tutarlı ErrorResponse JSON biçiminde ve request_id ile döner.
"""
from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import request_id_ctx

logger = logging.getLogger(__name__)


class AppError(Exception):
    """Uygulama katmanından fırlatılan kontrollü ve güvenli temel hata."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        code: str = "APPLICATION_ERROR",
        details: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code
        self.details = details
        self.headers = headers


class BadRequestError(AppError):
    def __init__(self, message: str = "Geçersiz istek.", details: dict[str, Any] | None = None) -> None:
        super().__init__(
            message,
            status_code=status.HTTP_400_BAD_REQUEST,
            code="BAD_REQUEST",
            details=details,
        )


class UnauthorizedError(AppError):
    def __init__(
        self,
        message: str = "Kimlik doğrulaması gerekli.",
        details: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(
            message,
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="UNAUTHORIZED",
            details=details,
            headers=headers or {"WWW-Authenticate": "Bearer"},
        )


class ForbiddenError(AppError):
    def __init__(self, message: str = "Bu işlem için yetkiniz bulunmamaktadır.", details: dict[str, Any] | None = None) -> None:
        super().__init__(
            message,
            status_code=status.HTTP_403_FORBIDDEN,
            code="FORBIDDEN",
            details=details,
        )


class NotFoundError(AppError):
    def __init__(self, message: str = "İstenen kaynak bulunamadı.", details: dict[str, Any] | None = None) -> None:
        super().__init__(
            message,
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            details=details,
        )


class ConflictError(AppError):
    def __init__(self, message: str = "Kaynak çakışması oluştu.", details: dict[str, Any] | None = None) -> None:
        super().__init__(
            message,
            status_code=status.HTTP_409_CONFLICT,
            code="CONFLICT",
            details=details,
        )


class TooManyRequestsError(AppError):
    def __init__(
        self,
        message: str = "Çok fazla istek gönderildi. Lütfen daha sonra tekrar deneyin.",
        *,
        code: str = "RATE_LIMIT_EXCEEDED",
        retry_after: int | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        merged_headers: dict[str, str] = dict(headers or {})
        if retry_after is not None:
            merged_headers["Retry-After"] = str(max(1, int(retry_after)))
        super().__init__(
            message,
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            code=code,
            headers=merged_headers or None,
        )


class DatabaseUnavailableError(AppError):
    def __init__(self, message: str = "Veritabanı bağlantısı şu anda kullanılamıyor.") -> None:
        super().__init__(
            message,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="DATABASE_UNAVAILABLE",
        )


def _error_payload(
    *,
    code: str,
    message: str,
    request_id: str,
    details: Any = None,
) -> dict[str, Any]:
    err: dict[str, Any] = {
        "code": code,
        "message": message,
        "request_id": request_id,
    }
    if details is not None:
        err["details"] = details
    return {"error": err, "detail": message}


def register_exception_handlers(app: FastAPI) -> None:
    """FastAPI uygulamasına merkezi hata yakalayıcılarını kaydeder."""

    @app.exception_handler(AppError)
    async def handle_app_error(_: Request, exc: AppError) -> JSONResponse:
        req_id = request_id_ctx.get("-")
        logger.warning("Uygulama hatası [%s] (%d): %s", exc.code, exc.status_code, exc.message)
        return JSONResponse(
            status_code=exc.status_code,
            headers=exc.headers,
            content=_error_payload(
                code=exc.code,
                message=exc.message,
                request_id=req_id,
                details=exc.details,
            ),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        req_id = request_id_ctx.get("-")
        sanitized = [
            {
                "loc": [str(part) for part in err.get("loc", [])],
                "msg": str(err.get("msg", "Geçersiz değer")),
                "type": str(err.get("type", "value_error")),
            }
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422),
            content=_error_payload(
                code="VALIDATION_ERROR",
                message="İstek parametreleri doğrulamadan geçemedi.",
                request_id=req_id,
                details=sanitized,
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        req_id = request_id_ctx.get("-")
        msg = str(exc.detail) if exc.detail else "HTTP isteği işlenemedi."
        return JSONResponse(
            status_code=exc.status_code,
            headers=exc.headers,
            content=_error_payload(
                code=f"HTTP_{exc.status_code}",
                message=msg,
                request_id=req_id,
            ),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        req_id = request_id_ctx.get("-")
        logger.exception(
            "Beklenmeyen sunucu hatası (%s %s): %s",
            request.method,
            request.url.path,
            exc.__class__.__name__,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_payload(
                code="INTERNAL_SERVER_ERROR",
                message="Beklenmeyen bir sunucu hatası oluştu.",
                request_id=req_id,
            ),
        )
