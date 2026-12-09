"""API v1 ana yönlendiricisi (/api/v1/*).

İlerleyen aşamalarda ilan, cihaz, tercih ve bildirim uç noktaları
bu router altına eklenecektir.
"""
from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.endpoints import health

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
