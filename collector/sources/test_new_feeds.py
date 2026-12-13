#!/usr/bin/env python3
"""
SOFF - Test isolato di feed RSS / Atom / RDF e XML generici (solo stdlib).
Non modifica nulla del progetto.

Uso:
  python3 collector/sources/test_new_feeds.py URL [URL ...]
  FEED_URLS="url1 url2" python3 collector/sources/test_new_feeds.py

Variabili opzionali:
  SAMPLES  numero di item di esempio (default 5)
  UA_MODE  auto | python-default | soff | browser   (default auto)

Output: log su stdout, GITHUB_STEP_SUMMARY, feed-test-report.json
"""
import gzip
import json
import os
import re
import sys
import time
import zlib
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from urllib.parse import urlparse

UA_PROFILES = {
    "python-default": None,
    "soff": "SOFF-Collector/1.0 (+https://github.com/gvincenzi/soff)",
    "browser": ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"),
}

SAMPLES = int(os.environ.get("SAMPLES", "5") or "5")
UA_MODE = (os.environ.get("UA_MODE", "auto") or "auto").strip()
TIMEOUT = 30
FRESH_DAYS = 30
RECENT_DAYS = 45

ITALY_RE = re.compile(
    r"\b(italia|italy|milano|roma|torino|napoli|bologna|firenze|genova|palermo|bari|"
    r"verona|padova|brescia|bergamo|trento|bolzano|cagliari|catania|lombardia|lazio|"
    r"piemonte|veneto|emilia|toscana|campania|puglia|sicilia|sardegna|liguria|marche|"
    r"abruzzo|umbria|calabria|friuli|basilicata|molise|trentino|aosta)\b", re.I)
FOREIGN_RE = re.compile(
    r"\b(germany|deutschland|united states|usa|london|france|spain|madrid|berlin|"
    r"paris|canada|australia|india|dubai|singapore)\b", re.I)
REMOTE_RE = re.compile(r"\b(remot[oe]|smart ?working|full remote|da remoto|telelavoro)\b", re.I)
IT_WORDS = (" di ", " il ", " per ", " con ", " la ", " le ", " un ", " una ", " del ", " della ")
DATE_HINT = re.compile(r"^\d{4}-\d{2}-\d{2}|^\d{2}[/-]\d{2}[/-]\d{4}|^[A-Za-z]{3},\s*\d{1,2}\s")


def log(msg=""):
    print(msg, flush=True)


# ------------------------------------------------------------------ input
def collect_urls(argv):
    text = " ".join(argv) or os.environ.get("FEED_URLS", "")
    return list(dict.fromkeys(re.findall(r"https?://[^\s,\"'<>]+", text)))


def slug(url):
    p = urlparse(url)
    return re.sub(r"[^a-z0-9]+", "_", (p.netloc + p.path).lower()).strip("_")[:60]


# ------------------------------------------------------------------ fetch
def fetch(url, ua):
    headers = {
        "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml;q=0.9, */*;q=0.5",
        "Accept-Encoding": "gzip, deflate",
        "Accept-Language": "it-IT,it;q=0.9,en;q=0.5",
    }
    if ua:
        headers["User-Agent"] = ua
    req = urllib.request.Request(url, headers=headers)
    t0 = time.time()
    out = {"status": None, "final_url": url, "content_type": "", "bytes": 0,
           "elapsed": 0.0, "error": "", "body": b""}
    raw, enc = b"", ""
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            raw = r.read()
            enc = (r.headers.get("Content-Encoding") or "").lower()
            out.update(status=r.status, final_url=r.geturl(),
                       content_type=r.headers.get("Content-Type", ""))
    except urllib.error.HTTPError as e:
        try:
            raw = e.read()
        except Exception:
            raw = b""
        enc = (e.headers.get("Content-Encoding") or "").lower() if e.headers else ""
        out.update(status=e.code, error=f"HTTPError {e.code} {e.reason}",
                   content_type=e.headers.get("Content-Type", "") if e.headers else "")
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"
        out["elapsed"] = round(time.time() - t0, 2)
        return out
    try:
        if "gzip" in enc:
            raw = gzip.decompress(raw)
        elif "deflate" in enc:
            raw = zlib.decompress(raw)
    except Exception as e:
        out["error"] += f" decompress:{e}"
    out["body"] = raw
    out["bytes"] = len(raw)
    out["elapsed"] = round(time.time() - t0, 2)
    return out


# ------------------------------------------------------------------ parse
def local(tag):
    return tag.split("}", 1)[-1] if isinstance(tag, str) else ""


def strip_html(s):
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", unescape(s or "")))).strip()


def clip(s, n=300):
    s = re.sub(r"\s+", " ", s or "").strip()
    return s if len(s) <= n else s[:n] + "…"


def parse_date(s):
    s = (s or "").strip()
    if not s:
        return None
    try:
        return parsedate_to_datetime(s).date()
    except Exception:
        pass
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).date()
    except Exception:
        pass
    for fmt in ("%d/%m/%Y", "%Y-%m-%d %H:%M:%S", "%d-%m-%Y"):
        try:
            return datetime.strptime(s[:19], fmt).date()
        except Exception:
            continue
    return None


def child_text(el, names):
    for c in el:
        if local(c.tag).lower() in names and (c.text or "").strip():
            return c.text.strip()
    return ""


def item_link(el):
    for c in el:
        if local(c.tag) == "link":
            href = c.attrib.get("href")
            if href and c.attrib.get("rel", "alternate") == "alternate":
                return href.strip()
            if (c.text or "").strip():
                return c.text.strip()
    g = child_text(el, {"guid"})
    return g if g.startswith("http") else ""


def parse_xml(body):
    """Ritorna (root, sanificato?). Solleva ValueError / ParseError."""
    body = body.lstrip(b"\xef\xbb\xbf \r\n\t")
    head = body[:300].lower()
    if head.startswith(b"<!doctype html") or b"<html" in head:
        raise ValueError("risposta HTML (non XML): captcha, pagina errore o URL sbagliato")
    try:
        return ET.fromstring(body), False
    except ET.ParseError:
        fixed = re.sub(rb"&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)", b"&amp;", body)
        return ET.fromstring(fixed), True


def norm_url(u):
    return u.split("#")[0].rstrip("/")


def norm_title(t):
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()


# ------------------------------------------------------------------ feed standard
def analyze(items, existing):
    today = date.today()
    rows, tags = [], Counter()
    for it in items:
        for c in it:
            tags[local(c.tag)] += 1
        raw_desc = child_text(it, {"description", "summary", "content", "encoded"})
        rows.append({
            "title": strip_html(child_text(it, {"title"})),
            "link": item_link(it),
            "date": parse_date(child_text(it, {"pubdate", "published", "updated", "date", "issued"})),
            "desc": strip_html(raw_desc),
            "raw_has_html": bool(re.search(r"<[a-z/][^>]*>|&lt;[a-z/]", raw_desc, re.I)),
            "author": child_text(it, {"creator", "author"}),
            "cats": [strip_html(c.text) for c in it
                     if local(c.tag) == "category" and (c.text or "").strip()],
        })
