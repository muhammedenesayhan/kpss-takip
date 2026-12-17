"""Kullanıcı tercihleri (user_preferences) ve aktif cihazlar için push aday eşleştirme motoru.

Kurallar:
- Yalnızca aktif kullanıcılar (users.is_active=True) ve aktif + fcm_token dolu cihazlar
  (devices.is_active=True, fcm_token IS NOT NULL) için aday üretilir.
- Yalnızca ana (duplicate_of IS NULL) ve uygun (eligible / attention) ilanlar değerlendirilir;
  ineligible ve not_job kayıtları için asla bildirim üretilmez.
- user_preferences kaydı olmayan kullanıcılar güvenli varsayılanlarla değerlendirilir
  (81 il, ["P94", "NONE"], user_kpss_score=None, include_special_conditions=True,
  tüm notify_* bayrakları True, timezone="Europe/Istanbul").
"""
from __future__ import annotations

import json
import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    ATTENTION,
    Device,
    ELIGIBLE,
    Listing,
    PUSH_EVENT_CANCELLED,
    PUSH_EVENT_DAILY_DIGEST,
    PUSH_EVENT_DEADLINE_1D,
    PUSH_EVENT_DEADLINE_3D,
    PUSH_EVENT_NEW_LISTING,
    User,
    UserPreference,
    build_push_dedup_key,
)
from app.notifications.fcm_client import build_fcm_data_payload, resolve_android_channel_id
from app.utils import tr_lower

NATIONWIDE_LABEL_LOWER = tr_lower("TÜRKİYE GENELİ")
DEFAULT_KPSS_TYPES: tuple[str, ...] = ("P94", "NONE")
DEFAULT_TIMEZONE = "Europe/Istanbul"


@dataclass(frozen=True)
class EffectivePreference:
    """Kullanıcının kayıtlı veya güvenli varsayılan bildirim & filtre tercihleri."""

    cities: tuple[str, ...] = ()
    kpss_types: tuple[str, ...] = DEFAULT_KPSS_TYPES
    user_kpss_score: float | None = None
    include_special_conditions: bool = True
    notify_new_listings: bool = True
    notify_deadline_3d: bool = True
    notify_deadline_1d: bool = True
    notify_cancellations: bool = True
    digest_hour: int = 9
    timezone: str = DEFAULT_TIMEZONE


@dataclass(frozen=True)
class PushCandidate:
    """Tek bir cihaz + olay için claim-before-send işlemine hazır bildirim adayı."""

    device_id: uuid.UUID
    user_id: uuid.UUID
    fcm_token: str = field(repr=False)
    listing_id: int | None
    event_type: str
    event_key: str
    dedup_key: str
    title: str
    body: str
    channel_id: str
    data: dict[str, str]


def _parse_json_str_list(raw: str | None) -> list[str]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            return [str(x).strip() for x in parsed if str(x).strip()]
    except Exception:
        pass
    return []


def effective_preference_from_row(row: UserPreference | None) -> EffectivePreference:
    """UserPreference ORM satırını (yoksa güvenli varsayılanları) EffectivePreference'a çevirir."""
    if row is None:
        return EffectivePreference()

    cities = tuple(_parse_json_str_list(row.cities_json))
    raw_kpss = [k.upper() for k in _parse_json_str_list(row.kpss_types_json)]
    kpss_types = tuple(raw_kpss) if raw_kpss else DEFAULT_KPSS_TYPES
    tz_name = (row.timezone or DEFAULT_TIMEZONE).strip() or DEFAULT_TIMEZONE

    return EffectivePreference(
        cities=cities,
        kpss_types=kpss_types,
        user_kpss_score=row.user_kpss_score,
        include_special_conditions=bool(row.include_special_conditions),
        notify_new_listings=bool(row.notify_new_listings),
        notify_deadline_3d=bool(row.notify_deadline_3d),
        notify_deadline_1d=bool(row.notify_deadline_1d),
        notify_cancellations=bool(row.notify_cancellations),
        digest_hour=int(row.digest_hour if row.digest_hour is not None else 9),
        timezone=tz_name,
    )


def _safe_zoneinfo(tz_name: str) -> ZoneInfo:
    try:
        return ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo(DEFAULT_TIMEZONE)


def listing_matches_preference(listing: Listing, pref: EffectivePreference) -> bool:
    """Bir ilanın kullanıcının şehir, KPSS, puan ve özel şart tercihleriyle eşleşip eşleşmediğini denetler."""
    # 1) Sadece ana kayıtlar ve uygun (eligible / attention) ilanlar; ineligible & not_job ASLA bildirilmez
    if listing.duplicate_of is not None:
        return False
    if listing.eligibility not in {ELIGIBLE, ATTENTION}:
        return False

    # 2) Özel şart filtresi
    if not pref.include_special_conditions and (
        bool(listing.has_special_conditions) or listing.eligibility == ATTENTION
    ):
        return False

    # 3) KPSS türü kesişimi
    listing_codes = {c.strip().upper() for c in listing.kpss_codes if c and c.strip()}
    if not listing_codes:
        # Geriye dönük güvenli fallback (henüz backfill yapılmamış eski kayıt varsa)
        if (listing.kpss_required or "").strip().lower() == "no":
            listing_codes = {"NONE"}
        else:
            listing_codes = {"P94"}
    pref_codes = {c.strip().upper() for c in pref.kpss_types if c and c.strip()}
    if pref_codes and listing_codes.isdisjoint(pref_codes):
        return False

    # 4) Taban puan filtresi (min_score_numeric NULL ise tüm puanlara uygun)
    if pref.user_kpss_score is not None and listing.min_score_numeric is not None:
        if float(listing.min_score_numeric) > float(pref.user_kpss_score):
            return False

    # 5) Şehir filtresi (pref.cities boşsa 81 ilin tamamı eşleşir)
    if pref.cities:
        pref_cities_norm = {tr_lower(c) for c in pref.cities if c.strip()}
        if NATIONWIDE_LABEL_LOWER not in pref_cities_norm:
            listing_provs_norm = {tr_lower(p) for p in listing.provinces if p and p.strip()}
            if not listing_provs_norm:
                # Yapısal şehir bilgisi boşsa konum metnine güvenli fallback
                loc_norm = tr_lower(listing.locations or "")
                if NATIONWIDE_LABEL_LOWER not in loc_norm and not any(
                    city in loc_norm for city in pref_cities_norm
                ):
                    return False
            else:
                if (
                    NATIONWIDE_LABEL_LOWER not in listing_provs_norm
                    and listing_provs_norm.isdisjoint(pref_cities_norm)
                ):
                    return False

    return True


def _format_listing_notification(event_type: str, listing: Listing) -> tuple[str, str]:
    inst = (listing.institution or "Kamu Kurumu").strip()
    title_raw = (listing.title or "Kamu Personeli Alım İlanı").strip()
    loc = (listing.locations or "Türkiye Geneli").strip()
    kpss_badge = (listing.kpss_type or "KPSS").strip()

    if event_type == PUSH_EVENT_NEW_LISTING:
        title = f"Yeni İlan: {inst}"[:200]
        body = f"{title_raw} ({loc} • {kpss_badge})"[:500]
    elif event_type == PUSH_EVENT_DEADLINE_3D:
        title = f"Son 3 Gün: {inst}"[:200]
        body = f"Başvurusu yakında bitiyor — {title_raw} ({loc})"[:500]
    elif event_type == PUSH_EVENT_DEADLINE_1D:
        title = f"Son Gün Hatırlatması: {inst}"[:200]
        body = f"Son başvuru tarihi yaklaştı — {title_raw} ({loc})"[:500]
    elif event_type == PUSH_EVENT_CANCELLED:
        title = f"İlan Durum Güncellemesi: {inst}"[:200]
        body = f"İptal / değişiklik bildirimi — {title_raw}"[:500]
    else:
        title = f"Kamu Fırsat: {inst}"[:200]
        body = title_raw[:500]
    return title, body


def _listing_event_key(event_type: str, listing: Listing, local_date_str: str) -> str:
    if event_type == PUSH_EVENT_NEW_LISTING:
        return "v1"
    if event_type in {PUSH_EVENT_DEADLINE_3D, PUSH_EVENT_DEADLINE_1D}:
        if listing.end_date is not None:
            return listing.end_date.date().isoformat()
        return local_date_str
    if event_type == PUSH_EVENT_CANCELLED:
        return f"{listing.status or 'cancelled'}:{local_date_str}"
    return local_date_str


def _summarize_institutions(listings: Sequence[Listing], max_items: int = 3) -> str:
    """İlan listesini kurum bazında gruplayıp kısa Türkçe özet üretir (ör. TCDD (15), HSK (1))."""
    counts: dict[str, int] = {}
    display: dict[str, str] = {}
    for lst in listings:
        raw = " ".join((lst.institution or "Kamu Kurumu").split()).strip() or "Kamu Kurumu"
        key = tr_lower(raw)
        counts[key] = counts.get(key, 0) + 1
        if key not in display:
            display[key] = raw
    ordered = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    top = ordered[:max_items]
    parts = [f"{display[k]} ({c})" if c > 1 else display[k] for k, c in top]
    remaining = len(ordered) - len(top)
    if remaining > 0:
        parts.append(f"+{remaining} kurum")
    return ", ".join(parts)


def _build_consolidated_candidate_for_user(
    *,
    uid: uuid.UUID,
    user_devices: Sequence[Device],
    pref: EffectivePreference,
    local_date_str: str,
    new_listings: Sequence[Listing],
    deadline_3d_listings: Sequence[Listing],
    deadline_1d_listings: Sequence[Listing],
    cancelled_listings: Sequence[Listing],
    digest_listings: Sequence[Listing] | None,
    include_daily_digest: bool,
    seen_dedup_keys: set[str],
) -> list[PushCandidate]:
    """Tek taramada kullanıcı/cihaz başına EN FAZLA 1 akıllı birleştirilmiş bildirim üretir."""
    m_new = [lst for lst in new_listings if pref.notify_new_listings and listing_matches_preference(lst, pref)]
    m_1d = [lst for lst in deadline_1d_listings if pref.notify_deadline_1d and listing_matches_preference(lst, pref)]
    m_3d = [lst for lst in deadline_3d_listings if pref.notify_deadline_3d and listing_matches_preference(lst, pref)]
    m_cancel = [lst for lst in cancelled_listings if pref.notify_cancellations and listing_matches_preference(lst, pref)]
    pool = digest_listings if digest_listings is not None else new_listings
    m_digest = [lst for lst in pool if include_daily_digest and listing_matches_preference(lst, pref)]

    # Bildirilecek hiçbir eşleşme yoksa sessiz kal
    if not (m_new or m_1d or m_3d or m_cancel or m_digest):
        return []

    # Yalnızca 1 tekil olay (ve günlük özet kapalı veya toplam 1 ilan) varsa doğrudan o ilana yönlendir
    unique_event_lists = [
        (PUSH_EVENT_CANCELLED, m_cancel),
        (PUSH_EVENT_DEADLINE_1D, m_1d),
        (PUSH_EVENT_NEW_LISTING, m_new),
        (PUSH_EVENT_DEADLINE_3D, m_3d),
    ]
    non_empty_events = [(et, items) for et, items in unique_event_lists if items]
    if (
        len(non_empty_events) == 1
        and len(non_empty_events[0][1]) == 1
        and (not include_daily_digest or len(m_digest) <= 1)
    ):
        ev_type, items = non_empty_events[0]
        only_listing = items[0]
        title, body = _format_listing_notification(ev_type, only_listing)
        channel_id = resolve_android_channel_id(ev_type)
        data = build_fcm_data_payload(ev_type, listing_id=only_listing.id)
        event_key = _listing_event_key(ev_type, only_listing, local_date_str)
        out: list[PushCandidate] = []
        for dev in user_devices:
            dk = build_push_dedup_key(dev.id, only_listing.id, ev_type, event_key)
            if dk in seen_dedup_keys:
                continue
            seen_dedup_keys.add(dk)
            out.append(
                PushCandidate(
                    device_id=dev.id,
                    user_id=uid,
                    fcm_token=dev.fcm_token or "",
                    listing_id=only_listing.id,
                    event_type=ev_type,
                    event_key=event_key,
                    dedup_key=dk,
                    title=title,
                    body=body,
                    channel_id=channel_id,
                    data=data,
                )
            )
        return out

    # Birden fazla ilan / olay: tek, temiz ve bilgi yoğun özet bildirim
    urgent_count = len(m_1d) + len(m_3d)
    title_parts: list[str] = []
    if m_new:
        title_parts.append(f"{len(m_new)} Yeni İlan")
    if urgent_count:
        title_parts.append(f"{urgent_count} Yaklaşan")
    if m_cancel:
        title_parts.append(f"{len(m_cancel)} Durum Güncellemesi")

    if title_parts:
        title = ("Kamu Fırsat: " + " • ".join(title_parts))[:200]
    else:
        title = "Günlük Kamu İlanları Özeti"

    body_segments: list[str] = []
    if m_new:
        body_segments.append(f"Yeni: {_summarize_institutions(m_new)}")
    if m_1d:
        body_segments.append(f"Son gün: {len(m_1d)} ilan")
    elif m_3d:
        body_segments.append(f"Son 3 gün: {len(m_3d)} ilan")
    if m_cancel:
        body_segments.append(f"İptal/değişiklik: {len(m_cancel)} ilan")
    if m_digest:
        body_segments.append(f"Toplam {len(m_digest)} aktif kamu ilanı")
    body = " • ".join(body_segments)[:500] or "Tercihlerinize uygun güncel kamu ilanları sizi bekliyor."

    if m_1d or m_cancel:
        channel_id = resolve_android_channel_id(PUSH_EVENT_DEADLINE_1D)
    elif m_new:
        channel_id = resolve_android_channel_id(PUSH_EVENT_NEW_LISTING)
    else:
        channel_id = resolve_android_channel_id(PUSH_EVENT_DAILY_DIGEST)

    data = build_fcm_data_payload(PUSH_EVENT_DAILY_DIGEST, listing_id=None)
    data["channel_id"] = channel_id

    out = []
    for dev in user_devices:
        dk = build_push_dedup_key(dev.id, None, PUSH_EVENT_DAILY_DIGEST, local_date_str)
        if dk in seen_dedup_keys:
            continue
        seen_dedup_keys.add(dk)
        out.append(
            PushCandidate(
                device_id=dev.id,
                user_id=uid,
                fcm_token=dev.fcm_token or "",
                listing_id=None,
                event_type=PUSH_EVENT_DAILY_DIGEST,
                event_key=local_date_str,
                dedup_key=dk,
                title=title,
                body=body,
                channel_id=channel_id,
                data=data,
            )
        )
    return out


def build_push_candidates(
    db: Session,
    *,
    new_listings: Sequence[Listing] = (),
    deadline_3d_listings: Sequence[Listing] = (),
    deadline_1d_listings: Sequence[Listing] = (),
    cancelled_listings: Sequence[Listing] = (),
    digest_listings: Sequence[Listing] | None = None,
    include_daily_digest: bool = False,
    consolidate_per_device: bool = False,
    now_utc: datetime | None = None,
) -> list[PushCandidate]:
    """Aktif kullanıcı/cihaz çiftleri için tercih filtreli push bildirim adaylarını üretir."""
    ref_utc = now_utc or datetime.now(timezone.utc)
    if ref_utc.tzinfo is None:
        ref_utc = ref_utc.replace(tzinfo=timezone.utc)

    # Yalnızca aktif kullanıcılar + aktif ve fcm_token dolu cihazlar
    rows = db.execute(
        select(Device, User)
        .join(User, Device.user_id == User.id)
        .where(
            User.is_active.is_(True),
            Device.is_active.is_(True),
            Device.fcm_token.is_not(None),
            Device.fcm_token != "",
        )
    ).all()

    if not rows:
        return []

    devices_by_user: dict[uuid.UUID, list[Device]] = {}
    for dev, user in rows:
        if not (dev.fcm_token or "").strip():
            continue
        devices_by_user.setdefault(user.id, []).append(dev)

    if not devices_by_user:
        return []

    user_ids = list(devices_by_user.keys())
    pref_rows = db.scalars(
        select(UserPreference).where(UserPreference.user_id.in_(user_ids))
    ).all()
    pref_map: dict[uuid.UUID, EffectivePreference] = {
        p.user_id: effective_preference_from_row(p) for p in pref_rows
    }

    # Olay grupları
    event_groups: list[tuple[str, Sequence[Listing], str]] = [
        (PUSH_EVENT_NEW_LISTING, new_listings, "notify_new_listings"),
        (PUSH_EVENT_DEADLINE_3D, deadline_3d_listings, "notify_deadline_3d"),
        (PUSH_EVENT_DEADLINE_1D, deadline_1d_listings, "notify_deadline_1d"),
        (PUSH_EVENT_CANCELLED, cancelled_listings, "notify_cancellations"),
    ]

    candidates: list[PushCandidate] = []
    seen_dedup_keys: set[str] = set()

    for uid, user_devices in devices_by_user.items():
        pref = pref_map.get(uid, EffectivePreference())
        user_tz = _safe_zoneinfo(pref.timezone)
        local_date_str = ref_utc.astimezone(user_tz).date().isoformat()

        if consolidate_per_device:
            candidates.extend(
                _build_consolidated_candidate_for_user(
                    uid=uid,
                    user_devices=user_devices,
                    pref=pref,
                    local_date_str=local_date_str,
                    new_listings=new_listings,
                    deadline_3d_listings=deadline_3d_listings,
                    deadline_1d_listings=deadline_1d_listings,
                    cancelled_listings=cancelled_listings,
                    digest_listings=digest_listings,
                    include_daily_digest=include_daily_digest,
                    seen_dedup_keys=seen_dedup_keys,
                )
            )
            continue

        # 1) İlan bazlı olaylar (new_listing, deadline_3d, deadline_1d, cancelled)
        for event_type, listings_seq, flag_attr in event_groups:
            if not listings_seq or not getattr(pref, flag_attr, True):
                continue
            channel_id = resolve_android_channel_id(event_type)
            for lst in listings_seq:
                if not listing_matches_preference(lst, pref):
                    continue
                event_key = _listing_event_key(event_type, lst, local_date_str)
                title, body = _format_listing_notification(event_type, lst)
                data = build_fcm_data_payload(event_type, listing_id=lst.id)
                for dev in user_devices:
                    dk = build_push_dedup_key(dev.id, lst.id, event_type, event_key)
                    if dk in seen_dedup_keys:
                        continue
                    seen_dedup_keys.add(dk)
                    candidates.append(
                        PushCandidate(
                            device_id=dev.id,
                            user_id=uid,
                            fcm_token=dev.fcm_token or "",
                            listing_id=lst.id,
                            event_type=event_type,
                            event_key=event_key,
                            dedup_key=dk,
                            title=title,
                            body=body,
                            channel_id=channel_id,
                            data=data,
                        )
                    )

        # 2) Günlük özet (daily_digest — listing_id=None, kullanıcının yerel YYYY-MM-DD anahtarı)
        if include_daily_digest:
            pool = digest_listings if digest_listings is not None else new_listings
            matched_digest = [lst for lst in pool if listing_matches_preference(lst, pref)]
            matched_new_count = sum(1 for lst in new_listings if listing_matches_preference(lst, pref))
            if matched_digest:
                channel_id = resolve_android_channel_id(PUSH_EVENT_DAILY_DIGEST)
                data = build_fcm_data_payload(PUSH_EVENT_DAILY_DIGEST, listing_id=None)
                title = "Günlük Kamu İlanları Özeti"
                if matched_new_count > 0:
                    body = (
                        f"Tercihlerinize uygun {matched_new_count} yeni ilan dahil "
                        f"toplam {len(matched_digest)} uygun kamu ilanı mevcut."
                    )[:500]
                else:
                    body = (
                        f"Tercihlerinize uygun başvurusu devam eden {len(matched_digest)} kamu ilanı mevcut."
                    )[:500]
                for dev in user_devices:
                    dk = build_push_dedup_key(
                        dev.id,
                        None,
                        PUSH_EVENT_DAILY_DIGEST,
                        local_date_str,
                    )
                    if dk in seen_dedup_keys:
                        continue
                    seen_dedup_keys.add(dk)
                    candidates.append(
                        PushCandidate(
                            device_id=dev.id,
                            user_id=uid,
                            fcm_token=dev.fcm_token or "",
                            listing_id=None,
                            event_type=PUSH_EVENT_DAILY_DIGEST,
                            event_key=local_date_str,
                            dedup_key=dk,
                            title=title,
                            body=body,
                            channel_id=channel_id,
                            data=data,
                        )
                    )

    return candidates
