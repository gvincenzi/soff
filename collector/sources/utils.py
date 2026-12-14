from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import hashlib
import html
import json
import re
import ssl
import urllib.request


HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; SOFF-Collector/1.0; +https://github.com/gvincenzi/soff)"
}


def fetch_text(url: str, method: str = "GET", payload: dict | None = None, extra_headers: dict | None = None) -> str:
    headers = dict(HEADERS)
    if extra_headers:
        headers.update(extra_headers)

    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(req, timeout=20, context=ctx) as resp:
        return resp.read().decode("utf-8", errors="replace")


def clean_text(raw: str | None, max_len: int = 240) -> str:
    if not raw:
        return ""
    text = html.unescape(str(raw))
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > max_len:
        text = text[: max_len - 1].rstrip() + "…"
    return text


ITALIAN_MONTHS = {
    "gennaio": 1, "febbraio": 2, "marzo": 3, "aprile": 4,
    "maggio": 5, "giugno": 6, "luglio": 7, "agosto": 8,
    "settembre": 9, "ottobre": 10, "novembre": 11, "dicembre": 12,
}


def normalize_date(raw: str | None) -> str:
    if not raw:
        return ""
    s = str(raw).strip()

    # ISO-like (YYYY-MM-DD...)
    m = re.match(r"^(\d{4}-\d{2}-\d{2})", s)
    if m:
        return m.group(1)

    # Formato italiano numerico (DD/MM/YYYY o DD-MM-YYYY, es. INPS / INAIL)
    m_it = re.match(r"^(\d{2})[/\-](\d{2})[/\-](\d{4})", s)
    if m_it:
        d, mo, y = int(m_it.group(1)), int(m_it.group(2)), int(m_it.group(3))
        if 1 <= mo <= 12 and 1 <= d <= 31:
            return f"{y:04d}-{mo:02d}-{d:02d}"

    # Formato discorsivo italiano (es. "Lunedì, dicembre 14, 2026 - 11:03" o "14 dicembre 2026")
    s_low = s.lower()
    m_word_mdy = re.search(
        r"\b(gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre|dicembre)\s+(\d{1,2}),?\s+(\d{4})\b",
        s_low,
    )
    if m_word_mdy:
        mo = ITALIAN_MONTHS[m_word_mdy.group(1)]
        d = int(m_word_mdy.group(2))
        y = int(m_word_mdy.group(3))
        return f"{y:04d}-{mo:02d}-{d:02d}"

    m_word_dmy = re.search(
        r"\b(\d{1,2})\s+(gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre|dicembre)\s+(\d{4})\b",
        s_low,
    )
    if m_word_dmy:
        d = int(m_word_dmy.group(1))
        mo = ITALIAN_MONTHS[m_word_dmy.group(2)]
        y = int(m_word_dmy.group(3))
        return f"{y:04d}-{mo:02d}-{d:02d}"

    # RFC 2822 (tipico dei feed RSS)
    try:
        dt = parsedate_to_datetime(s)
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%d")
    except Exception:
        return ""


def make_id(prefix: str, unique_value: str) -> str:
    digest = hashlib.sha1(unique_value.encode("utf-8")).hexdigest()[:12]
    return f"{prefix}_{digest}"


def today_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")
