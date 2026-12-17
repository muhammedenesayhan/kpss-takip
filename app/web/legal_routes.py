"""Google Play Store, KVKK ve Google AdMob (app-ads.txt) için kamuya açık yasal rotalar.

OpenAPI şemasına dahil edilmez (include_in_schema=False).
"""
from __future__ import annotations

import re
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, Response
from fastapi.templating import Jinja2Templates

from app.core.config import get_api_settings
from app.schemas.listing import INDEPENDENT_APP_DISCLAIMER

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

legal_router = APIRouter(include_in_schema=False)
LEGAL_UPDATED_DATE = "16.12.2026"

_ADMOB_PUB_ID_RE = re.compile(r"^pub-\d{10,20}$")
_ADSENSE_PUB_ID_RE = re.compile(r"^ca-(pub-\d{10,20})$")
_APP_ADS_PLACEHOLDER = "# Kamu Firsat app-ads.txt - set ADMOB_PUBLISHER_ID to publish\n"
_ADS_TXT_PLACEHOLDER = "# Kamu Firsat ads.txt - set ADSENSE_CLIENT_ID or ADMOB_PUBLISHER_ID to publish\n"
_GOOGLE_AD_SYSTEM_CERT_ID = "f08c47fec0942fa0"


def _base_context(*, page_title: str, active_page: str) -> dict[str, str]:
    cfg = get_api_settings()
    raw_adsense = (cfg.adsense_client_id or "").strip()
    valid_adsense = raw_adsense if _ADSENSE_PUB_ID_RE.match(raw_adsense) else ""
    return {
        "page_title": page_title,
        "active_page": active_page,
        "app_version": cfg.app_version,
        "disclaimer": INDEPENDENT_APP_DISCLAIMER,
        "updated_date": LEGAL_UPDATED_DATE,
        "adsense_client_id": valid_adsense,
    }


@legal_router.get("/legal/privacy", response_class=HTMLResponse)
@legal_router.get("/privacy", response_class=HTMLResponse)
def legal_privacy(request: Request) -> HTMLResponse:
    """Google Play Gizlilik Politikası sayfası."""
    return templates.TemplateResponse(
        request,
        "legal_privacy.html",
        _base_context(page_title="Gizlilik Politikası", active_page="privacy"),
    )


@legal_router.get("/legal/kvkk", response_class=HTMLResponse)
@legal_router.get("/kvkk", response_class=HTMLResponse)
def legal_kvkk(request: Request) -> HTMLResponse:
    """6698 Sayılı KVKK Aydınlatma Metni sayfası."""
    return templates.TemplateResponse(
        request,
        "legal_kvkk.html",
        _base_context(page_title="KVKK Aydınlatma Metni", active_page="kvkk"),
    )


@legal_router.get("/legal/delete-account", response_class=HTMLResponse)
@legal_router.get("/delete-account", response_class=HTMLResponse)
def legal_delete_account(request: Request) -> HTMLResponse:
    """Google Play Account Deletion ve KVKK Veri Silme Rehberi sayfası."""
    return templates.TemplateResponse(
        request,
        "legal_delete_account.html",
        _base_context(page_title="Hesap ve Veri Silme", active_page="delete"),
    )


@legal_router.get("/app-ads.txt", response_class=PlainTextResponse)
def app_ads_txt() -> PlainTextResponse:
    """Google AdMob yetkilendirilmiş dijital satıcı doğrulama dosyası (IAB app-ads.txt)."""
    pub_id = (get_api_settings().admob_publisher_id or "").strip()
    if _ADMOB_PUB_ID_RE.match(pub_id):
        content = f"google.com, {pub_id}, DIRECT, {_GOOGLE_AD_SYSTEM_CERT_ID}\n"
    else:
        content = _APP_ADS_PLACEHOLDER
    return PlainTextResponse(
        content=content,
        status_code=200,
        headers={"Cache-Control": "public, max-age=3600"},
    )


@legal_router.head("/ads.txt", include_in_schema=False)
def ads_txt_head() -> Response:
    return Response(
        status_code=200,
        media_type="text/plain; charset=utf-8",
        headers={"Cache-Control": "public, max-age=3600"},
    )


@legal_router.get("/ads.txt", response_class=PlainTextResponse)
def ads_txt() -> PlainTextResponse:
    """Google AdSense / AdMob yetkilendirilmiş dijital satıcı doğrulama dosyası (IAB ads.txt)."""
    cfg = get_api_settings()
    adsense_client = (cfg.adsense_client_id or "").strip()
    admob_pub = (cfg.admob_publisher_id or "").strip()

    pub_id = ""
    match_adsense = _ADSENSE_PUB_ID_RE.match(adsense_client)
    if match_adsense:
        pub_id = match_adsense.group(1)
    elif _ADMOB_PUB_ID_RE.match(admob_pub):
        pub_id = admob_pub

    if pub_id:
        content = f"google.com, {pub_id}, DIRECT, {_GOOGLE_AD_SYSTEM_CERT_ID}\n"
    else:
        content = _ADS_TXT_PLACEHOLDER
    return PlainTextResponse(
        content=content,
        status_code=200,
        headers={"Cache-Control": "public, max-age=3600"},
    )


@legal_router.head("/ads.txt", include_in_schema=False)
def ads_txt_head() -> Response:
    return Response(
        status_code=200,
        media_type="text/plain; charset=utf-8",
        headers={"Cache-Control": "public, max-age=3600"},
    )
