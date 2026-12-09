"""Filtreleme, doğrulama, tekilleştirme, e-posta kategorileri ve web paneli testleri."""
from __future__ import annotations

from datetime import date, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.classifier import classify_listing
from app.db import Base
from app.models import ATTENTION, ELIGIBLE, INELIGIBLE, NOT_JOB, ST_ACTIVE, Listing, utcnow_naive
from app.notifier import build_daily_report_payload
from app.pipeline import _upsert_listing
from app.schemas import RawListing, RawPosition
from app.telegram_notifier import MAX_CHUNK_CHARS, build_telegram_chunks
from app.utils import BELIRTILMEMIS, extract_provinces, tr_lower


def test_turkish_lower_and_provinces():
    assert tr_lower("İSTANBUL IĞDIR ŞANLIURFA ÇORUM") == "istanbul ığdır şanlıurfa çorum"
    provs = extract_provinces(
        "Başvurular Ankara, İzmir, Şanlıurfa ve Düzce illerinde alınacaktır.",
        "GELİR İDARESİ BAŞKANLIĞI",
    )
    assert set(provs) == {"Ankara", "İzmir", "Şanlıurfa", "Düzce"}
    # Belirsiz kelimelerde ('ağrı', 'ordu') bağlamsız yanlış eşleşme olmamalı
    false_provs = extract_provinces(" Baş ağrısı ve silahlı kuvvetler ordusu ", "Genel Duyuru")
    assert "Ağrı" not in false_provs
    assert "Ordu" not in false_provs


def test_p94_all_score_ranges_included():
    now = datetime(2026, 12, 8, 9, 0)
    for score in ("50", "55", "60", "65", "70", "75", "80", "85"):
        raw = RawListing(
            source="kariyerkapisi",
            external_id=f"test-{score}",
            institution="TEST BAKANLIĞI",
            title="Sözleşmeli Destek Personeli (Hizmetli) Alımı",
            official_url="https://kariyerkapisi.gov.tr/IlanDetay?i=test",
            end_date=datetime(2026, 12, 20, 17, 0),
            raw_text=(
                f"Ortaöğretim kurumlarının herhangi bir alanından mezun olmak. "
                f"2026 KPSS Ortaöğretim sınavından KPSS P94 puan türünden en az {score} puan almış olmak."
            ),
        )
        res = classify_listing(raw, now_local=now)
        assert res.eligibility == ELIGIBLE
        assert "P94" in res.kpss_type
        assert res.min_score == score


def test_p3_and_p93_strictly_excluded():
    now = datetime(2026, 12, 8, 9, 0)
    # Gerçek hayattaki GİB Koruma ve Güvenlik Görevlisi (Ön Lisans P93) tuzağı
    raw_p93 = RawListing(
        source="kariyerkapisi",
        external_id="p93-guard",
        institution="GELİR İDARESİ BAŞKANLIĞI",
        title="Sözleşmeli Koruma ve Güvenlik Görevlisi",
        raw_text=(
            "Üniversitelerin Özel Güvenlik ve Koruma ön lisans programlarının herhangi birinden mezun olmak, "
            "KPSS Ön Lisans katılmış ve KPSS P93 puan türünden en az 70 puan almış olmak."
        ),
    )
    res93 = classify_listing(raw_p93, now_local=now)
    assert res93.eligibility == INELIGIBLE

    raw_p3 = RawListing(
        source="resmigazete",
        external_id="p3-expert",
        institution="KÜLTÜR VE TURİZM BAKANLIĞI",
        title="Uzman Yardımcılığı Giriş Sınavı Duyurusu",
        raw_text="En az dört yıllık lisans eğitimi veren fakültelerden mezun olmak ve KPSS P3 puan türünden 75 almak.",
    )
    res3 = classify_listing(raw_p3, now_local=now)
    assert res3.eligibility == INELIGIBLE


def test_mixed_multi_position_keeps_only_high_school():
    now = datetime(2026, 12, 8, 9, 0)
    raw = RawListing(
        source="kariyerkapisi",
        external_id="mixed-uni",
        institution="ÖRNEK ÜNİVERSİTESİ REKTÖRLÜĞÜ",
        title="4/B Sözleşmeli Personel Alım İlanı",
        official_url="https://kariyerkapisi.gov.tr/IlanDetay?i=mixed",
        end_date=datetime(2026, 12, 22, 17, 0),
        positions=[
            RawPosition(
                title="Mühendis",
                count=2,
                locations=["ANKARA (2)"],
                text="Makine Mühendisliği lisans programından mezun olmak. KPSS P3 en az 70 puan.",
            ),
            RawPosition(
                title="Tekniker",
                count=3,
                locations=["ANKARA (3)"],
                text="Ön lisans programından mezun olmak. KPSS P93 en az 65 puan.",
            ),
            RawPosition(
                title="Destek Personeli (Temizlik)",
                count=5,
                locations=["ANKARA (3)", "İSTANBUL (2)"],
                text="Ortaöğretim kurumlarının herhangi bir alanından mezun olmak. KPSS P94 puan türünden en az 60 puan almış olmak.",
            ),
        ],
    )
    res = classify_listing(raw, now_local=now)
    assert res.eligibility == ELIGIBLE
    assert "Destek Personeli" in res.position_summary
    assert "Mühendis" not in res.position_summary
    assert "Tekniker" not in res.position_summary
    assert res.total_count == "5"
    assert res.kpss_type == "KPSS P94"
    assert res.min_score == "60"


def test_kpss_free_and_special_conditions_categorization():
    now = datetime(2026, 12, 8, 9, 0)
    # 1) KPSS şartsız genel sürekli işçi ilanı
    raw_worker = RawListing(
        source="iskur",
        external_id="00009999991",
        institution="ÖRNEK BELEDİYE BAŞKANLIĞI",
        title="Sürekli İşçi (Beden İşçisi) Alımı",
        official_url="https://esube.iskur.gov.tr/Istihdam/AcikIsIlanDetay.aspx?uiID=00009999991",
        end_date=datetime(2026, 12, 15, 23, 59),
        raw_text="Ortaöğretim (lise ve dengi) mezunu. KPSS şartı aranmaksızın noter kurası ile sürekli işçi alımı.",
    )
    res_w = classify_listing(raw_worker, now_local=now)
    assert res_w.eligibility in (ELIGIBLE, ATTENTION)
    assert res_w.kpss_required == "no"

    # 2) Özel şartlı ilan (E sınıfı ehliyet + SRC + Meslek lisesi) -> gizlenmemeli, ATTENTION olmalı
    raw_driver = RawListing(
        source="kariyerkapisi",
        external_id="driver-special",
        institution="AVRUPA BİRLİĞİ BAŞKANLIĞI",
        title="Sözleşmeli Destek Personeli (Şoför) İlanı",
        official_url="https://kariyerkapisi.gov.tr/IlanDetay?i=driver",
        end_date=datetime(2026, 12, 14, 23, 59),
        raw_text=(
            "Ortaöğretim kurumlarının herhangi bir alanından mezun olmak. "
            "KPSS P94 puan türünden en az 65 puan almış olmak. "
            "En az D sınıfı sürücü belgesi ve SRC-2 belgesi ile psikoteknik belgesine sahip olmak. "
            "Erkek adaylar başvurabilir."
        ),
    )
    res_d = classify_listing(raw_driver, now_local=now)
    assert res_d.eligibility == ATTENTION
    assert "Sürücü belgesi" in res_d.special_conditions
    assert "SRC" in res_d.special_conditions
    # Eksik alanlar tahmin edilmemeli
    assert res_d.age_req == BELIRTILMEMIS


def test_tender_and_exam_results_rejected():
    now = datetime(2026, 12, 8, 9, 0)
    tender = RawListing(
        source="generic",
        external_id="t1",
        institution="SAĞLIK BAKANLIĞI",
        title="Göz Poliklinik Sistemi Mal Alımı İhalesi",
        raw_text="4734 sayılı Kamu İhale Kanununun 19 uncu maddesine göre açık ihale usulü ile mal alımı yapılacaktır.",
    )
    assert classify_listing(tender, now_local=now).eligibility == NOT_JOB

    result_notice = RawListing(
        source="generic",
        external_id="r1",
        institution="ADLİ TIP KURUMU",
        title="2026-1 Sözleşmeli Personel Alımı Sözlü Sınav Sonuçları",
        raw_text="Sözlü sınav sonuçları açıklanmıştır.",
    )
    assert classify_listing(result_notice, now_local=now).eligibility == NOT_JOB


def test_dedup_and_email_lifecycle():
    eng = create_engine("sqlite:///:memory:", future=True)
    Base.metadata.create_all(eng)
    Sess = sessionmaker(bind=eng, future=True)
    now_local = datetime(2026, 12, 8, 9, 0)
    today = date(2026, 12, 8)

    with Sess() as s:
        # İlan 1: Yarın biten (Son 1 gün -> D ve A) P94 Hizmetli (Kariyer Kapısı)
        r1 = RawListing(
            source="kariyerkapisi",
            external_id="gib-hizmetli",
            institution="GELİR İDARESİ BAŞKANLIĞI",
            title="GELİR İDARESİ BAŞKANLIĞI - SÖZLEŞMELİ DESTEK PERSONELİ (HİZMETLİ)",
            official_url="https://kariyerkapisi.gov.tr/IlanDetay?i=gib1",
            published_date=today,
            end_date=datetime.combine(today + timedelta(days=1), datetime.min.time()).replace(hour=17),
            raw_text="Ortaöğretim kurumlarının herhangi bir alanından mezun olmak. KPSS P94 en az 70 puan.",
        )
        c1 = classify_listing(r1, now_local=now_local)
        row1, is_new1 = _upsert_listing(s, r1, c1, utcnow_naive())
        assert is_new1 and row1.duplicate_of is None

        # Aynı ilanın Resmî Gazete kopyası -> duplicate_of olarak bağlanmalı!
        r1_rg = RawListing(
            source="resmigazete",
            external_id="20261202-4-1.pdf",
            institution="Gelir İdaresi Başkanlığı",
            title="Sözleşmeli Destek Personeli (Hizmetli) Giriş Sınavı Duyurusu",
            official_url="https://www.resmigazete.gov.tr/ilanlar/20261202-4-1.pdf",
            published_date=today,
            end_date=datetime.combine(today + timedelta(days=1), datetime.min.time()).replace(hour=17),
            raw_text="Ortaöğretim kurumlarının herhangi bir alanından mezun olmak. KPSS P94 en az 70 puan.",
        )
        c1_rg = classify_listing(r1_rg, now_local=now_local)
        row1_rg, _ = _upsert_listing(s, r1_rg, c1_rg, utcnow_naive())
        assert row1_rg.duplicate_of == row1.id

        # Aynı kurumun FARKLI kadrosu (Şoför) aynı tarihte bitse bile BİRLEŞTİRİLMEMELİ!
        r2 = RawListing(
            source="kariyerkapisi",
            external_id="gib-sofor",
            institution="GELİR İDARESİ BAŞKANLIĞI",
            title="GELİR İDARESİ BAŞKANLIĞI - SÖZLEŞMELİ DESTEK PERSONELİ (ŞOFÖR)",
            official_url="https://kariyerkapisi.gov.tr/IlanDetay?i=gib2",
            published_date=today,
            end_date=datetime.combine(today + timedelta(days=3), datetime.min.time()).replace(hour=17),
            raw_text="Ortaöğretim mezunu. KPSS P94 en az 70 puan. B sınıfı sürücü belgesi şartı.",
        )
        c2 = classify_listing(r2, now_local=now_local)
        row2, _ = _upsert_listing(s, r2, c2, utcnow_naive())
        assert row2.duplicate_of is None
        s.commit()

        # Gün 1 raporu: yeni ilanlar var -> A'da 1 (hizmetli), F'de 1 (şoför - ehliyet özel şartlı), D'de 1, C'de 1
        p_day1 = build_daily_report_payload(s, now_local=now_local)
        assert len(p_day1["sections"]["A"]) == 1
        assert len(p_day1["sections"]["F"]) == 1
        assert len(p_day1["sections"]["D"]) == 1
        assert len(p_day1["sections"]["C"]) == 1
        assert "yeni bir kamu personeli alım ilanı bulunamadı" not in p_day1["text_body"]

        # Bildirildi olarak işaretle -> Ertesi taramada aynı ilan tekrar YENİ (A) olmamalı, B'ye geçmeli!
        row1.notified_new_at = utcnow_naive()
        row2.notified_new_at = utcnow_naive()
        s.commit()

        p_day2 = build_daily_report_payload(s, now_local=now_local)
        assert len(p_day2["sections"]["A"]) == 0
        assert len(p_day2["sections"]["B"]) == 1
        assert (
            "Bugün Türkiye genelinde KPSS Ortaöğretim P94 veya KPSS şartı olmadan lise mezunlarının "
            "başvurabileceği yeni bir kamu personeli alım ilanı bulunamadı."
        ) in p_day2["text_body"]

        # Telegram HTML parçalama ve kaçış (escape) kontrolü
        tg_chunks = build_telegram_chunks(p_day1)
        assert len(tg_chunks) >= 1
        assert all(len(c) <= MAX_CHUNK_CHARS for c in tg_chunks)
        assert "GELİR İDARESİ BAŞKANLIĞI" in tg_chunks[0]
        assert "Resmî İlan" in "\n".join(tg_chunks)

        tg_chunks_day2 = build_telegram_chunks(p_day2)
        assert "yeni bir kamu personeli alım ilanı bulunamadı" in tg_chunks_day2[0]


def test_web_endpoints(monkeypatch, tmp_path):
    from app.config import get_settings
    from app.db import configure_database

    iso_url = f"sqlite:///{(tmp_path / 'web_endpoints_test.db').as_posix()}"
    monkeypatch.setenv("RUN_SCHEDULER", "false")
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", iso_url)
    get_settings.cache_clear()
    configure_database(iso_url)
    from app.main import app

    try:
        with TestClient(app) as client:
            r = client.get("/healthz")
            assert r.status_code == 200
            assert r.json()["status"] == "ok"

            r_dash = client.get("/")
            assert r_dash.status_code == 200
            assert "KPSS Ortaöğretim" in r_dash.text

            r_src = client.get("/sources")
            assert r_src.status_code == 200

            r_prev = client.get("/email-preview")
            assert r_prev.status_code == 200
            assert "KPSS ORTAÖĞRETİM | Günlük Kamu İlanları" in r_prev.text
    finally:
        monkeypatch.delenv("DATABASE_URL", raising=False)
        get_settings.cache_clear()
        configure_database()
