"""Tekrarlanan ilan algılama (aynı kaynak ve kaynaklar arası) ve iptal eşleştirme."""
from __future__ import annotations

import re
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import ELIGIBLE, ATTENTION, Listing
from .utils import tr_ascii_key

# Kurum adlarında sadeleştirilecek ekler
_INST_STOPWORDS = {
    "tc", "t", "c", "turkiye", "cumhuriyeti", "bakanligi", "bakanligindan",
    "baskanligi", "baskanligindan", "rektorlugu", "rektorlugunden",
    "genel", "mudurlugu", "mudurlugunden", "kurumu", "kurulu",
    "belediye", "belediyesi", "valiligi", "valiliginden", "kaymakamligi",
    "daire", "dairesi", "personel", "insan", "kaynaklari",
}

_TITLE_STOPWORDS = {
    "tc", "ve", "ile", "icin", "uzere", "ait", "iliskin", "hakkinda", "duyuru",
    "duyurusu", "ilan", "ilani", "alim", "alimi", "personel", "personeli",
    "kamu", "kurum", "giris", "sinav", "sinavi", "basvuru", "yili", "adet",
    "kisi", "kisilik", "istihdam", "edilmek", "calistirilmak", "merkez", "tasra",
    "teskilati", "teskilatinda", "4", "b", "4b", "657", "sayili",
}

# Kaynak öncelik sırası (düşük sayı = daha zengin/birincil resmi kaynak)
SOURCE_PRIORITY = {
    "kariyerkapisi": 1,
    "iskur": 1,
    "osym": 1,
    "resmigazete": 2,
    "generic": 3,
    "ilangovtr": 3,
    "news_discovery": 9,
}


def normalize_institution_key(inst: str) -> str:
    tokens = [t for t in tr_ascii_key(inst).split() if t not in _INST_STOPWORDS and len(t) > 1]
    return " ".join(tokens[:5])


def title_role_tokens(title: str, position_summary: str = "") -> set[str]:
    inst_part = title.split(" - ", 1)[-1] if " - " in title else title
    raw = f"{inst_part} {position_summary}"
    tokens = {
        t for t in tr_ascii_key(raw).split()
        if t not in _TITLE_STOPWORDS and not t.isdigit() and len(t) > 2
    }
    return tokens


def build_fingerprint(institution: str, title: str, position_summary: str, end_dt) -> str:
    ikey = normalize_institution_key(institution)
    rtoks = sorted(title_role_tokens(title, position_summary))[:5]
    dkey = end_dt.strftime("%Y%m%d") if end_dt else "nodate"
    return f"{ikey}|{'-'.join(rtoks)}|{dkey}"[:195]


def find_cross_source_duplicate(
    session: Session,
    *,
    uid: str,
    source: str,
    institution: str,
    title: str,
    position_summary: str,
    official_url: str,
    apply_url: str,
    end_date,
    published_date: date | None,
) -> Listing | None:
    """Farklı bir kaynaktan daha önce kaydedilmiş aynı ilanı bulur."""
    # 1) Birebir aynı resmi URL zaten başka bir kayıtta varsa
    if official_url:
        q = select(Listing).where(
            Listing.uid != uid,
            Listing.duplicate_of.is_(None),
            Listing.official_url == official_url,
        )
        hit = session.scalars(q).first()
        if hit:
            return hit

    ikey = normalize_institution_key(institution)
    if not ikey:
        return None
    my_tokens = title_role_tokens(title, position_summary)
    if not my_tokens:
        return None

    # Adayları daralt: yalnızca ana (duplicate_of == None) ve uygun/incelenen kayıtlar
    candidates = session.scalars(
        select(Listing).where(
            Listing.uid != uid,
            Listing.source != source,
            Listing.duplicate_of.is_(None),
            Listing.eligibility.in_([ELIGIBLE, ATTENTION, "uncertain"]),
        )
    ).all()

    for cand in candidates:
        c_ikey = normalize_institution_key(cand.institution)
        if not c_ikey:
            continue
        # Kurum anahtarları örtüşmeli
        if ikey != c_ikey and not (ikey in c_ikey or c_ikey in ikey):
            continue

        # Haber keşif kaydı aynı kurumun zaten aktif resmi (Kariyer Kapısı / Resmî Gazete / İŞKUR) kaydı varsa birleştir
        if (source == "news_discovery" or cand.source == "news_discovery") and ikey == c_ikey:
            if cand.status in ("aktif", "başvuru başlamadı"):
                return cand

        # Son başvuru tarihi her ikisinde de varsa en fazla 1 gün fark olmalı
        if end_date and cand.end_date:
            if abs((end_date.date() - cand.end_date.date()).days) > 1:
                continue
        elif published_date and cand.published_date:
            if abs((published_date - cand.published_date).days) > 5:
                continue
        else:
            continue

        c_tokens = title_role_tokens(cand.title, cand.position_summary)
        if not c_tokens:
            continue

        # Kritik kadro ayrıştırıcı kelimeler çelişiyorsa ASLA birleştirme (ör. hizmetli vs şoför)
        distinct_roles = {"hizmetli", "sofor", "guvenlik", "teknisyen", "buro", "itfaiye", "zabita", "hemsire", "asci", "bekci"}
        my_r = my_tokens & distinct_roles
        c_r = c_tokens & distinct_roles
        if my_r and c_r and my_r != c_r:
            continue

        inter = len(my_tokens & c_tokens)
        union = len(my_tokens | c_tokens)
        jaccard = inter / union if union else 0.0
        if jaccard >= 0.55 or (my_r and my_r == c_r and end_date and cand.end_date):
            return cand

    return None
