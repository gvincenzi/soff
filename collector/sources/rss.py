import re
import xml.etree.ElementTree as ET
from .utils import clean_text, fetch_text, make_id, normalize_date, today_iso


RSS_SOURCES = [
    {
        "name": "Gazzetta Ufficiale S4",
        "url": "https://www.gazzettaufficiale.it/rss/S4",
        "category": "Concorsi & Bandi",
        "location": "Italia",
        "remote": False,
    },
    {
        "name": "LavoroPerTe Emilia-Romagna",
        "url": "https://lavoroperte.regione.emilia-romagna.it/MyPortal/RssVacancy",
        "category": "Lavoro",
        "location": "Emilia-Romagna",
        "remote": False,
    },
    {
        "name": "CercoLavoro",
        "url": "https://www.cercolavoro.com/rss/offerte+lavoro+rss.jsp?idsettore=&idprovincia=&idfunzione=&qualifica=&cmd=CERCA",
        "category": "Lavoro",
        "location": "Italia",
        "remote": False,
    },
    {
        "name": "JobAnnunci",
        "url": "http://www.jobannunci.com/rss/OfferteLavoro.php",
        "category": "Lavoro",
        "location": "Italia",
        "remote": False,
    },
    {
        "name": "E-Recruitment",
        "url": "http://www.e-recruitment.it/rss/Ultimi.php",
        "category": "Lavoro",
        "location": "Italia",
        "remote": False,
    },
    {
        "name": "Scambieuropei",
        "url": "https://www.scambieuropei.info/feed/",
        "category": "Formazione",
        "location": "Italia / Europa",
        "remote": False,
    },
    {
        "name": "We Work Remotely",
        "url": "https://weworkremotely.com/remote-jobs.rss",
        "category": "Lavoro Remoto / Tech",
        "location": "Remoto (EU / Worldwide)",
        "remote": True,
    },
    {
        "name": "IProgrammatori.it",
        "url": "https://www.iprogrammatori.it/rss/offerte-di-lavoro.xml",
        "category": "Lavoro",
        "location": "Italia",
        "remote": False,
    },
    {
        "name": "Emeis Italia",
        "url": "https://www.carriere.emeisitalia.it/handlers/offerRss.ashx?LCID=1040",
        "category": "Lavoro",
        "location": "Italia",
        "remote": False,
    },
    {
        "name": "RomaLavora",
        "url": "https://www.romalavora.com/rss/all/",
        "category": "Lavoro",
        "location": "Roma",
        "remote": False,
    },
    {
        "name": "InfoBandi CSVnet",
        "url": "https://infobandi.csvnet.it/feed/",
        "category": "Concorsi & Bandi",
        "location": "Italia / Europa",
        "remote": False,
    },
]

TRAINING_KEYWORDS = (
    "master ", "corso ", "alta formazione", "tirocinio", "tirocini",
    "stage", "borsa di studio", "borse di studio", "concorso", "volontariato",
)

SCAMBI_ALLOW = (
    "tirocin", "stage", "lavoro", "concorso", "borsa", "borse",
    "volontariat", "corpo europeo", "esc", "scambio", "training", "opportunità",
)


def _is_wwr_valid_for_italy(title: str, region: str, description: str) -> bool:
    reg = (region or "").lower()
    ttl = (title or "").lower()
    desc = (description or "").lower()

    excluded = [
        "usa only", "us only", "north america only", "americas only",
        "uk only", "canada only", "latam only", "apac only",
    ]
    combined = f"{reg} {ttl} {desc[:300]}"
    if any(ex in combined for ex in excluded):
        return False

    allowed = ["anywhere", "worldwide", "europe", "emea", "italy", "italia", "global"]
    if reg and any(k in reg for k in allowed):
        return True
    if not reg and any(k in combined for k in ["anywhere in the world", "worldwide", "europe", "emea"]):
        return True
    return False


def _detect_category(default_cat: str, title: str) -> str:
    if default_cat == "Lavoro":
        ttl = (title or "").lower()
        if any(k in ttl for k in TRAINING_KEYWORDS):
            return "Formazione"
    return default_cat

def _enrich_source_fields(
    source_name: str,
    title: str,
    description: str,
    default_location: str,
    default_org: str,
) -> tuple[str, str, str, str]:
    """Restituisce (title, organization, location, summary) ripuliti per fonti specifiche."""
    desc_clean = clean_text(description, max_len=1000)

    if source_name == "Emeis Italia":
        clean_title = re.sub(r"^\d{4}-\d+\s*-\s*", "", title)
        clean_title = re.sub(r"\s+M/F\b", "", clean_title, flags=re.IGNORECASE).strip(" -")
        loc = default_location
        m_loc = re.search(
            r"(?:di|a|presso|sede\s+di|RSA\s+di)\s+([A-ZÀ-Ú][a-zà-ú]+(?:\s+[A-ZÀ-Ú][a-zà-ú]+)?\s*\([A-Z]{2}\))",
            desc_clean,
        )
        if m_loc:
            loc = m_loc.group(1)
        summary_src = desc_clean
        if "Descrizione dell'incarico :" in desc_clean:
            summary_src = desc_clean.split("Descrizione dell'incarico :", 1)[1].strip()
        return clean_title or title, "Emeis Italia", loc, clean_text(summary_src, max_len=240)

    if source_name == "RomaLavora":
        org = default_org
        loc = default_location
        clean_title = title
        m = re.match(
            r"^(.+?)\s*\((?:Full-time|Part-time|Stage|Tirocinio|Freelance|A progetto|Determinato|Indeterminato|Apprendistato)[^)]*\)\s*,\s*(.+)$",
            title,
            re.IGNORECASE,
        )
        if m:
            clean_title = m.group(1).strip()
            rest = m.group(2).strip()
            if "," in rest:
                parts = [p.strip() for p in rest.rsplit(",", 1)]
                if len(parts) == 2 and parts[0] and len(parts[1]) <= 35:
                    org, loc = parts[0], parts[1]
                else:
                    org = rest
            else:
                org = rest
        return clean_title, org, loc, clean_text(desc_clean, max_len=240)

    return title, default_org, default_location, clean_text(desc_clean, max_len=240)

def _parse_feed_items(xml_text: str) -> list[dict]:
    root = ET.fromstring(xml_text)
    items = []

    dc_ns = "{http://purl.org/dc/elements/1.1/}"
    for item in root.findall(".//item"):
        items.append({
            "title": item.findtext("title") or "",
            "link": item.findtext("link") or "",
            "date": item.findtext("pubDate") or "",
            "description": item.findtext("description") or "",
            "region": item.findtext("region") or "",
            "creator": item.findtext(f"{dc_ns}creator") or "",
        })

    if items:
        return items

    rss1_ns = "{http://purl.org/rss/1.0/}"
    rdf_items = root.findall(f".//{rss1_ns}item")
    if rdf_items:
        for item in rdf_items:
            items.append({
                "title": item.findtext(f"{rss1_ns}title") or "",
                "link": item.findtext(f"{rss1_ns}link") or "",
                "date": item.findtext(f"{dc_ns}date") or item.findtext(f"{rss1_ns}pubDate") or "",
                "description": item.findtext(f"{rss1_ns}description") or "",
                "region": "",
                "creator": item.findtext(f"{dc_ns}creator") or "",
            })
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
            "region": "",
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

            if src["name"] == "Gazzetta Ufficiale S4" and "GRADUATORIA" in title.upper():
                continue

            if src["name"] == "Scambieuropei":
                text_check = f"{title} {item['description']}".lower()
                if not any(k in text_check for k in SCAMBI_ALLOW):
                    continue

            if src["name"] == "We Work Remotely":
                if not _is_wwr_valid_for_italy(title, item.get("region", ""), item["description"]):
                    continue

            default_org = clean_text(item.get("creator"), max_len=100) or src["name"]
            title, org, location, summary = _enrich_source_fields(
                src["name"], title, item["description"], src["location"], default_org
            )
            
            category = _detect_category(src["category"], title)
            is_remote = src["remote"] or any(
                k in f"{title} {item['description']}".lower()
                for k in ("full remote", "full-remote", "100% remoto", "totalmente da remoto")
            )

            offers.append({
                "id": make_id("rss", link),
                "title": title,
                "organization": org,
                "location": location,
                "remote": is_remote,
                "category": category,
                "published_at": normalize_date(item["date"]) or today,
                "expires_at": "",
                "url": link,
                "source_name": src["name"],
                "source_type": "RSS",
                "summary": summary,
            })

            
    return offers
