"""Tüm kaynak tarama modülleri için temel arayüz."""
from __future__ import annotations

from dataclasses import dataclass, field

from ..schemas import RawListing


@dataclass
class ScrapeOutcome:
    source_name: str
    display_name: str
    listings: list[RawListing] = field(default_factory=list)
    active_external_ids: set[str] | None = None  # Tam liste veren API'lerde yayından kalkanları bulmak için
    status: str = "ok"  # ok | error | blocked | disabled
    error_message: str = ""
    notes: list[str] = field(default_factory=list)


class BaseScraper:
    name: str = "base"
    display_name: str = "Base Scraper"

    def scrape(self, *, known_urls: set[str] | None = None, first_run: bool = False) -> ScrapeOutcome:
        raise NotImplementedError
