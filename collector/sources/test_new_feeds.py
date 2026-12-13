#!/usr/bin/env python3
"""
SOFF - Test isolato di feed RSS / Atom / RDF e XML generici (solo stdlib).
Non modifica nulla del progetto.

Uso:
  python3 collector/sources/test_new_feeds.py URL [URL ...]
  FEED_URLS="url1 url2" python3 collector/sources/test_new_feeds.py

Variabili opzionali:
  SAMPLES  numero di item di esempio (default 5)
  UA_MODE  auto | python-default | soff | browser (default auto)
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


def collect_urls(argv):
    text = " ".join(argv) or os.environ.get("FEED_URLS", "")
    return list(dict.fromkeys(re.findall(r"https?://[^\s,\"'<>]+", text)))


def make_key(url):
    p = urlparse(url)
    return re.sub(r"[^a-z0-9]+", "_", (p.netloc + p.path).lower()).strip("_")[:60]


def local(tag):
    return tag.split("}", 1)[-1] if isinstance(tag, str) else ""


def strip_html(s):
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", unescape(s or "")))).strip()


def clip(s, n=260):
    s = re.sub(r"\s+", " ", s or "").strip()
    return s if len(s) <= n else s[:n] + "..."


def norm_url(u):
    return u.split("#")[0].rstrip("/")


def norm_title(t):
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()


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
    out.update(body=raw, bytes=len(raw), elapsed=round(time.time() - t0, 2))
    return out


def parse_xml(body):
    body = body.lstrip(b"\xef\xbb\xbf \r\n\t")
    head = body[:300].lower()
    if head.startswith(b"<!doctype html") or b"<html" in head:
        raise ValueError("risposta HTML (non XML): captcha, pagina errore o URL sbagliato")
    try:
        return ET.fromstring(body), False
    except ET.ParseError:
        fixed = re.sub(rb"&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)", b"&amp;", body)
        return ET.fromstring(fixed), True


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


def analyze_standard(items, existing):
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
            "author": child_text(it, {"creator", "author"}),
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
        "with_author": sum(1 for r in rows if r["author"]),
        "with_category": sum(1 for r in rows if r["cats"]),
        "date_min": min(dates).isoformat() if dates else "",
        "date_max": max(dates).isoformat() if dates else "",
        "newest_age_days": (today - max(dates)).days if dates else None,
        "items_last_45d": sum(1 for d in dates if (today - d).days <= 45),
        "dup_links": len(links) - len(set(links)),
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


def verdict_standard(s):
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
    if s["items_last_45d"] == 0 or (n >= 5 and s["items_last_45d"] < 5):
        probs.append(f"pochi item negli ultimi 45 gg ({s['items_last_45d']}/{n})")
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


def flatten(el, prefix=""):
    out = {}
    for c in el:
        path = f"{prefix}{local(c.tag)}"
        if len(c):
            out.update(flatten(c, path + "/"))
        else:
            out[path] = strip_html(c.text or "")
        for k, v in c.attrib.items():
            out[f"{path}@{k}"] = v.strip()
    return out


def analyze_custom(root, existing):
    rtag = local(root.tag)
    children = Counter(local(c.tag) for c in root)
    if not children:
        return None, "KO", [f"XML custom <{rtag}> senza elementi figli"]
    rec_tag = children.most_common(1)[0][0]
    recs = [c for c in root if local(c.tag) == rec_tag]
    flat = [flatten(r) for r in recs]
    n = len(flat)

    filled, vals, lens = Counter(), defaultdict(Counter), defaultdict(int)
    links, titles, dates = [], [], []
    for f in flat:
        rec_link = next((v for v in f.values() if v.startswith("http")), "")
        if rec_link:
            links.append(rec_link)
        rec_title = next((v for k, v in f.items()
                          if any(w in k.lower() for w in ("title", "titolo", "posizione", "role")) and v), "")
        if rec_title:
            titles.append(rec_title)
        for k, v in f.items():
            if v:
                filled[k] += 1
                lens[k] += len(v)
                vals[k][v[:100]] += 1
                d = parse_date(v)
                if d:
                    dates.append(d)

    today = date.today()
    fields_summary = {
        k: {
            "filled": f"{filled[k]}/{n}",
            "avg_len": lens[k] // filled[k],
            "distinct": len(vals[k]),
            "top_values": vals[k].most_common(6) if len(vals[k]) <= 25 else [v for v, _ in vals[k].most_common(3)],
        }
        for k in sorted(filled, key=lambda x: -filled[x])
    }
    stats = {
        "record_tag": rec_tag,
        "items": n,
        "with_link": len(links),
        "date_min": min(dates).isoformat() if dates else "",
        "date_max": max(dates).isoformat() if dates else "",
        "newest_age_days": (today - max(dates)).days if dates else None,
        "already_in_offers_json": sum(1 for l in links if norm_url(l) in existing),
        "fields": fields_summary,
    }
    samples = [{k: clip(v, 220) for k, v in f.items() if v} for f in flat[:SAMPLES]]
    probs = ["formato XML non standard (richiede parser dedicato)"]
    if not links:
        probs.append("nessun URL trovato nei record")
    return {"recs": recs, "stats": stats, "samples": samples, "links": links, "titles": titles}, "WARN", probs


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


def main():
    urls = collect_urls(sys.argv[1:])
    if not urls:
        log("Errore: nessun URL fornito (passali da CLI o in FEED_URLS).")
        sys.exit(1)

    ua_list = ([(UA_MODE, UA_PROFILES[UA_MODE])]
               if UA_MODE in UA_PROFILES else list(UA_PROFILES.items()))
    existing = load_existing_urls()
    log(f"URL da testare: {len(urls)} | UA_MODE={UA_MODE} | offers.json={len(existing)} URL")

    report, link_sets, title_sets = [], {}, {}
    for url in urls:
        key = make_key(url)
        log("\n" + "=" * 78 + f"\n{key} -> {url}\n" + "=" * 78)
        entry = {"key": key, "url": url, "ua_results": {}}
        best = None
        for name, ua in ua_list:
            r = fetch(url, ua)
            entry["ua_results"][name] = {k: r[k] for k in
                ("status", "final_url", "content_type", "bytes", "elapsed", "error")}
            log(f"[{name:14}] HTTP {r['status']} | {r['bytes']} B | {r['elapsed']}s | "
                f"{r['content_type']} | {r['error']}")
            if r["status"] == 200 and r["bytes"] > 0 and best is None:
                best = (name, r)

        if not best:
            entry.update(verdict="KO", problems=["nessun UA ha ottenuto HTTP 200"])
            log("-> VERDETTO: KO (nessun HTTP 200)")
            report.append(entry)
            continue

        ua_name, r = best
        entry["working_ua"] = ua_name
        try:
            root, sanitized = parse_xml(r["body"])
        except Exception as e:
            entry.update(verdict="KO", problems=[f"XML non valido: {e}"],
                         head=r["body"][:250].decode("utf-8", "replace"))
            log(f"-> VERDETTO: KO ({e})\n   inizio body: {entry['head']!r}")
            report.append(entry)
            continue

        rtag = local(root.tag).lower()
        if rtag in ("feed", "rss", "rdf"):
            if rtag == "feed":
                kind, items = "Atom", [e for e in root.iter() if local(e.tag) == "entry"]
            else:
                kind = "RSS" if rtag == "rss" else "RSS 1.0 (RDF)"
                items = [e for e in root.iter() if local(e.tag) == "item"]
            ftitle = next((c.text.strip() for c in root.iter()
                           if local(c.tag) == "title" and (c.text or "").strip()), "")
            rows, stats = analyze_standard(items, existing)
            v, probs = verdict_standard(stats)
            if sanitized:
                probs.append("XML richiede sanificazione &")
            entry.update(format=kind, feed_title=ftitle, stats=stats, verdict=v, problems=probs)
            link_sets[key] = {norm_url(x["link"]) for x in rows if x["link"]}
            title_sets[key] = {norm_title(x["title"]) for x in rows if x["title"]}
            log(f"Formato: {kind} | titolo: {ftitle} | UA ok: {ua_name}")
            log(json.dumps(stats, ensure_ascii=False, indent=2))
            entry["samples"] = [{
                "title": x["title"][:160], "link": x["link"],
                "date": x["date"].isoformat() if x["date"] else "",
                "author": x["author"], "cats": x["cats"][:5], "desc": x["desc"][:260],
            } for x in rows[:SAMPLES]]
            for i, s in enumerate(entry["samples"], 1):
                log(f"\n  #{i} {s['title']}\n     {s['date']} | {s['author']} | {s['link']}\n     {s['desc']}")
            if items:
                log("\n  --- XML primo item (max 2000 char) ---\n"
                    + ET.tostring(items[0], encoding="unicode")[:2000])
        else:
            res, v, probs = analyze_custom(root, existing)
            entry.update(format=f"XML custom <{local(root.tag)}>", verdict=v, problems=probs)
            if res:
                entry.update(stats=res["stats"], samples=res["samples"])
                link_sets[key] = {norm_url(l) for l in res["links"]}
                title_sets[key] = {norm_title(t) for t in res["titles"]}
                log(f"Formato: XML custom <{local(root.tag)}> | UA ok: {ua_name}")
                log(json.dumps(res["stats"], ensure_ascii=False, indent=2))
                for i, s in enumerate(res["samples"], 1):
                    log(f"\n  #{i} " + json.dumps(s, ensure_ascii=False))
                if res["recs"]:
                    log("\n  --- XML primo record (max 2000 char) ---\n"
                        + ET.tostring(res["recs"][0], encoding="unicode")[:2000])

        log(f"\n-> VERDETTO: {entry['verdict']} {entry.get('problems', [])}")
        report.append(entry)

    overlaps, keys = [], list(link_sets)
    for i in range(len(keys)):
        for j in range(i + 1, len(keys)):
            a, b = keys[i], keys[j]
            overlaps.append({"a": a, "b": b,
                             "common_links": len(link_sets[a] & link_sets[b]),
                             "common_titles": len(title_sets[a] & title_sets[b])})
    if overlaps:
        log("\n" + "=" * 78 + "\nSOVRAPPOSIZIONI TRA FEED\n" + "=" * 78)
        for o in overlaps:
            log(f"{o['a']} x {o['b']}: link={o['common_links']} titoli={o['common_titles']}")

    with open("feed-test-report.json", "w", encoding="utf-8") as fh:
        json.dump({"generated": datetime.now(timezone.utc).isoformat(),
                   "feeds": report, "overlaps": overlaps}, fh, ensure_ascii=False, indent=2)

    md = ["# SOFF - Test nuovi feed", "",
          "| Feed | Verdetto | HTTP/UA | Formato | Item | Ultimo item | Ultimi 45gg | Già in offers.json |",
          "|---|---|---|---|---|---|---|---|"]
    for e in report:
        s = e.get("stats") or {}
        ua = f"200/{e['working_ua']}" if e.get("working_ua") else "-"
        md.append(f"| {e['key']} | **{e['verdict']}** | {ua} | {e.get('format', '-')} | "
                  f"{s.get('items', '-')} | {s.get('date_max', '-')} | "
                  f"{s.get('items_last_45d', '-')} | {s.get('already_in_offers_json', '-')} |")
    md.append("")
    for e in report:
        md.append(f"### {e['key']}: {e['verdict']}")
        if e.get("problems"):
            md.append("Note/Problemi: " + "; ".join(e["problems"]))
        for s in e.get("samples", [])[:3]:
            if "link" in s:
                md.append(f"- {s.get('date', '')} · [{s.get('title', '')}]({s['link']})")
            else:
                md.append(f"- `{clip(json.dumps(s, ensure_ascii=False), 180)}`")
        md.append("")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write("\n".join(md) + "\n")


if __name__ == "__main__":
    main()
