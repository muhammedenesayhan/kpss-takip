"""API v1 ana yönlendiricisi (/api/v1/*).

Bağlı uç nokta grupları:
- /api/v1/health/*  (Aşama 2.1)
- /api/v1/auth/*    (Aşama 2.2)
- /api/v1/users/*   (Aşama 2.2)
"""
from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.endpoints import auth, health, users

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(users.router)
