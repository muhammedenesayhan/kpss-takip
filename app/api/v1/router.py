"""API v1 ana yönlendiricisi (/api/v1/*).

Bağlı uç nokta grupları:
- /api/v1/health/*      (Aşama 2.1)
- /api/v1/auth/*        (Aşama 2.2 & 2.3 JWT/Rotation/Sessions)
- /api/v1/users/*       (Aşama 2.2)
- /api/v1/admin/*       (Aşama 2.3 & 2.4 RBAC)
- /api/v1/listings/*    (Aşama 3.3 İlan Filtreleme, Detay & Delta Sync)
- /api/v1/institutions*      (Aşama 5.6 Kurum Bazlı Gruplama & Kurum Detay: Pozisyonlar + İller)
- /api/v1/central-placement* (ÖSYM KPSS-2026/2 Merkezi Yerleştirme Kadroları & Nitelik Sözlüğü)
- /api/v1/meta               (Aşama 3.3 81 İl, Kurumlar, Sayaçlar, Kaynak Özeti)
- /api/v1/bookmarks/*   (Aşama 3.3 Favoriler — JWT + IDOR Korumalı)
- /api/v1/preferences   (Aşama 3.3 Filtre & Bildirim Tercihleri — JWT)
- /api/v1/devices/*     (Aşama 4.1 Android Cihaz Kaydı, FCM Token & KVKK Cihaz Silme — JWT)
- /api/v1/notifications (Aşama 4.1 Uygulama İçi Bildirim Geçmişi — JWT)
"""
from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.endpoints import (
    admin,
    auth,
    bookmarks,
    central_placement,
    devices,
    health,
    institutions,
    listings,
    meta,
    notifications,
    preferences,
    users,
)

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(users.router)
api_v1_router.include_router(admin.router)
api_v1_router.include_router(listings.router)
api_v1_router.include_router(institutions.router)
api_v1_router.include_router(central_placement.router)
api_v1_router.include_router(meta.router)
api_v1_router.include_router(bookmarks.router)
api_v1_router.include_router(preferences.router)
api_v1_router.include_router(devices.router)
api_v1_router.include_router(notifications.router)
