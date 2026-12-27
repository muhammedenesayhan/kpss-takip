"""Web ve API katmanı için Google AdSense uyumlu derinlemesine savunma yardımcıları.

Kapsam:
- Otomatik zafiyet tarayıcı / gizli dosya yoklama yollarını (scanner probes) hızlı reddetme
- Üretim ortamında Host başlığı doğrulama (IPv6 köşeli parantez ve port temizleme dahil)
- HTML (AdSense uyumlu) ve REST API (strict default-src 'none') için CSP başlığı üretimi
- Null byte, URL uzunluğu ve Content-Length istek limiti kontrolleri
"""
from __future__ import annotations

import ipaddress
import json
import math
import threading
import time
from collections import deque
from collections.abc import Sequence
from urllib.parse import unquote

from fastapi import Request

DISALLOWED_HTTP_METHODS: frozenset[str] = frozenset({"TRACE", "TRACK", "CONNECT"})

_EXACT_BLOCKED_SEGMENTS: frozenset[str] = frozenset(
    {
        "wp-admin",
        "wp-login.php",
        "wp-config.php",
        "xmlrpc.php",
        "wlwmanifest.xml",
        "autodiscover.xml",
        "phpmyadmin",
        "pma",
        "cgi-bin",
        "actuator",
        "server-status",
        "server-info",
        "config.php",
        "configuration.php",
        "eval-stdin.php",
        "backup.sql",
        "dump.sql",
        "db.sqlite",
        "db.sqlite3",
        "database.sql",
        "sftp-config.json",
        "id_rsa",
        "id_ed25519",
        "boaform",
        "solr",
        ".htaccess",
        ".htpasswd",
        ".git",
        ".aws",
        ".ssh",
        ".env",
    }
)

_BLOCKED_PATH_SUBSTRINGS: tuple[str, ...] = (
    "/vendor/phpunit",
    "/etc/passwd",
    "/etc/shadow",
    "/proc/self",
    "/debug/vars",
    "/debug/pprof",
    "/manager/html",
    "/wp-content/",
    "/wp-includes/",
    "/.svn/",
    "/.hg/",
)

_BLOCKED_SEGMENT_PREFIXES: tuple[str, ...] = (
    ".env",
    ".git",
    ".aws",
    ".ssh",
    ".htaccess",
    ".htpasswd",
)


def _strip_host_port(raw: str) -> str | None:
    """Host başlığından port bilgisini güvenli biçimde ayırır; geçersiz biçimde None döner."""
    value = (raw or "").strip().lower()
    if not value:
        return None
    if any(ch.isspace() or ch in {"/", "\\", "@", "?", "#"} for ch in value):
        return None
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        return None

    if value.startswith("["):
        closing = value.find("]")
        if closing == -1:
            return None
        host_part = value[1:closing]
        rest = value[closing + 1 :]
        if not host_part or ":" not in host_part:
            return None
        if rest:
            if not rest.startswith(":"):
                return None
            port_str = rest[1:]
            if not (port_str.isascii() and port_str.isdigit()):
                return None
            port = int(port_str)
            if not (1 <= port <= 65535):
                return None
        return host_part

    if value.count(":") > 1:
        # Köşeli parantezsiz çoklu ':' RFC 7230 Host başlığında geçersizdir
        return None
    if ":" in value:
        host_part, port_str = value.split(":", 1)
        if not host_part or not (port_str.isascii() and port_str.isdigit()):
            return None
        port = int(port_str)
        if not (1 <= port <= 65535):
            return None
        return host_part

    return value


def is_suspicious_scanner_path(path: str) -> bool:
    """Otomatik zafiyet tarayıcı ve gizli dosya yoklamalarını tespit eder.

    `/.well-known/security.txt` standart güvenlik bildirimi dosyasına izin verilir.
    """
    if not path:
        return False

    raw_lower = path.lower()
    if "\x00" in raw_lower or "%00" in raw_lower:
        return True

    decoded_lower = unquote(raw_lower)
    if "\x00" in decoded_lower:
        return True

    if ".." in raw_lower or ".." in decoded_lower:
        return True

    normalized = "/" + decoded_lower.lstrip("/")
    if normalized == "/.well-known/security.txt":
        return False

    for candidate in (raw_lower, decoded_lower):
        norm_cand = "/" + candidate.lstrip("/")
        if any(sub in norm_cand for sub in _BLOCKED_PATH_SUBSTRINGS):
            return True
        segments = [seg for seg in candidate.split("/") if seg]
        for seg in segments:
            if seg in _EXACT_BLOCKED_SEGMENTS:
                return True
            if seg.startswith(_BLOCKED_SEGMENT_PREFIXES):
                return True

    return False


def _normalize_allowed_host(raw: str) -> str | None:
    """ALLOWED_HOSTS girdisini normalize eder (çıplak IPv6 dahil)."""
    value = (raw or "").strip().lower()
    if not value:
        return None
    if ":" in value and not value.startswith("["):
        try:
            ipaddress.IPv6Address(value)
            return value
        except ValueError:
            pass
    return _strip_host_port(value)


def validate_host_header(
    host: str,
    allowed_hosts: Sequence[str],
    *,
    is_production: bool,
) -> bool:
    """Üretim ortamında Host başlığını izinli alan adları listesiyle doğrular."""
    if not is_production:
        return True

    normalized_host = _strip_host_port(host)
    if not normalized_host:
        return False

    allowed_set: set[str] = set()
    for entry in allowed_hosts:
        clean = _normalize_allowed_host(entry)
        if clean:
            allowed_set.add(clean)

    return normalized_host in allowed_set


def build_content_security_policy(
    *,
    path: str,
    api_prefix: str,
    is_production: bool,
) -> str:
    """API uçları için katı, HTML sayfaları için Google AdSense uyumlu CSP başlığı üretir."""
    prefix = (api_prefix or "/api/v1").strip().rstrip("/") or "/api/v1"
    if path == prefix or path.startswith(prefix + "/"):
        return "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"

    directives = [
        "default-src 'self'",
        "base-uri 'self'",
        "object-src 'none'",
        "form-action 'self'",
        "frame-ancestors 'none'",
        (
            "script-src 'self' 'unsafe-inline' "
            "https://pagead2.googlesyndication.com "
            "https://googleads.g.doubleclick.net "
            "https://tpc.googlesyndication.com "
            "https://ep1.adtrafficquality.google "
            "https://ep2.adtrafficquality.google "
            "https://fundingchoicesmessages.google.com "
            "https://www.googletagservices.com "
            "https://www.google.com"
        ),
        "style-src 'self' 'unsafe-inline'",
        "img-src 'self' https: data:",
        "font-src 'self' data:",
        (
            "connect-src 'self' "
            "https://pagead2.googlesyndication.com "
            "https://googleads.g.doubleclick.net "
            "https://ep1.adtrafficquality.google "
            "https://ep2.adtrafficquality.google "
            "https://fundingchoicesmessages.google.com"
        ),
        (
            "frame-src 'self' "
            "https://googleads.g.doubleclick.net "
            "https://tpc.googlesyndication.com "
            "https://ep1.adtrafficquality.google "
            "https://ep2.adtrafficquality.google "
            "https://fundingchoicesmessages.google.com "
            "https://www.google.com"
        ),
    ]
    if is_production:
        directives.append("upgrade-insecure-requests")
    return "; ".join(directives)


def check_request_limits(
    request: Request,
    *,
    max_body_bytes: int,
    max_url_length: int,
) -> tuple[int, str, str] | None:
    """Null byte, aşırı uzun URL ve aşırı büyük/geçersiz Content-Length denetimi."""
    raw_path_bytes = request.scope.get("raw_path") or b""
    raw_path_str = (
        raw_path_bytes.decode("latin-1", errors="ignore")
        if isinstance(raw_path_bytes, (bytes, bytearray))
        else str(raw_path_bytes)
    )
    path_str = request.url.path or ""

    raw_query_bytes = request.scope.get("query_string") or b""
    raw_query_str = (
        raw_query_bytes.decode("latin-1", errors="ignore")
        if isinstance(raw_query_bytes, (bytes, bytearray))
        else str(raw_query_bytes)
    )
    query_str = request.url.query or ""

    for part in (raw_path_str, path_str, raw_query_str, query_str):
        low = part.lower()
        if "\x00" in low or "%00" in low:
            return (400, "INVALID_REQUEST", "Geçersiz istek yolu veya sorgu parametresi.")

    full_target = f"{path_str}?{query_str}" if query_str else path_str
    raw_target = f"{raw_path_str}?{raw_query_str}" if raw_query_str else raw_path_str
    if max(len(full_target), len(raw_target)) > max_url_length:
        return (414, "URI_TOO_LONG", "İstek adresi izin verilen maksimum uzunluğu aşıyor.")

    cl_values = request.headers.getlist("content-length")
    if cl_values:
        parsed_values: list[int] = []
        for raw_cl in cl_values:
            cl_clean = (raw_cl or "").strip()
            if not cl_clean:
                continue
            if not (cl_clean.isascii() and cl_clean.isdigit()):
                return (400, "INVALID_REQUEST", "Geçersiz Content-Length başlığı.")
            parsed_values.append(int(cl_clean))
        if parsed_values:
            if len(set(parsed_values)) > 1:
                return (400, "INVALID_REQUEST", "Çelişkili Content-Length başlığı.")
            if parsed_values[0] > max_body_bytes:
                return (413, "PAYLOAD_TOO_LARGE", "İstek gövdesi izin verilen maksimum boyutu aşıyor.")

    return None


class AbuseTracker:
    """Thread-safe, bellek sınırlı IP tabanlı tarayıcı / brute-force soğutma (cooldown) izleyicisi."""

    def __init__(
        self,
        *,
        threshold: int = 10,
        window_seconds: int = 300,
        ban_seconds: int = 900,
        max_tracked_ips: int = 10000,
    ) -> None:
        self._threshold = max(1, int(threshold))
        self._window = max(1, int(window_seconds))
        self._ban_seconds = max(1, int(ban_seconds))
        self._max_ips = max(100, int(max_tracked_ips))
        self._lock = threading.Lock()
        self._strikes: dict[str, deque[float]] = {}
        self._banned_until: dict[str, float] = {}

    def _prune_locked(self, now: float) -> None:
        expired_bans = [ip for ip, until in self._banned_until.items() if until <= now]
        for ip in expired_bans:
            self._banned_until.pop(ip, None)

        if len(self._strikes) > self._max_ips:
            cutoff = now - self._window
            stale_ips = [ip for ip, dq in self._strikes.items() if not dq or dq[-1] <= cutoff]
            for ip in stale_ips:
                self._strikes.pop(ip, None)
            if len(self._strikes) > self._max_ips:
                # En eski kayıtları atarak bellek taşmasını önle
                for ip in list(self._strikes.keys())[: len(self._strikes) - self._max_ips]:
                    self._strikes.pop(ip, None)

    def is_banned(self, key: str) -> int:
        """İstemci kilitliyse kalan saniyeyi, değilse 0 döndürür."""
        now = time.monotonic()
        with self._lock:
            until = self._banned_until.get(key)
            if until is None:
                return 0
            remaining = until - now
            if remaining <= 0:
                self._banned_until.pop(key, None)
                return 0
            return max(1, math.ceil(remaining))

    def record_strike(self, key: str) -> int:
        """İhlal kaydeder; eşik aşılırsa geçici engel başlatıp kalan saniyeyi döndürür."""
        now = time.monotonic()
        cutoff = now - self._window
        with self._lock:
            self._prune_locked(now)
            existing_until = self._banned_until.get(key)
            if existing_until is not None and existing_until > now:
                return max(1, math.ceil(existing_until - now))
            dq = self._strikes.setdefault(key, deque())
            while dq and dq[0] <= cutoff:
                dq.popleft()
            dq.append(now)
            if len(dq) >= self._threshold:
                self._strikes.pop(key, None)
                self._banned_until[key] = now + self._ban_seconds
                return self._ban_seconds
            return 0

    def clear(self, key: str) -> None:
        with self._lock:
            self._strikes.pop(key, None)
            self._banned_until.pop(key, None)

    def reset(self) -> None:
        with self._lock:
            self._strikes.clear()
            self._banned_until.clear()


class BodySizeLimitMiddleware:
    """Transfer-Encoding: chunked dahil tüm HTTP gövdelerinde gerçek byte sayımı yapan ASGI kalkanı."""

    def __init__(self, app, *, max_body_bytes: int) -> None:
        self.app = app
        self._max_body_bytes = max(1, int(max_body_bytes))

    async def __call__(self, scope, receive, send) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        total_received = 0
        response_started = False
        sent_413 = False

        async def _send_413() -> None:
            nonlocal response_started, sent_413
            if response_started or sent_413:
                return
            sent_413 = True
            response_started = True
            payload = json.dumps(
                {
                    "error": {
                        "code": "PAYLOAD_TOO_LARGE",
                        "message": "İstek gövdesi izin verilen maksimum boyutu aşıyor.",
                        "request_id": "-",
                    }
                },
                ensure_ascii=False,
            ).encode("utf-8")
            await send(
                {
                    "type": "http.response.start",
                    "status": 413,
                    "headers": [
                        (b"content-type", b"application/json; charset=utf-8"),
                        (b"content-length", str(len(payload)).encode("ascii")),
                        (b"x-content-type-options", b"nosniff"),
                        (b"x-frame-options", b"DENY"),
                        (b"cache-control", b"no-store"),
                    ],
                }
            )
            await send({"type": "http.response.body", "body": payload})

        async def _send_wrapper(message) -> None:
            nonlocal response_started
            if sent_413:
                return
            if message.get("type") == "http.response.start":
                response_started = True
            await send(message)

        async def _receive_wrapper():
            nonlocal total_received
            if sent_413:
                return {"type": "http.request", "body": b"", "more_body": False}
            message = await receive()
            if message.get("type") == "http.request":
                chunk = message.get("body") or b""
                total_received += len(chunk)
                if total_received > self._max_body_bytes:
                    await _send_413()
                    return {"type": "http.request", "body": b"", "more_body": False}
            return message

        await self.app(scope, _receive_wrapper, _send_wrapper)


__all__ = [
    "AbuseTracker",
    "BodySizeLimitMiddleware",
    "DISALLOWED_HTTP_METHODS",
    "build_content_security_policy",
    "check_request_limits",
    "is_suspicious_scanner_path",
    "validate_host_header",
]
