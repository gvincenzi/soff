import xml.etree.ElementTree as ET
from .utils import clean_text, fetch_text, make_id, normalize_date, today_iso


RSS_SOURCES = [
    {
        "name": "Gazzetta Ufficiale S4",
        "url": "https://www.gazzettaufficiale.it/rss/S4",
        "category": "Concorsi & Bandi",
        "location": "Italia",
    },
    {
        "name": "CercoLavoro",
        "url": "https://www.cercolavoro.com/rss/offerte+lavoro+rss.jsp?idsettore=&idprovincia=&idfunzione=&qualifica=&cmd=CERCA",
        "category": "Lavoro",
        "location": "Italia",
    },
    {
        "name": "JobAnnunci",
        "url": "http://www.jobannunci.com/rss/OfferteLavoro.php",
        "category": "Lavoro",
        "location": "Italia",
    },
    {
        "name": "E-Recruitment",
        "url": "http://www.e-recruitment.it/rss/Ultimi.php",
        "category": "Lavoro",
        "location": "Italia",
    },
]


def _parse_feed_items(xml_text: str) -> list[dict]:
    root = ET.fromstring(xml_text)
    items = []

    for item in root.findall(".//item"):
        items.append({
            "title": item.findtext("title") or "",
            "link": item.findtext("link") or "",
            "date": item.findtext("pubDate") or "",
            "description": item.findtext("description") or "",
        })

    if items:
        return items

    ns = {"atom": "http://www.w3.org/2005/Atom"}
    atom_entries = root.findall(".//atom:entry", ns) or root.findall(".//entry")
    for entry in atom_entries:
        t = entry.find("atom:title", ns) or entry.find("title")
        l = entry.find("atom:link", ns) or entry.find("link")
        d = entry.find("atom:updated", ns) or entry.find("atom:published", ns) or entry.find("updated") or entry.find("published")
        s = entry.find("atom:summary", ns) or entry.find("summary")
        items.append({
            "title": t.text if t is not None and t.text else "",
            "link": l.attrib.get("href", "") if l is not None else "",
            "date": d.text if d is not None and d.text else "",
            "description": s.text if s is not None and s.text else "",
        })

    return items


def collect_rss() -> list[dict]:
    today = today_iso()
    offers = []

    for src in RSS_SOURCES:
        try:
            xml_body = fetch_text(src["url"])
            raw_items = _parse_feed_items(xml_body)
        except Exception as e:
            print(f"[WARN] Errore RSS {src['name']}: {e}")
            continue

        for item in raw_items:
            title = clean_text(item["title"], max_len=180)
            link = (item["link"] or "").strip()
            if not title or not link:
                continue

            # Salta eventuali graduatorie pure dalla Gazzetta Ufficiale per mantenere la bacheca orientata ai bandi aperti
            if src["name"] == "Gazzetta Ufficiale S4" and "GRADUATORIA" in title.upper():
                continue

            offers.append({
                "id": make_id("rss", link),
                "title": title,
                "organization": src["name"],
                "location": src["location"],
                "remote": False,
                "category": src["category"],
                "published_at": normalize_date(item["date"]) or today,
                "expires_at": "",
                "url": link,
                "source_name": src["name"],
                "source_type": "RSS",
                "summary": clean_text(item["description"], max_len=240),
            })

    return offers
