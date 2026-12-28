"""Thread-safe sliding-window hız sınırlama (Rate Limiting) ve güvenilir IP çözümleme.

- RateLimitStore protokolü hem yerel bellek içi (InMemorySlidingWindowStore) hem de
  çoklu Uvicorn worker / konteyner ölçeği için atomik Redis Lua sliding-window
  (RedisSlidingWindowStore) depolarını destekler.
- Redis geçici olarak erişilemez olursa servisi çökertmeden ve hız sınırını kapatmadan
  güvenli biçimde yerel InMemorySlidingWindowStore fallback'ine geçer; Redis parolaları
  loglarda daima maskelenir.
- X-Forwarded-For başlığı yalnızca yapılandırılmış TRUSTED_PROXIES listesinden gelen
  isteklerde dikkate alınır; güvenilmeyen istemcilerin IP spoofing denemeleri engellenir.
- Sağlık kontrolü uçları (/health, /healthz, /api/v1/health, /api/v1/health/database)
  hız sınırından muaftır.
"""
from __future__ import annotations

import ipaddress
import logging
import math
import threading
import time
import uuid
from collections import deque
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from fastapi import Request

from app.core.config import ApiSettings
from app.core.logging import mask_sensitive_text

logger = logging.getLogger(__name__)

_REDIS_SLIDING_WINDOW_LUA = """
local key = KEYS[1]
local now_ms = tonumber(ARGV[1])
local window_ms = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
local member = ARGV[4]

local cutoff = now_ms - window_ms
redis.call('ZREMRANGEBYSCORE', key, '-inf', cutoff)

local count = redis.call('ZCARD', key)
if count >= limit then
    local oldest_pair = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
    local oldest_ms = now_ms
    if oldest_pair and #oldest_pair >= 2 then
        oldest_ms = tonumber(oldest_pair[2])
    end
    local retry_ms = (oldest_ms + window_ms) - now_ms
    if retry_ms < 1000 then
        retry_ms = 1000
    end
    return {0, 0, math.ceil(retry_ms / 1000)}
end

redis.call('ZADD', key, now_ms, member)
redis.call('PEXPIRE', key, window_ms + 1000)

local new_count = count + 1
local remaining = limit - new_count
if remaining < 0 then
    remaining = 0
end

local oldest_pair = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
local oldest_ms = now_ms
if oldest_pair and #oldest_pair >= 2 then
    oldest_ms = tonumber(oldest_pair[2])
end
local reset_ms = (oldest_ms + window_ms) - now_ms
if reset_ms < 1000 then
    reset_ms = 1000
end
return {1, remaining, math.ceil(reset_ms / 1000)}
""".strip()


@dataclass(frozen=True)
class RateLimitRule:
    """Belirli bir uç nokta grubu için pencere ve maksimum istek politikası."""

    bucket: str
    limit: int
    window_seconds: int


@dataclass(frozen=True)
class RateLimitDecision:
    """Hız sınırı değerlendirme sonucu ve istemciye dönülecek HTTP başlıkları."""

    allowed: bool
    limit: int
    remaining: int
    reset_epoch: int
    retry_after: int

    def headers(self) -> dict[str, str]:
        hdrs = {
            "X-RateLimit-Limit": str(self.limit),
            "X-RateLimit-Remaining": str(max(0, self.remaining)),
            "X-RateLimit-Reset": str(self.reset_epoch),
        }
        if not self.allowed:
            hdrs["Retry-After"] = str(max(1, self.retry_after))
        return hdrs


class RateLimitStore(Protocol):
    """Hız sınırı sayaç mağazası soyutlaması (yerel bellek veya ileride Redis)."""

    def check_and_record(self, key: str, *, limit: int, window_seconds: int) -> RateLimitDecision:
        ...

    def reset(self) -> None:
        ...


class InMemorySlidingWindowStore:
    """Thread-safe sliding-window hız sınırı deposu."""

    def __init__(self, *, max_keys: int = 10000) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = {}
        self._max_keys = max_keys

    def check_and_record(self, key: str, *, limit: int, window_seconds: int) -> RateLimitDecision:
        now_mono = time.monotonic()
        now_wall = time.time()
        cutoff = now_mono - window_seconds

        with self._lock:
            q = self._buckets.get(key)
            if q is None:
                if len(self._buckets) >= self._max_keys:
                    self._prune_expired_locked(cutoff)
                q = deque()
                self._buckets[key] = q

            while q and q[0] <= cutoff:
                q.popleft()

            count = len(q)
            if count >= limit:
                oldest = q[0] if q else now_mono
                retry_after = max(1, math.ceil((oldest + window_seconds) - now_mono))
                reset_epoch = int(math.ceil(now_wall + retry_after))
                return RateLimitDecision(
                    allowed=False,
                    limit=limit,
                    remaining=0,
                    reset_epoch=reset_epoch,
                    retry_after=retry_after,
                )

            q.append(now_mono)
            remaining = max(0, limit - len(q))
            oldest = q[0]
            seconds_to_reset = max(1, math.ceil((oldest + window_seconds) - now_mono))
            reset_epoch = int(math.ceil(now_wall + seconds_to_reset))
            return RateLimitDecision(
                allowed=True,
                limit=limit,
                remaining=remaining,
                reset_epoch=reset_epoch,
                retry_after=0,
            )

    def _prune_expired_locked(self, cutoff: float) -> None:
        stale = [k for k, dq in self._buckets.items() if not dq or dq[-1] <= cutoff]
        for k in stale:
            del self._buckets[k]

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


class RedisSlidingWindowStore:
    """Çoklu worker / konteyner için atomik Redis Lua sliding-window hız sınırı deposu.

    - Redis erişim/zaman aşımı hatalarında servisi çökertmez ve hız sınırını kapatmaz;
      güvenli yerel InMemorySlidingWindowStore fallback'ine düşerek parolasız uyarı yazar.
    - İstemci enjeksiyonu (client=...) ile Redis sunucusu gerektirmeyen deterministik
      çoklu-worker testlerini destekler.
    """

    def __init__(
        self,
        redis_url: str = "",
        *,
        prefix: str = "kamu_firsat:rl",
        client: Any | None = None,
        fallback_store: InMemorySlidingWindowStore | None = None,
        socket_timeout: float = 1.5,
        socket_connect_timeout: float = 1.5,
    ) -> None:
        self._masked_url = mask_sensitive_text(redis_url) if redis_url else "<injected-client>"
        self._prefix = (prefix or "kamu_firsat:rl").strip().rstrip(":") or "kamu_firsat:rl"
        self._fallback = fallback_store or InMemorySlidingWindowStore()
        self._fallback_count = 0

        if client is not None:
            self._client = client
        elif redis_url:
            import redis

            self._client = redis.Redis.from_url(
                redis_url,
                decode_responses=True,
                socket_timeout=socket_timeout,
                socket_connect_timeout=socket_connect_timeout,
            )
        else:
            raise ValueError("RedisSlidingWindowStore için redis_url veya client zorunludur.")

    @property
    def fallback_count(self) -> int:
        return self._fallback_count

    @property
    def masked_url(self) -> str:
        return self._masked_url

    def _full_key(self, key: str) -> str:
        return f"{self._prefix}:{key}"

    def check_and_record(self, key: str, *, limit: int, window_seconds: int) -> RateLimitDecision:
        now_wall = time.time()
        now_ms = int(now_wall * 1000)
        window_ms = int(window_seconds * 1000)
        member = f"{now_ms}:{uuid.uuid4().hex}"
        full_key = self._full_key(key)

        try:
            raw_result = self._client.eval(
                _REDIS_SLIDING_WINDOW_LUA,
                1,
                full_key,
                now_ms,
                window_ms,
                int(limit),
                member,
            )
            allowed = bool(int(raw_result[0]))
            remaining = max(0, int(raw_result[1]))
            wait_seconds = max(1, int(raw_result[2]))
            reset_epoch = int(math.ceil(now_wall + wait_seconds))
            return RateLimitDecision(
                allowed=allowed,
                limit=limit,
                remaining=remaining if allowed else 0,
                reset_epoch=reset_epoch,
                retry_after=0 if allowed else wait_seconds,
            )
        except Exception as exc:
            self._fallback_count += 1
            safe_err = mask_sensitive_text(str(exc))
            logger.warning(
                "Redis hız sınırı mağazasına erişilemedi (%s, %s: %s); yerel bellek fallback kullanılıyor.",
                self._masked_url,
                exc.__class__.__name__,
                safe_err,
            )
            return self._fallback.check_and_record(
                key,
                limit=limit,
                window_seconds=window_seconds,
            )

    def reset(self) -> None:
        try:
            if hasattr(self._client, "scan_iter"):
                keys = list(self._client.scan_iter(match=f"{self._prefix}:*"))
                if keys:
                    self._client.delete(*keys)
        except Exception as exc:
            logger.warning(
                "Redis hız sınırı anahtarları sıfırlanamadı (%s: %s).",
                self._masked_url,
                mask_sensitive_text(str(exc)),
            )
        finally:
            self._fallback.reset()


def build_rate_limit_store(
    settings: ApiSettings,
    *,
    redis_client: Any | None = None,
) -> RateLimitStore:
    """Yapılandırmaya göre Redis veya yerel bellek hız sınırı mağazasını üretir."""
    if redis_client is not None or (settings.rate_limit_redis_url or "").strip():
        return RedisSlidingWindowStore(
            redis_url=settings.rate_limit_redis_url,
            prefix=settings.rate_limit_redis_prefix,
            client=redis_client,
        )
    return InMemorySlidingWindowStore()


def _ip_matches_trusted_proxy(peer_ip: str, trusted_proxies: Sequence[str]) -> bool:
    if not peer_ip or not trusted_proxies:
        return False
    cleaned_peer = peer_ip.strip()
    for entry in trusted_proxies:
        item = entry.strip()
        if not item:
            continue
        if cleaned_peer == item:
            return True
        try:
            addr = ipaddress.ip_address(cleaned_peer)
            net = ipaddress.ip_network(item, strict=False)
            if addr in net:
                return True
        except ValueError:
            continue
    return False


def resolve_client_ip(request: Request, trusted_proxies: Sequence[str]) -> str:
    """Güvenilir proxy listesine göre sahte X-Forwarded-For başlıklarını engelleyerek IP çözer."""
    peer_ip = (request.client.host if request.client and request.client.host else "").strip()
    if not peer_ip:
        return "unknown"

    if _ip_matches_trusted_proxy(peer_ip, trusted_proxies):
        xff = (request.headers.get("x-forwarded-for") or "").strip()
        if xff:
            # Proxy zincirinde sağdan sola ilk güvenilmeyen IP'yi seç (anti-spoofing)
            parts = [p.strip() for p in xff.split(",") if p.strip()]
            for candidate in reversed(parts):
                if not _ip_matches_trusted_proxy(candidate, trusted_proxies):
                    return candidate[:64]
            if parts:
                return parts[0][:64]

    return peer_ip[:64]


class RateLimiter:
    """Uç nokta tabanlı politika seçimi ve hız sınırı denetimi."""

    def __init__(self, settings: ApiSettings, *, store: RateLimitStore | None = None) -> None:
        self._settings = settings
        self._store: RateLimitStore = store or InMemorySlidingWindowStore()
        self._prefix = settings.api_v1_prefix.rstrip("/")

    def match_rule(self, method: str, path: str) -> RateLimitRule | None:
        if not self._settings.rate_limit_enabled:
            return None

        m = (method or "GET").upper()
        p = path.rstrip("/") or "/"
        prefix = self._prefix
        win = self._settings.rate_limit_window_seconds

        # Sağlık kontrolü ve statik/meta uçları hız sınırından muaftır
        if (
            p
            in {
                "/health",
                "/healthz",
                f"{prefix}/health",
                f"{prefix}/health/database",
                "/ads.txt",
                "/app-ads.txt",
                "/robots.txt",
                "/.well-known/security.txt",
                "/manifest.webmanifest",
                "/sw.js",
            }
            or p.startswith("/static/")
        ):
            return None

        if m == "POST" and p == f"{prefix}/auth/login":
            return RateLimitRule("auth_login", self._settings.rate_limit_login_per_min, win)
        if m == "POST" and p == f"{prefix}/auth/register":
            return RateLimitRule("auth_register", self._settings.rate_limit_register_per_min, win)
        if m == "POST" and p == f"{prefix}/auth/refresh":
            return RateLimitRule("auth_refresh", self._settings.rate_limit_refresh_per_min, win)
        if m == "POST" and p == f"{prefix}/auth/password-reset/request":
            return RateLimitRule("auth_pw_reset_req", self._settings.rate_limit_auth_recovery_per_min, win)
        if m == "POST" and p == f"{prefix}/auth/password-reset/confirm":
            return RateLimitRule(
                "auth_pw_reset_confirm",
                self._settings.rate_limit_auth_recovery_confirm_per_min,
                win,
            )
        if m == "POST" and p == f"{prefix}/auth/email-verification/request":
            return RateLimitRule("auth_email_verify_req", self._settings.rate_limit_auth_recovery_per_min, win)
        if m == "POST" and p == f"{prefix}/auth/email-verification/confirm":
            return RateLimitRule(
                "auth_email_verify_confirm",
                self._settings.rate_limit_auth_recovery_confirm_per_min,
                win,
            )
        if m == "POST" and p == f"{prefix}/users/me/password":
            return RateLimitRule("users_password", self._settings.rate_limit_password_per_min, win)
        if m == "DELETE" and p == f"{prefix}/users/me":
            return RateLimitRule("users_delete", self._settings.rate_limit_password_per_min, win)
        if m == "POST" and p.startswith(f"{prefix}/listings/") and p.endswith("/report"):
            middle = p[len(f"{prefix}/listings/") : -len("/report")]
            if middle and "/" not in middle:
                return RateLimitRule(
                    "listing_report",
                    self._settings.rate_limit_listing_report_per_min,
                    win,
                )

        if p.startswith(f"{prefix}/"):
            return RateLimitRule("api_v1_general", self._settings.rate_limit_general_per_min, win)

        # Yönetim paneli (legacy Basic Auth SSR) uçları
        if (
            p in {"/dashboard", "/sources", "/email-preview"}
            or p.startswith("/listing/")
            or p.startswith("/actions/")
        ):
            return RateLimitRule("legacy_admin", self._settings.rate_limit_admin_per_min, win)

        # Halka açık SEO/SSR web sayfaları
        if (
            p
            in {
                "/",
                "/merkezi-atama",
                "/merkezi-atama/rehber",
                "/kpss-puan-hesaplama",
                "/kpss-konulari",
                "/ara",
                "/ilanlar",
                "/kurumlar",
                "/nitelik-kodlari",
                "/sitemap.xml",
            }
            or p.startswith("/ilan/")
            or p.startswith("/nitelik-kodu/")
        ):
            return RateLimitRule("public_web", self._settings.rate_limit_public_web_per_min, win)

        return None

    def evaluate(self, request: Request) -> RateLimitDecision | None:
        rule = self.match_rule(request.method, request.url.path)
        if rule is None:
            return None
        client_ip = resolve_client_ip(request, self._settings.trusted_proxies)
        key = f"{rule.bucket}:{client_ip}"
        return self._store.check_and_record(key, limit=rule.limit, window_seconds=rule.window_seconds)

    def reset(self) -> None:
        self._store.reset()
