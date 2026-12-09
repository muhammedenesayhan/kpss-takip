"""Telegram Bot API üzerinden günlük KPSS Ortaöğretim kamu ilanları bildirim modülü.

- Resmî Telegram Bot API kullanır (%100 ücretsiz, kredi kartı veya onay gerektirmez).
- Uzun günlük raporları Telegram'ın 4096 karakter sınırını aşmayacak şekilde ilan sınırlarından
  otomatik parçalara böler ve HTML güvenliği (html.escape) uygular.
- A..F kategorileri, 18 zorunlu alanın özeti, tıklanabilir resmî ilan/başvuru linkleri ve
  iptal/kaldırılma uyarılarını telefon ekranında okunaklı biçimde gönderir.
"""
from __future__ import annotations

import html
import json
import logging
import socket
import time
from datetime import datetime

import requests
import urllib3.util.connection as urllib3_cn
from sqlalchemy.orm import Session

# Windows / bazı ISS ortamlarında api.telegram.org IPv6 zaman aşımına düşebildiği için IPv4 kullan
urllib3_cn.allowed_gai_family = lambda: socket.AF_INET

from .config import (
    LEGACY_NOTIFICATIONS_DISABLED_CODE,
    LEGACY_NOTIFICATIONS_DISABLED_MESSAGE,
    get_settings,
)
from .models import EmailLog, utcnow_naive
from .notifier import build_daily_report_payload

logger = logging.getLogger(__name__)

TELEGRAM_API_BASE = "https://api.telegram.org"
MAX_CHUNK_CHARS = 3700


def _esc(text: str | None) -> str:
    return html.escape(str(text or "").strip())


def _format_card_html(idx: int, item: dict) -> str:
    new_tag = "🆕 " if item.get("is_new") else ""
    urg_tag = f" ⏰ <b>{_esc(item['days_left_label'])}</b>" if item.get("days_left_label") else ""

    lines = [
        f"<b>{idx}) {new_tag}{_esc(item['institution'])}</b>{urg_tag}",
        f"📌 {_esc(item['title'])}",
        f"• <b>Kadro:</b> {_esc(item['position_summary'])} | <b>Kontenjan:</b> {_esc(item['total_count'])}",
        f"• <b>Şehir / Görev Yeri:</b> {_esc(item['locations'][:220])}",
        f"• <b>Eğitim:</b> {_esc(item['education_req'][:180])}",
        f"• <b>KPSS:</b> {_esc(item['kpss_type'])} | <b>Taban Puan:</b> {_esc(item['min_score'])}",
        f"• <b>KPSS Durumu:</b> {_esc(item['kpss_req_text'])} | <b>Yaş:</b> {_esc(item['age_req'])}",
        f"• <b>Özel Şartlar:</b> {_esc(item['special_conditions'][:260])}",
        f"• <b>Başvuru:</b> {_esc(item['start_date_str'])} → <b>{_esc(item['end_date_str'])}</b>",
        f"• <b>Yöntem:</b> {_esc(item['application_method'])}",
        f"• <b>Yayım:</b> {_esc(item['published_date_str'])} | <b>Durum:</b> {_esc(item['status'])}",
    ]

    link_parts: list[str] = []
    if item.get("official_url_valid"):
        link_parts.append(f'<a href="{html.escape(item["official_url"], quote=True)}">🔗 Resmî İlan</a>')
    if item.get("apply_url_valid"):
        link_parts.append(f'<a href="{html.escape(item["apply_url"], quote=True)}">📝 Doğrudan Başvuru</a>')
    if link_parts:
        lines.append("• " + "   |   ".join(link_parts))
    else:
        lines.append("• Bağlantı: İlanda belirtilmemiş")

    return "\n".join(lines)


def _format_compact_line(idx: int, item: dict) -> str:
    new_tag = "🆕 " if item.get("is_new") else ""
    urg = f" ({_esc(item['days_left_label'])})" if item.get("days_left_label") else ""
    link_url = item["apply_url"] if item.get("apply_url_valid") else (item["official_url"] if item.get("official_url_valid") else "")
    link_html = f' — <a href="{html.escape(link_url, quote=True)}">Başvuru/İlan</a>' if link_url else ""
    return (
        f"<b>{idx})</b> {new_tag}<b>{_esc(item['institution'])}</b>: {_esc(item['position_summary'][:80])} "
        f"| {_esc(item['kpss_type'])} | Son: <b>{_esc(item['end_date_str'])}</b>{urg}{link_html}"
    )


def build_telegram_chunks(payload: dict) -> list[str]:
    """Günlük rapor verisini Telegram'a uygun <=3700 karakterlik HTML mesaj bloklarına böler.

    Aynı ilan birden fazla kategoride (ör. hem Son 3 Gün hem KPSS'siz hem Özel Şartlı) yer alıyorsa,
    ilk geçtiği yerde tam kart, diğer kategorilerde tek satırlık özet + bağlantı olarak gösterilir.
    """
    sections = payload["sections"]
    counts = payload["counts"]
    report_date_str = payload["report_date"].strftime("%d.%m.%Y")
    has_any_new = counts.get("new_total", 0) > 0

    header_lines = [
        f"🏛️ <b>KPSS ORTAÖĞRETİM | Günlük Kamu İlanları | {report_date_str}</b>",
        "Türkiye Geneli (81 İl) • Lise / P94 &amp; KPSS Şartsız",
        "",
        (
            f"📊 <b>Özet:</b> "
            f"A-Yeni: <b>{len(sections['A'])}</b> | "
            f"B-Devam: <b>{len(sections['B'])}</b> | "
            f"C-Son 3 Gün: <b>{len(sections['C'])}</b> | "
            f"D-Son 1 Gün: <b>{len(sections['D'])}</b> | "
            f"E-KPSS'siz: <b>{len(sections['E'])}</b> | "
            f"F-Özel Şart: <b>{len(sections['F'])}</b>"
        ),
    ]
    if not has_any_new:
        header_lines.extend([
            "",
            "ℹ️ <i>Bugün Türkiye genelinde KPSS Ortaöğretim P94 veya KPSS şartı olmadan lise mezunlarının "
            "başvurabileceği yeni bir kamu personeli alım ilanı bulunamadı.</i>",
        ])

    blocks: list[str] = ["\n".join(header_lines)]

    section_defs = [
        ("A", "🟢 A. YENİ YAYIMLANAN UYGUN İLANLAR"),
        ("D", "🚨 D. SON BAŞVURU TARİHİNE 1 GÜN KALANLAR (ACİL)"),
        ("C", "⏳ C. SON BAŞVURU TARİHİNE 3 GÜN KALANLAR"),
        ("B", "📋 B. BAŞVURUSU DEVAM EDEN İLANLAR"),
        ("E", "🆓 E. KPSS ŞARTI OLMAYAN UYGUN KAMU ALIMLARI"),
        ("F", "⚠️ F. ÖZEL ŞARTLARI NEDENİYLE DİKKAT GEREKTİREN İLANLAR"),
    ]

    shown_full_ids: set[int] = set()

    for key, heading in section_defs:
        items = sections.get(key) or []
        if not items:
            continue
        blocks.append(f"━━━━━━━━━━━━━━━━━━━━\n<b>{heading} ({len(items)})</b>")
        for idx, it in enumerate(items, 1):
            lid = it.get("id")
            # A/D/C veya ilk kez görülen yeni ilanlar tam kart; aynı raporda zaten tam gösterilmiş veya eski devam edenler kompakt özet
            show_full = (lid not in shown_full_ids) and (key in ("A", "D", "C") or it.get("is_new"))
            if show_full:
                if lid is not None:
                    shown_full_ids.add(lid)
                blocks.append(_format_card_html(idx, it))
            else:
                blocks.append(_format_compact_line(idx, it))

    cancelled_refs = payload.get("refs", {}).get("cancelled") or []
    if cancelled_refs:
        c_lines = ["━━━━━━━━━━━━━━━━━━━━", f"🛑 <b>İPTAL / YAYINDAN KALDIRILAN İLANLAR ({len(cancelled_refs)})</b>"]
        for c in cancelled_refs:
            c_lines.append(f"• <b>{_esc(c.institution)}</b> — {_esc(c.title)} (<i>{_esc(c.status)}</i>)")
        blocks.append("\n".join(c_lines))

    # Blokları 3700 karakter sınırını aşmayacak mesaj paketlerinde topla
    chunks: list[str] = []
    current = ""
    for blk in blocks:
        if len(blk) > MAX_CHUNK_CHARS:
            blk = blk[: MAX_CHUNK_CHARS - 20] + "\n..."
        candidate = f"{current}\n\n{blk}" if current else blk
        if len(candidate) <= MAX_CHUNK_CHARS:
            current = candidate
        else:
            if current:
                chunks.append(current)
            current = blk
    if current:
        chunks.append(current)

    return chunks


def send_telegram_messages(messages: list[str], *, bot_token: str | None = None, chat_ids: list[str] | None = None) -> tuple[bool, str]:
    """Telegram Bot API ile bir veya birden fazla mesaj parçasını gönderir."""
    settings = get_settings()
    if not settings.enable_legacy_notifications:
        logger.info("Telegram gönderimi engellendi: %s", LEGACY_NOTIFICATIONS_DISABLED_CODE)
        return False, f"{LEGACY_NOTIFICATIONS_DISABLED_CODE}: {LEGACY_NOTIFICATIONS_DISABLED_MESSAGE}"

    token = (bot_token or settings.telegram_bot_token).strip()
    targets = chat_ids or settings.telegram_chat_ids

    if not token or not targets:
        return False, (
            "Telegram yapılandırması eksik (.env veya GitHub Secrets içinde "
            "TELEGRAM_BOT_TOKEN ve TELEGRAM_CHAT_ID tanımlanmalıdır)."
        )

    url = f"{TELEGRAM_API_BASE}/bot{token}/sendMessage"
    errors: list[str] = []

    for cid in targets:
        for idx, text in enumerate(messages):
            try:
                resp = requests.post(
                    url,
                    json={
                        "chat_id": cid,
                        "text": text,
                        "parse_mode": "HTML",
                        "disable_web_page_preview": True,
                        "disable_notification": idx > 0,
                    },
                    timeout=25,
                )
                if resp.status_code != 200:
                    errors.append(f"chat_id={cid} parça={idx+1}: HTTP {resp.status_code} {resp.text[:250]}")
                    break
                data = resp.json()
                if not data.get("ok"):
                    errors.append(f"chat_id={cid} parça={idx+1}: {data}")
                    break
            except Exception as exc:
                logger.exception("Telegram gönderim hatası")
                errors.append(f"chat_id={cid}: {exc}")
                break
            # Telegram flood limitlerine takılmamak için parçalar arasında kısa bekleme
            if idx + 1 < len(messages):
                time.sleep(0.4)

    if errors:
        return False, "; ".join(errors)
    return True, ""


def send_telegram_test_ping() -> tuple[bool, str]:
    """Kullanıcının token ve chat_id ayarlarını anında doğrulaması için tek satırlık test mesajı atar."""
    msg = (
        "✅ <b>KPSS Ortaöğretim Kamu İlanları Takip Botu bağlantısı başarılı!</b>\n\n"
        "Her gün saat <b>09.00 (Türkiye saati)</b> itibarıyla Türkiye geneli (81 il) lise/ortaöğretim "
        "(KPSS P94 ve KPSS şartsız) kamu personeli alım ilanları bu sohbete otomatik gönderilecektir."
    )
    return send_telegram_messages([msg])


def send_and_record_telegram_report(
    session: Session,
    *,
    kind: str = "telegram",
    mark_notified: bool = True,
) -> dict:
    """Günlük raporu Telegram'a gönderir, gönderim kaydını yazar ve başarılıysa bildirim işaretlerini günceller."""
    settings = get_settings()
    if not settings.enable_legacy_notifications:
        logger.info("Eski Telegram günlük rapor gönderimi engellendi (%s).", LEGACY_NOTIFICATIONS_DISABLED_CODE)
        return {
            "sent": False,
            "disabled": True,
            "reason": LEGACY_NOTIFICATIONS_DISABLED_CODE,
            "error": LEGACY_NOTIFICATIONS_DISABLED_MESSAGE,
            "subject": "",
            "chunks": 0,
            "counts": {},
        }

    payload = build_daily_report_payload(session)
    chunks = build_telegram_chunks(payload)
    ok, err = send_telegram_messages(chunks)

    now_utc = utcnow_naive()
    log_row = EmailLog(
        sent_at=now_utc,
        kind=kind,
        recipients="telegram:" + ",".join(settings.telegram_chat_ids),
        subject=f"{payload['subject']} ({len(chunks)} mesaj)",
        success=ok,
        error=err,
        counts_json=json.dumps(payload["counts"], ensure_ascii=False),
        report_date=payload["report_date"],
    )
    session.add(log_row)

    if ok and mark_notified:
        for it in payload["refs"]["new"]:
            it.notified_new_at = now_utc
        for it in payload["refs"]["rem3"]:
            it.reminder3_sent_at = now_utc
        for it in payload["refs"]["rem1"]:
            it.reminder1_sent_at = now_utc
        for it in payload["refs"]["cancelled"]:
            it.status_notified_at = now_utc

    return {
        "sent": ok,
        "error": err,
        "subject": payload["subject"],
        "chunks": len(chunks),
        "counts": payload["counts"],
    }
