"""Thread-safe sliding-window hız sınırlama (Rate Limiting) ve güvenilir IP çözümleme.

- RateLimitStore soyutlaması ileride Redis / paylaşımlı mağazaya geçişi kolaylaştırır.
- X-Forwarded-For başlığı yalnızca yapılandırılmış TRUSTED_PROXIES listesinden gelen
  isteklerde dikkate alınır; güvenilmeyen istemcilerin IP spoofing denemeleri engellenir.
- Sağlık kontrolü uçları (/health, /healthz, /api/v1/health, /api/v1/health/database)
  hız sınırından muaftır.
"""
from __future__ import annotations

import ipaddress
import math
import threading
import time
from collections import deque
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from fastapi import Request

from app.core.config import ApiSettings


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

        # Sağlık kontrolü uçları hız sınırından muaftır
        if p in {"/health", "/healthz", f"{prefix}/health", f"{prefix}/health/database"}:
            return None

        if m == "POST" and p == f"{prefix}/auth/login":
            return RateLimitRule("auth_login", self._settings.rate_limit_login_per_min, win)
        if m == "POST" and p == f"{prefix}/auth/register":
            return RateLimitRule("auth_register", self._settings.rate_limit_register_per_min, win)
        if m == "POST" and p == f"{prefix}/auth/refresh":
            return RateLimitRule("auth_refresh", self._settings.rate_limit_refresh_per_min, win)
        if m == "POST" and p == f"{prefix}/users/me/password":
            return RateLimitRule("users_password", self._settings.rate_limit_password_per_min, win)

        if p.startswith(f"{prefix}/"):
            return RateLimitRule("api_v1_general", self._settings.rate_limit_general_per_min, win)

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
