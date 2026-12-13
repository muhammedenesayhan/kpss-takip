"""Tarayıcılar ve sınıflandırıcı arasındaki standart veri yapıları."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime


@dataclass
class RawPosition:
    """Bir ilanın altındaki tekil kadro / pozisyon (ör. Kariyer Kapısı alt ilanları)."""
    title: str = ""
    count: int | None = None
    locations: list[str] = field(default_factory=list)
    text: str = ""
    education: str = ""
    kpss_type: str = ""
    min_score: str = ""


@dataclass
class RawListing:
    """Her tarama modülünün ürettiği ham ilan nesnesi."""
    source: str
    external_id: str
    institution: str = ""
    title: str = ""
    official_url: str = ""
    apply_url: str = ""
    discovered_via: str = ""
    published_date: date | None = None
    start_date: datetime | None = None
    end_date: datetime | None = None
    raw_text: str = ""
    positions: list[RawPosition] = field(default_factory=list)
    locations_hint: list[str] = field(default_factory=list)
    count_hint: str = ""
    education_hint: str = ""
    kpss_type_hint: str = ""
    min_score_hint: str = ""
    kpss_required_hint: str = ""  # "yes" | "no" | ""
    age_hint: str = ""
    special_hint: str = ""
    application_method_hint: str = ""
    status_hint: str = ""
    verified: bool = True
    verification_note: str = ""
    is_cancellation: bool = False
