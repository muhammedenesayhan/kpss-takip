"""API v1 kullanıcı favorileri uç noktaları (/api/v1/bookmarks*) — JWT + IDOR korumalı."""
from __future__ import annotations

from fastapi import APIRouter, Body, Depends, Path, Query, status
from sqlalchemy.orm import Session

from app.api.v1.dependencies import AuthenticatedContext, get_current_auth
from app.core.database import get_db
from app.schemas.bookmark import (
    BookmarkCreateRequest,
    BookmarkDeleteResponse,
    BookmarkItemResponse,
    BookmarkListResponse,
    BookmarkUpdateRequest,
)
from app.services.bookmark_service import BookmarkService

router = APIRouter(prefix="/bookmarks", tags=["Bookmarks"])


@router.get(
    "",
    response_model=BookmarkListResponse,
    status_code=status.HTTP_200_OK,
    summary="Kullanıcının Favori İlanlarını Listele",
    description="Yalnızca oturum açmış kullanıcının kendi favorilerini sayfalanmış olarak döndürür.",
)
def list_my_bookmarks(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=50),
    auth: AuthenticatedContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> BookmarkListResponse:
    return BookmarkService(db).list_bookmarks(user_id=auth.user.id, page=page, limit=limit)


@router.post(
    "/{listing_id}",
    response_model=BookmarkItemResponse,
    status_code=status.HTTP_201_CREATED,
    summary="İlanı Favorilere Ekle",
    description=(
        "Belirtilen ilanı oturum açmış kullanıcının favorilerine ekler. "
        "İlan yoksa 404, zaten favorilenmişse 409 Conflict döner."
    ),
)
def create_my_bookmark(
    listing_id: int = Path(..., ge=1),
    payload: BookmarkCreateRequest | None = Body(default=None),
    auth: AuthenticatedContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> BookmarkItemResponse:
    note = payload.note if payload is not None else ""
    return BookmarkService(db).create_bookmark(
        user_id=auth.user.id,
        listing_id=listing_id,
        note=note,
    )


@router.patch(
    "/{listing_id}",
    response_model=BookmarkItemResponse,
    status_code=status.HTTP_200_OK,
    summary="Favori İlan Notunu Güncelle",
    description="Yalnızca oturum açmış kullanıcının kendi favori kaydındaki not alanını günceller.",
)
def update_my_bookmark(
    payload: BookmarkUpdateRequest,
    listing_id: int = Path(..., ge=1),
    auth: AuthenticatedContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> BookmarkItemResponse:
    return BookmarkService(db).update_bookmark(
        user_id=auth.user.id,
        listing_id=listing_id,
        note=payload.note,
    )


@router.delete(
    "/{listing_id}",
    response_model=BookmarkDeleteResponse,
    status_code=status.HTTP_200_OK,
    summary="İlanı Favorilerden Kaldır",
    description="Yalnızca oturum açmış kullanıcının kendi favori kaydını siler (IDOR korumalı).",
)
def delete_my_bookmark(
    listing_id: int = Path(..., ge=1),
    auth: AuthenticatedContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> BookmarkDeleteResponse:
    return BookmarkService(db).delete_bookmark(user_id=auth.user.id, listing_id=listing_id)
