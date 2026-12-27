"""Komut satırı yönetim aracı (tarama, Telegram/e-posta bildirimi ve önizleme, web sunucusu)."""
from __future__ import annotations

import argparse
import json
import logging
import os

import uvicorn

from app.config import (
    DATA_DIR,
    LEGACY_NOTIFICATIONS_DISABLED_CODE,
    LEGACY_NOTIFICATIONS_DISABLED_MESSAGE,
    get_settings,
)
from app.db import init_db, session_scope
from app.notifier import build_daily_report_payload, send_and_record_daily_report
from app.pipeline import run_full_scan
from app.telegram_notifier import (
    build_telegram_chunks,
    send_and_record_telegram_report,
    send_telegram_test_ping,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="KPSS Ortaöğretim Kamu İlanları Otomatik Takip Sistemi")
    parser.add_argument("--scan", action="store_true", help="Tüm kaynakları şimdi tara ve veritabanına kaydet")
    parser.add_argument("--notify", action="store_true", help="Tarama sonrası yapılandırılmış tüm kanallara (Telegram ve/veya E-posta) bildir")
    parser.add_argument("--send-telegram", action="store_true", help="Günlük raporu Telegram botundan gönder")
    parser.add_argument("--test-telegram", action="store_true", help="Telegram bağlantısını test etmek için tek satırlık deneme mesajı gönder")
    parser.add_argument("--send-email", action="store_true", help="Günlük raporu SMTP e-posta ile gönder")
    parser.add_argument(
        "--notify-fcm",
        action="store_true",
        help="Android cihazlara Firebase Cloud Messaging (FCM) push bildirimlerini gönder (ENABLE_FCM_NOTIFICATIONS=true gerektirir)",
    )
    parser.add_argument("--only", type=str, default="", help="Yalnızca virgülle ayrılmış kaynakları tara (ör: kariyerkapisi,iskur,resmigazete)")
    parser.add_argument("--preview-email", action="store_true", help="Günlük e-posta raporunu data/son_rapor_onizleme.html dosyasına üret")
    parser.add_argument("--preview-telegram", action="store_true", help="Günlük Telegram mesaj bloklarını data/son_telegram_onizleme.txt dosyasına üret")
    parser.add_argument("--serve", action="store_true", help="FastAPI web yönetim panelini ve 09.00 zamanlayıcısını başlat")
    parser.add_argument("--host", type=str, default=os.getenv("HOST", "0.0.0.0"))
    parser.add_argument("--port", type=int, default=int(os.getenv("PORT", "8000")))
    args = parser.parse_args()

    settings = get_settings()
    logging.basicConfig(
        level=getattr(logging, settings.log_level, logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    init_db()

    if args.test_telegram:
        if not settings.enable_legacy_notifications:
            print(
                json.dumps(
                    {
                        "ok": False,
                        "disabled": True,
                        "reason": LEGACY_NOTIFICATIONS_DISABLED_CODE,
                        "error": LEGACY_NOTIFICATIONS_DISABLED_MESSAGE,
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
        else:
            ok, err = send_telegram_test_ping()
            print(json.dumps({"ok": ok, "error": err}, ensure_ascii=False, indent=2))
            if not ok:
                raise SystemExit(1)

    if args.scan:
        only_set = {s.strip() for s in args.only.split(",") if s.strip()} or None
        do_tg = args.send_telegram or args.notify
        do_email = args.send_email or args.notify
        result = run_full_scan(
            trigger="cli",
            send_email=do_email,
            send_telegram=do_tg,
            send_fcm=args.notify_fcm,
            include_fcm_daily_digest=args.notify_fcm,
            only_sources=only_set,
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))

    if args.notify_fcm and not args.scan:
        from app.notifications.fcm_service import FcmNotificationService

        res = FcmNotificationService(settings=settings).dispatch_from_database(
            include_daily_digest=True,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))

    if args.send_telegram and not args.scan:
        with session_scope() as session:
            res = send_and_record_telegram_report(session, kind="telegram", mark_notified=False)
        print(json.dumps(res, ensure_ascii=False, indent=2))

    if args.send_email and not args.scan:
        with session_scope() as session:
            res = send_and_record_daily_report(session, kind="cli", mark_notified=False)
        print(json.dumps(res, ensure_ascii=False, indent=2))

    if args.preview_email:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        out_html = DATA_DIR / "son_rapor_onizleme.html"
        out_txt = DATA_DIR / "son_rapor_onizleme.txt"
        with session_scope() as session:
            payload = build_daily_report_payload(session)
        out_html.write_text(payload["html_body"], encoding="utf-8")
        out_txt.write_text(payload["text_body"], encoding="utf-8")
        print(f"E-posta önizleme kaydedildi:\n  HTML: {out_html}\n  METİN: {out_txt}\n  Sayaçlar: {payload['counts']}")

    if args.preview_telegram:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        out_tg = DATA_DIR / "son_telegram_onizleme.txt"
        with session_scope() as session:
            payload = build_daily_report_payload(session)
        chunks = build_telegram_chunks(payload)
        sep = "\n\n" + ("=" * 40 + " SONRAKİ TELEGRAM MESAJI " + "=" * 40) + "\n\n"
        out_tg.write_text(sep.join(chunks), encoding="utf-8")
        print(
            f"Telegram önizleme kaydedildi: {out_tg}\n"
            f"  Toplam mesaj parçası: {len(chunks)} (en uzun parça: {max((len(c) for c in chunks), default=0)} karakter)\n"
            f"  Sayaçlar: {payload['counts']}"
        )

    any_action = any([
        args.scan,
        args.send_telegram,
        args.test_telegram,
        args.send_email,
        args.notify_fcm,
        args.preview_email,
        args.preview_telegram,
    ])
    if args.serve or not any_action:
        uvicorn.run(
            "app.main:app",
            host=args.host,
            port=args.port,
            reload=False,
            server_header=False,
            timeout_keep_alive=15,
            limit_concurrency=100,
        )


if __name__ == "__main__":
    main()
