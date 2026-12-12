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


def normalize_date(raw: str | None) -> str:
    if not raw:
        return ""
    s = str(raw).strip()

    # ISO-like (YYYY-MM-DD...)
    m = re.match(r"^(\d{4}-\d{2}-\d{2})", s)
    if m:
        return m.group(1)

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
