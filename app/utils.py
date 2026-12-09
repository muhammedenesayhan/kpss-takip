"""Yardımcı araçlar: Türkçe metin normalizasyonu, 81 il çıkarımı, tarih ayrıştırma,
robots.txt uyumlu ve tekrar denemeli HTTP istemcisi, PDF/BBCode metin çıkarımı."""
from __future__ import annotations

import hashlib
import html
import io
import logging
import re
import threading
import time
from datetime import date, datetime
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup
from pypdf import PdfReader

from .config import get_settings

logger = logging.getLogger(__name__)

BELIRTILMEMIS = "İlanda belirtilmemiş"

# ---------------------------------------------------------------------------
# Türkçe karakter duyarlı küçük/büyük harf dönüşümü
# ---------------------------------------------------------------------------
_TR_LOWER_MAP = str.maketrans({
    "İ": "i",
    "I": "ı",
    "Ğ": "ğ",
    "Ü": "ü",
    "Ş": "ş",
    "Ö": "ö",
    "Ç": "ç",
    "Â": "a",
    "Î": "i",
    "Û": "u",
    "â": "a",
    "î": "i",
    "û": "u",
})

_ASCII_FOLD_MAP = str.maketrans({
    "ı": "i",
    "ğ": "g",
    "ü": "u",
    "ş": "s",
    "ö": "o",
    "ç": "c",
})


def tr_lower(text: str | None) -> str:
    if not text:
        return ""
    # Python'da 'İ'.lower() -> 'i\u0307' ürettiği için önce maketrans uygula
    s = text.translate(_TR_LOWER_MAP).lower()
    return s.replace("i\u0307", "i")


def tr_ascii_key(text: str | None) -> str:
    s = tr_lower(text).translate(_ASCII_FOLD_MAP)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def clean_whitespace(text: str | None) -> str:
    if not text:
        return ""
    s = text.replace("\xa0", " ").replace("\u200b", "")
    s = re.sub(r"[ \t\f\v]+", " ", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


def strip_bbcode_and_html(raw: str | None) -> str:
    """Kariyer Kapısı BBCode ([b], [size=..], [table] vb.) ve HTML etiketlerini temizler."""
    if not raw:
        return ""
    s = html.unescape(raw)
    # Satır sonu üreten etiketler
    s = re.sub(r"<\s*(?:br|p|/p|/div|/tr|/li|li)\b[^>]*>", "\n", s, flags=re.IGNORECASE)
    s = re.sub(r"\[(?:/tr|/p|br|\*)\]", "\n", s, flags=re.IGNORECASE)
    # BBCode etiketlerini kaldır
    s = re.sub(r"\[/?[a-zA-Z0-9_]+(?:=[^\]]*)?\]", " ", s)
    # Kalan HTML etiketlerini kaldır
    if "<" in s and ">" in s:
        s = BeautifulSoup(s, "lxml").get_text("\n")
    return clean_whitespace(s)


def make_uid(source: str, external_id: str) -> str:
    return hashlib.sha256(f"{source}:{external_id}".encode("utf-8")).hexdigest()[:40]


def sha256_text(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Türkiye'nin 81 İli
# ---------------------------------------------------------------------------
PROVINCES_81: list[str] = [
    "Adana", "Adıyaman", "Afyonkarahisar", "Ağrı", "Amasya", "Ankara", "Antalya",
    "Artvin", "Aydın", "Balıkesir", "Bilecik", "Bingöl", "Bitlis", "Bolu",
    "Burdur", "Bursa", "Çanakkale", "Çankırı", "Çorum", "Denizli", "Diyarbakır",
    "Edirne", "Elazığ", "Erzincan", "Erzurum", "Eskişehir", "Gaziantep", "Giresun",
    "Gümüşhane", "Hakkari", "Hatay", "Isparta", "Mersin", "İstanbul", "İzmir",
    "Kars", "Kastamonu", "Kayseri", "Kırklareli", "Kırşehir", "Kocaeli", "Konya",
    "Kütahya", "Malatya", "Manisa", "Kahramanmaraş", "Mardin", "Muğla", "Muş",
    "Nevşehir", "Niğde", "Ordu", "Rize", "Sakarya", "Samsun", "Siirt", "Sinop",
    "Sivas", "Tekirdağ", "Tokat", "Trabzon", "Tunceli", "Şanlıurfa", "Uşak",
    "Van", "Yozgat", "Zonguldak", "Aksaray", "Bayburt", "Karaman", "Kırıkkale",
    "Batman", "Şırnak", "Bartın", "Ardahan", "Iğdır", "Yalova", "Karabük",
    "Kilis", "Osmaniye", "Düzce",
]

# Günlük dilde başka anlama da gelebilen kısa/belirsiz il adları: bağlam kontrolü yapılır
_AMBIGUOUS_PROVINCES = {"ağrı", "aydın", "batman", "bolu", "kars", "muş", "ordu", "uşak", "van"}

_PROVINCE_PATTERNS: list[tuple[str, re.Pattern[str], bool]] = [
    (
        p,
        re.compile(rf"(?<![a-zçğıöşü]){re.escape(tr_lower(p))}(?![a-zçğıöşü])"),
        tr_lower(p) in _AMBIGUOUS_PROVINCES,
    )
    for p in PROVINCES_81
]


def extract_provinces(text: str | None, title_or_inst: str | None = None) -> list[str]:
    """Metinden Türkiye'nin 81 ilinden geçenleri sırayla döndürür."""
    found: list[str] = []
    head_low = tr_lower(title_or_inst or "")
    body_low = tr_lower(text or "")
    combined_raw = f"{title_or_inst or ''}\n{text or ''}"

    for prov, pat, ambiguous in _PROVINCE_PATTERNS:
        plow = tr_lower(prov)
        if pat.search(head_low):
            found.append(prov)
            continue
        if not pat.search(body_low):
            continue
        if not ambiguous:
            found.append(prov)
            continue
        # Belirsiz il adlarında bağlam ara: "Ordu İli", "ORDU", "Van Valiliği", "Muş'ta" vb.
        ctx_pat = re.compile(
            rf"(?:\b{re.escape(prov.upper())}\b|"
            rf"{re.escape(plow)}\s+(?:il[iı]|valiliğ|belediye|üniversite|adliye|müdürlüğ|başkanlığ)|"
            rf"(?:il[iı]\s*[:\-]\s*){re.escape(plow)})"
        )
        if ctx_pat.search(combined_raw) or ctx_pat.search(body_low):
            found.append(prov)
    return found


# ---------------------------------------------------------------------------
# Türkçe Tarih Ayrıştırma
# ---------------------------------------------------------------------------
_TR_MONTHS = {
    "ocak": 1, "oca": 1,
    "şubat": 2, "subat": 2, "şub": 2,
    "mart": 3, "mar": 3,
    "nisan": 4, "nis": 4,
    "mayıs": 5, "mayis": 5, "may": 5,
    "haziran": 6, "haz": 6,
    "temmuz": 7, "tem": 7,
    "ağustos": 8, "agustos": 8, "ağu": 8,
    "eylül": 9, "eylul": 9, "eyl": 9,
    "ekim": 10, "eki": 10,
    "kasım": 11, "kasim": 11, "kas": 11,
    "aralık": 12, "aralik": 12, "ara": 12,
}

_NUM_DATE_RE = re.compile(
    r"\b(0?[1-9]|[12]\d|3[01])[./\-](0?[1-9]|1[0-2])[./\-](20[2-3]\d)"
    r"(?:\s*(?:saat\s*)?([01]?\d|2[0-3])[:.]([0-5]\d))?\b",
    re.IGNORECASE,
)

_WORD_DATE_RE = re.compile(
    r"\b(0?[1-9]|[12]\d|3[01])\s+"
    r"(ocak|şubat|subat|mart|nisan|mayıs|mayis|haziran|temmuz|ağustos|agustos|eylül|eylul|ekim|kasım|kasim|aralık|aralik)"
    r"\s+(20[2-3]\d)\b",
    re.IGNORECASE,
)


def parse_iso_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    v = value.strip()
    for fmt in (
        "%Y-%m-%dT%H:%M:%S.%f",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d",
        "%d.%m.%Y %H:%M",
        "%d.%m.%Y",
        "%d/%m/%Y",
    ):
        try:
            dt = datetime.strptime(v[:26], fmt)
            if fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y"):
                return dt.replace(hour=23, minute=59, second=0)
            return dt
        except ValueError:
            continue
    return None


def parse_tr_dates_in_text(text: str | None) -> list[datetime]:
    """Metin içindeki tüm GG.AA.YYYY ve 'GG Ay YYYY' tarihlerini bulur."""
    if not text:
        return []
    low = tr_lower(text)
    results: list[tuple[int, datetime]] = []
    for m in _NUM_DATE_RE.finditer(low):
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        hh = int(m.group(4)) if m.group(4) is not None else 23
        mm = int(m.group(5)) if m.group(5) is not None else 59
        try:
            results.append((m.start(), datetime(y, mo, d, hh, mm)))
        except ValueError:
            pass
    for m in _WORD_DATE_RE.finditer(low):
        d, mname, y = int(m.group(1)), m.group(2), int(m.group(3))
        mo = _TR_MONTHS.get(mname)
        if mo:
            try:
                results.append((m.start(), datetime(y, mo, d, 23, 59)))
            except ValueError:
                pass
    results.sort(key=lambda x: x[0])
    return [dt for _, dt in results]


def extract_application_dates(text: str | None, published_date: date | None = None) -> tuple[datetime | None, datetime | None]:
    """İlan metninden başvuru başlangıç ve son başvuru tarihini çıkarır."""
    if not text:
        return None, None
    low = tr_lower(text)

    # 1) Tarih aralığı: "02.12.2026 - 16.12.2026 tarihleri arasında" veya "02/12/2026 ile 16/12/2026"
    range_re = re.compile(
        r"(0?[1-9]|[12]\d|3[01])[./\-](0?[1-9]|1[0-2])[./\-](20[2-3]\d)"
        r"\s*(?:\-|–|—|ile|ilâ|tarihinden)\s*"
        r"(0?[1-9]|[12]\d|3[01])[./\-](0?[1-9]|1[0-2])[./\-](20[2-3]\d)",
    )
    for m in range_re.finditer(low):
        ctx = low[max(0, m.start() - 120): m.end() + 120]
        if any(k in ctx for k in ("başvur", "basvur", "müracaat", "ilan", "tercih")):
            try:
                s_dt = datetime(int(m.group(3)), int(m.group(2)), int(m.group(1)), 9, 0)
                e_dt = datetime(int(m.group(6)), int(m.group(5)), int(m.group(4)), 23, 59)
                if e_dt >= s_dt:
                    return s_dt, e_dt
            except ValueError:
                pass

    start_dt: datetime | None = None
    end_dt: datetime | None = None

    # 2) Açık etiketli satırlar
    start_kw = re.compile(r"(?:başvuru\s*başla\w*\s*tarih\w*|başlangıç\s*tarih\w*|müracaat\s*başla\w*)\s*[:\-]?\s*([^\n]{6,60})")
    end_kw = re.compile(
        r"(?:son\s*başvuru\s*tarih\w*|başvuru\s*bitiş\s*tarih\w*|başvuru\s*son\s*tarih\w*|"
        r"bitiş\s*tarih\w*|son\s*müracaat\s*tarih\w*)\s*[:\-]?\s*([^\n]{6,80})"
    )
    m = start_kw.search(low)
    if m:
        dts = parse_tr_dates_in_text(m.group(1))
        if dts:
            start_dt = dts[0].replace(hour=9, minute=0)
    m = end_kw.search(low)
    if m:
        dts = parse_tr_dates_in_text(m.group(1))
        if dts:
            end_dt = dts[-1]

    # 3) "... tarihine kadar başvurularını ..." kalıbı
    if not end_dt:
        until_re = re.compile(r"([^\n.;]{0,50}?(?:20[2-3]\d)[^\n.;]{0,40}?tarihine\s*kadar|mesai\s*bitimine\s*kadar)")
        for um in until_re.finditer(low):
            window = low[max(0, um.start() - 60): um.end() + 20]
            if any(k in window for k in ("başvur", "müracaat", "teslim", "kariyer kapısı", "e-devlet")):
                dts = parse_tr_dates_in_text(window)
                if dts:
                    end_dt = dts[-1]
                    break

    # 4) Resmî Gazete "yayımı tarihinden itibaren 15 gün içinde" kalıbı
    if not end_dt and published_date:
        rel_re = re.compile(r"yayım\w*\s*tarihinden\s*itibaren\s*(\d{1,2})\s*(?:\([^)]+\)\s*)?gün\s*içinde")
        rm = rel_re.search(low)
        if rm:
            from datetime import timedelta
            days = int(rm.group(1))
            if 1 <= days <= 60:
                start_dt = start_dt or datetime(published_date.year, published_date.month, published_date.day, 9, 0)
                end_d = published_date + timedelta(days=days)
                end_dt = datetime(end_d.year, end_d.month, end_d.day, 23, 59)

    return start_dt, end_dt


def format_dt_tr(dt: datetime | date | None, with_time: bool = False) -> str:
    if dt is None:
        return BELIRTILMEMIS
    if isinstance(dt, datetime):
        if with_time and not (dt.hour == 23 and dt.minute == 59) and not (dt.hour == 0 and dt.minute == 0):
            return dt.strftime("%d.%m.%Y %H:%M")
        return dt.strftime("%d.%m.%Y")
    return dt.strftime("%d.%m.%Y")


# ---------------------------------------------------------------------------
# robots.txt uyumlu, tekrar denemeli, nazik HTTP istemcisi + PDF okuma
# ---------------------------------------------------------------------------
class PoliteHttpClient:
    def __init__(self) -> None:
        self._settings = get_settings()
        self._session = requests.Session()
        self._session.headers.update({
            "User-Agent": self._settings.user_agent,
            "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.5",
        })
        self._robots_cache: dict[str, RobotFileParser | None] = {}
        self._host_last_req: dict[str, float] = {}
        self._lock = threading.Lock()

    def is_allowed(self, url: str) -> bool:
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            return False
        origin = f"{parsed.scheme}://{parsed.netloc}"
        with self._lock:
            if origin not in self._robots_cache:
                rp = RobotFileParser()
                robots_url = f"{origin}/robots.txt"
                try:
                    r = self._session.get(robots_url, timeout=10, allow_redirects=True)
                    ct = (r.headers.get("Content-Type") or "").lower()
                    # Bazı siteler (ör. osym.gov.tr) 404 yerine HTML ana sayfa döndürür
                    if r.status_code == 200 and "html" not in ct and "<html" not in r.text[:300].lower():
                        rp.parse(r.text.splitlines())
                        self._robots_cache[origin] = rp
                    else:
                        self._robots_cache[origin] = None
                except Exception:
                    self._robots_cache[origin] = None
            rp = self._robots_cache[origin]
        if rp is None:
            return True
        try:
            return rp.can_fetch(self._settings.user_agent, url) and rp.can_fetch("*", url)
        except Exception:
            return True

    def _throttle(self, url: str) -> None:
        host = urlparse(url).netloc
        delay = max(0.0, float(self._settings.polite_delay_seconds))
        if delay <= 0:
            return
        with self._lock:
            last = self._host_last_req.get(host, 0.0)
            now = time.monotonic()
            target = max(now, last + delay)
            self._host_last_req[host] = target
            wait = target - now
        if wait > 0:
            time.sleep(wait)

    def request(
        self,
        method: str,
        url: str,
        *,
        check_robots: bool = True,
        timeout: int | None = None,
        max_retries: int | None = None,
        **kwargs,
    ) -> requests.Response:
        if check_robots and not self.is_allowed(url):
            raise PermissionError(f"robots.txt erişime izin vermiyor: {url}")

        retries = self._settings.max_retries if max_retries is None else max_retries
        tout = self._settings.request_timeout if timeout is None else timeout
        last_exc: Exception | None = None

        for attempt in range(1, retries + 1):
            self._throttle(url)
            try:
                resp = self._session.request(method.upper(), url, timeout=tout, **kwargs)
                # 403/401/429/CAPTCHA durumlarında zorlama yapma
                if resp.status_code in (401, 403, 451):
                    return resp
                if resp.status_code >= 500 and attempt < retries:
                    time.sleep(1.5 * attempt)
                    continue
                return resp
            except requests.RequestException as exc:
                last_exc = exc
                if attempt < retries:
                    time.sleep(1.5 * attempt)
                    continue
                raise
        assert last_exc is not None
        raise last_exc

    def get(self, url: str, **kwargs) -> requests.Response:
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs) -> requests.Response:
        return self.request("POST", url, **kwargs)

    def fetch_text(self, url: str, *, max_pdf_bytes: int = 5_000_000) -> tuple[str, str]:
        """URL'den (HTML veya PDF) düz metin ve içerik tipini ('html'/'pdf'/'blocked'/'error') döndürür."""
        t_start = time.monotonic()
        resp = self.get(url, stream=True, timeout=18, max_retries=2)
        try:
            if resp.status_code in (401, 403, 451):
                return "", "blocked"
            if resp.status_code >= 400:
                return "", f"http_{resp.status_code}"

            ct = (resp.headers.get("Content-Type") or "").lower()
            cl = int(resp.headers.get("Content-Length") or "0") if (resp.headers.get("Content-Length") or "").isdigit() else 0
            is_pdf_hint = "application/pdf" in ct or url.lower().split("?")[0].endswith(".pdf")
            if is_pdf_hint and cl > max_pdf_bytes:
                return "", "pdf_too_large"
            # Video/arşiv/görsel dosyalarını indirme
            if any(m in ct for m in ("image/", "video/", "audio/", "application/zip", "application/x-rar", "octet-stream")):
                if not url.lower().split("?")[0].endswith(".pdf"):
                    return "", "binary_skipped"

            buf = bytearray()
            cap = max_pdf_bytes if is_pdf_hint else 2_500_000
            for chunk in resp.iter_content(chunk_size=32768):
                if chunk:
                    buf.extend(chunk)
                if len(buf) > cap:
                    if is_pdf_hint:
                        return "", "pdf_too_large"
                    break
                if time.monotonic() - t_start > 25:
                    break
            raw_bytes = bytes(buf)
        finally:
            resp.close()

        is_pdf = is_pdf_hint or raw_bytes[:4] == b"%PDF"
        if is_pdf:
            if len(raw_bytes) > max_pdf_bytes:
                return "", "pdf_too_large"
            return extract_pdf_text(raw_bytes), "pdf"

        # HTML metin çözümü
        enc = "utf-8"
        if "charset=" in ct:
            enc = ct.split("charset=")[-1].split(";")[0].strip() or "utf-8"
        else:
            head = raw_bytes[:4096].decode("ascii", errors="ignore").lower()
            if "windows-1254" in head or "iso-8859-9" in head:
                enc = "cp1254"
        try:
            html_text = raw_bytes.decode(enc, errors="replace")
        except LookupError:
            html_text = raw_bytes.decode("utf-8", errors="replace")

        soup = BeautifulSoup(html_text, "lxml")
        for tag in soup(["script", "style", "noscript", "nav", "footer", "header"]):
            tag.decompose()
        return clean_whitespace(soup.get_text("\n")), "html"


def decode_response_html(resp: requests.Response) -> str:
    """Türkçe sitelerde sık görülen UTF-8 / windows-1254 / iso-8859-9 kodlamasını doğru çözer."""
    raw = resp.content
    ct = (resp.headers.get("Content-Type") or "").lower()
    if "charset=" in ct:
        enc = ct.split("charset=")[-1].split(";")[0].strip()
        try:
            return raw.decode(enc, errors="replace")
        except LookupError:
            pass
    # Meta charset kontrolü
    head = raw[:4096].decode("ascii", errors="ignore").lower()
    if "windows-1254" in head or "iso-8859-9" in head:
        return raw.decode("cp1254", errors="replace")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp1254", errors="replace")


def extract_pdf_text(pdf_bytes: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(pdf_bytes))
        pages = [(p.extract_text() or "") for p in reader.pages[:40]]
        return clean_whitespace("\n".join(pages))
    except Exception as exc:
        logger.debug("PDF metin çıkarma hatası: %s", exc)
        return ""


def normalize_url(base_url: str, href: str | None) -> str:
    if not href:
        return ""
    h = href.strip()
    if not h or h.startswith(("javascript:", "mailto:", "tel:", "#")):
        return ""
    return urljoin(base_url, h)


_http_client: PoliteHttpClient | None = None


def get_http_client() -> PoliteHttpClient:
    global _http_client
    if _http_client is None:
        _http_client = PoliteHttpClient()
    return _http_client
