#!/usr/bin/env python3
"""
SOFF - Test isolato nuove sorgenti RSS/Atom (solo libreria standard).
Non modifica nulla del progetto.
Output: log su stdout, GITHUB_STEP_SUMMARY (markdown), feed-test-report.json
"""
import gzip
import json
import os
import re
import time
import zlib
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import date, datetime
from email.utils import parsedate_to_datetime
from html import unescape
from urllib.parse import urlparse

FEEDS = [
    ("iprogrammatori_lavoro", "https://www.iprogrammatori.it/rss/offerte-di-lavoro.xml"),
    ("iprogrammatori_crawler", "https://www.iprogrammatori.it/rss/offerte-lavoro-crawler.xml"),
    ("joblist_all", "https://www.joblist.it/rss/all/"),
    ("italiadomani_makers",
     "https://www.italiadomani.gov.it/content/sogei-ng/it/it/feed-rss.makers_notices_feed_rss.xml"),
    ("italiadomani_recipients",
     "https://www.italiadomani.gov.it/content/sogei-ng/it/it/feed-rss.recipients_notices_feed_rss.xml"),
]

UA_PROFILES = {
    "python-default": None,
    "soff": "SOFF-Collector/1.0 (+https://github.com/gvincenzi/soff)",
    "browser": ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"),
}

SAMPLES = int(os.environ.get("SAMPLES", "5") or "5")
TIMEOUT = 25
FRESH_DAYS = 30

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


def log(msg=""):
    print(msg, flush=True)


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
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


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


def parse_feed(body):
    root = ET.fromstring(body.lstrip(b"\xef\xbb\xbf \r\n\t"))
    rtag = local(root.tag).lower()
    if rtag == "feed":
        kind, items = "Atom", [e for e in root.iter() if local(e.tag) == "entry"]
    elif rtag in ("rss", "rdf"):
        kind = "RSS" if rtag == "rss" else "RSS 1.0 (RDF)"
        items = [e for e in root.iter() if local(e.tag) == "item"]
    else:
        raise ValueError(f"root inatteso: <{rtag}>")
    title = next((c.text.strip() for c in root.iter()
                  if local(c.tag) == "title" and (c.text or "").strip()), "")
    return kind, title, items


def norm_url(u):
    return u.split("#")[0].rstrip("/")


def norm_title(t):
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()


def analyze(items, existing):
    today = date.today()
    rows, tags = [], Counter()
    for it in items:
        for c in it:
            tags[local(c.tag)] += 1
        rows.append({
            "title": strip_html(child_text(it, {"title"})),
            "link": item_link(it),
            "date": parse_date(child_text(it, {"pubdate", "published", "updated", "date", "issued"})),
            "desc": strip_html(child_text(it, {"description", "summary", "content", "encoded"})),
            "cats": [strip_html(c.text) for c in it
                     if local(c.tag) == "category" and (c.text or "").strip()],
        })
    n = len(rows)
    dates = [r["date"] for r in rows if r["date"]]
    links = [r["link"] for r in rows if r["link"]]
    blob = lambda r: f'{r["title"]} {r["desc"]} {" ".join(r["cats"])}'
    stats = {
        "items": n,
        "with_link": len(links),
        "with_date": len(dates),
        "with_desc": sum(1 for r in rows if r["desc"]),
        "with_category": sum(1 for r in rows if r["cats"]),
        "date_min": min(dates).isoformat() if dates else "",
        "date_max": max(dates).isoformat() if dates else "",
        "newest_age_days": (today - max(dates)).days if dates else None,
        "items_last_45d": sum(1 for d in dates if (today - d).days <= 45),
        "future_dates": sum(1 for d in dates if d > today),
        "dup_links": len(links) - len(set(links)),
        "http_only_links": sum(1 for l in links if l.startswith("http://")),
        "link_domains": dict(Counter(urlparse(l).netloc for l in links).most_common(6)),
        "italy_hits": sum(1 for r in rows if ITALY_RE.search(blob(r))),
        "foreign_hits": sum(1 for r in rows if FOREIGN_RE.search(blob(r))),
        "remote_hits": sum(1 for r in rows if REMOTE_RE.search(blob(r))),
        "italian_text_items": sum(1 for r in rows
                                  if sum(w in f" {blob(r).lower()} " for w in IT_WORDS) >= 2),
        "avg_desc_len": round(sum(len(r["desc"]) for r in rows) / n) if n else 0,
        "already_in_offers_json": sum(1 for l in links if norm_url(l) in existing),
        "item_child_tags": dict(tags.most_common(20)),
    }
    return rows, stats


def verdict(s):
    n, probs = s["items"], []
    if n == 0:
        return "KO", ["0 item"]
    if s["with_link"] < n:
        probs.append("item senza link")
    if s["with_date"] < n * 0.8:
        probs.append("molte date mancanti")
    age = s["newest_age_days"]
    if age is None:
        probs.append("nessuna data utilizzabile")
    elif age > FRESH_DAYS:
        probs.append(f"feed non fresco (ultimo item {age} gg fa)")
    if s["foreign_hits"] > n * 0.2:
        probs.append("molti riferimenti a paesi esteri")
    if s["italy_hits"] < n * 0.3 and s["remote_hits"] == 0:
        probs.append("pochi riferimenti all'Italia")
    if s["italian_text_items"] < n * 0.5:
        probs.append("testo poco italiano")
    if s["avg_desc_len"] < 40:
        probs.append("descrizioni molto corte/assenti")
    if s["dup_links"]:
        probs.append(f"{s['dup_links']} link duplicati")
    return ("OK" if not probs else "WARN"), probs


def load_existing_urls():
    for p in ("data/offers.json", "site/data/offers.json"):
        if os.path.exists(p):
            try:
                with open(p, encoding="utf-8") as fh:
                    data = json.load(fh)
                if isinstance(data, dict):
                    data = data.get("offers", [])
                return {norm_url(o.get("url", "")) for o in data}
            except Exception as e:
                log(f"(warn) impossibile leggere {p}: {e}")
    return set()


# ------------------------------------------------------------------ main
def main():
    existing = load_existing_urls()
    log(f"URL già presenti in offers.json: {len(existing)}")
    report, link_sets, title_sets = [], {}, {}

    for key, url in FEEDS:
        log("\n" + "=" * 78 + f"\n{key} -> {url}\n" + "=" * 78)
        entry = {"key": key, "url": url, "ua_results": {}}
        best = None
        for name, ua in UA_PROFILES.items():
            r = fetch(url, ua)
            entry["ua_results"][name] = {k: r[k] for k in
                ("status", "final_url", "content_type", "bytes", "elapsed", "error")}
            log(f"[{name:14}] HTTP {r['status']} | {r['bytes']} B | {r['elapsed']}s | "
                f"{r['content_type']} | {r['error']}")
            if r["status"] == 200 and r["bytes"] > 0 and best is None:
                best = (name, r)
        if not best:
            entry["verdict"], entry["problems"] = "KO", ["nessun UA ha ottenuto HTTP 200"]
            log("-> KO: nessun UA ha ottenuto HTTP 200")
            report.append(entry)
            continue

        ua_name, r = best
        entry["working_ua"] = ua_name
        try:
            kind, ftitle, items = parse_feed(r["body"])
        except Exception as e:
            entry["verdict"], entry["problems"] = "KO", [f"XML non valido: {e}"]
            entry["head"] = r["body"][:300].decode("utf-8", "replace")
            log(f"-> KO: XML non valido ({e})\n   inizio body: {entry['head']!r}")
            report.append(entry)
            continue

        rows, stats = analyze(items, existing)
        v, probs = verdict(stats)
        entry.update(format=kind, feed_title=ftitle, stats=stats, verdict=v, problems=probs)
        link_sets[key] = {norm_url(x["link"]) for x in rows if x["link"]}
        title_sets[key] = {norm_title(x["title"]) for x in rows if x["title"]}
        log(f"Formato: {kind} | titolo feed: {ftitle} | UA ok: {ua_name}")
        log(json.dumps(stats, ensure_ascii=False, indent=2))

        entry["samples"] = [{
            "title": x["title"][:160], "link": x["link"],
            "date": x["date"].isoformat() if x["date"] else "",
            "cats": x["cats"][:5], "desc": x["desc"][:300],
        } for x in rows[:SAMPLES]]
        for i, s in enumerate(entry["samples"], 1):
            log(f"\n  #{i} {s['title']}\n     {s['date']} | {s['link']}\n"
                f"     cat={s['cats']}\n     {s['desc']}")
        if items:
            raw = ET.tostring(items[0], encoding="unicode")
            entry["first_item_xml"] = raw[:2000]
            log("\n  --- XML primo item (max 2000 char) ---\n" + raw[:2000])
        log(f"\n-> VERDETTO: {v} {probs}")
        report.append(entry)

    # sovrapposizioni tra feed
    overlaps, keys = [], list(link_sets)
    for i in range(len(keys)):
        for j in range(i + 1, len(keys)):
            a, b = keys[i], keys[j]
            overlaps.append({"a": a, "b": b,
                             "common_links": len(link_sets[a] & link_sets[b]),
                             "common_titles": len(title_sets[a] & title_sets[b])})
    log("\n" + "=" * 78 + "\nSOVRAPPOSIZIONI TRA FEED\n" + "=" * 78)
    for o in overlaps:
        log(f"{o['a']} x {o['b']}: link comuni={o['common_links']} titoli comuni={o['common_titles']}")

    with open("feed-test-report.json", "w", encoding="utf-8") as fh:
        json.dump({"generated": datetime.utcnow().isoformat() + "Z",
                   "feeds": report, "overlaps": overlaps}, fh, ensure_ascii=False, indent=2)

    # riepilogo markdown
    md = ["# SOFF - Test nuovi feed", "",
          "| Feed | Verdetto | HTTP/UA | Formato | Item | Ultimo item | Ultimi 45gg | IT hits | Estero | Già in offers.json |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for e in report:
        s = e.get("stats")
        if s:
            md.append(f"| {e['key']} | **{e['verdict']}** | 200/{e['working_ua']} | {e['format']} | "
                      f"{s['items']} | {s['date_max']} | {s['items_last_45d']} | {s['italy_hits']} | "
                      f"{s['foreign_hits']} | {s['already_in_offers_json']} |")
        else:
            md.append(f"| {e['key']} | **{e['verdict']}** | - | - | - | - | - | - | - | - |")
    md.append("")
    for e in report:
        md.append(f"### {e['key']}: {e['verdict']}")
        if e.get("problems"):
            md.append("Problemi: " + "; ".join(e["problems"]))
        for s in e.get("samples", [])[:3]:
            md.append(f"- {s['date']} · [{s['title']}]({s['link']})")
        md.append("")
    md.append("### Sovrapposizioni")
    md += [f"- {o['a']} × {o['b']}: {o['common_links']} link, {o['common_titles']} titoli" for o in overlaps]
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write("\n".join(md) + "\n")


if __name__ == "__main__":
    main()
