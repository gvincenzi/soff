import re
import xml.etree.ElementTree as ET
from .utils import clean_text, fetch_text, make_id, normalize_date, today_iso


NEWS_SOURCES = [
    {
        "name": "ANSA Economia",
        "url": "https://www.ansa.it/sito/notizie/economia/economia_rss.xml",
        "category": "Mercato del Lavoro",
        "filter_keywords": True,
    },
    {
        "name": "Il Sole 24 Ore",
        "url": "https://www.ilsole24ore.com/rss/economia.xml",
        "category": "Economia & Lavoro",
        "filter_keywords": True,
    },
    {
        "name": "Ministero del Lavoro",
        "url": "https://www.lavoro.gov.it/_layouts/15/Lavoro.Web/AppPages/RSS",
        "category": "Istituzioni & Normativa",
        "filter_keywords": False,
    },
    {
        "name": "INPS News",
        "url": "https://www.inps.it/it/it.rss.news.xml",
        "category": "Previdenza & Bonus",
        "filter_keywords": False,
    },
    {
        "name": "INAIL News",
        "url": "https://www.inail.it/portale/it.rss.news.xml",
        "category": "Sicurezza & Lavoro",
        "filter_keywords": False,
    },
    {
        "name": "ISTAT Lavoro",
        "url": "https://www.istat.it/tema/lavoro-e-retribuzioni/feed/",
        "category": "Dati & Statistiche",
        "filter_keywords": False,
    },
    {
        "name": "Orizzonte Scuola",
        "url": "https://www.orizzontescuola.it/feed/",
        "category": "Scuola & Formazione",
        "filter_keywords": False,
    },
    {
        "name": "Tecnica della Scuola",
        "url": "https://www.tecnicadellascuola.it/feed",
        "category": "Scuola & Formazione",
        "filter_keywords": False,
    },
]

WORK_KEYWORDS = (
    "lavor", "occupaz", "assunzion", "assum", "concors", "pension",
    "sindacat", "sciopero", "contratt", "ccnl", "stipend", "salari",
    "retribuz", "cassa integraz", "cig", "licenziament", "esuberi",
    "smart working", "telelavoro", "apprendistat", "tirocini", "stage",
    "formazion", "disoccupaz", "naspi", "inps", "inail", "welfare",
    "precari", "partita iva", "autonomi", "impiego", "reclutament",
    "pnrr", "bonus", "conged", "maternit", "sicurezza sul lavoro",
)


def _strip_wp_boilerplate(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"\s*L'articolo\s+.+?\s+sembra essere il primo su\s+.+?\.?$", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*The post\s+.+?\s+appeared first on\s+.+?\.?$", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*\[\.\.\.\]\s*$", "…", text)
    return text.strip()


def _parse_news_items(xml_text: str) -> list[dict]:
    xml_text = xml_text.lstrip("\ufeff \r\n\t")
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        fixed = re.sub(r"&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)", "&amp;", xml_text)
        root = ET.fromstring(fixed)

    items = []
    for item in root.findall(".//item"):
        date_val = (
            item.findtext("pubDate")
            or item.findtext("pubdate")
            or item.findtext("{http://purl.org/dc/elements/1.1/}date")
            or ""
        )
        items.append({
            "title": item.findtext("title") or "",
            "link": item.findtext("link") or "",
            "date": date_val,
            "description": item.findtext("description") or "",
        })
    return items


def collect_news() -> list[dict]:
    today = today_iso()
    news_list = []

    for src in NEWS_SOURCES:
        try:
            xml_body = fetch_text(src["url"])
            raw_items = _parse_news_items(xml_body)
        except Exception as e:
            print(f"[WARN] Errore RSS News {src['name']}: {e}")
            continue

        for item in raw_items:
            title = clean_text(item["title"], max_len=180)
            link = (item["link"] or "").strip()
            if not title or not link:
                continue

            if src["name"] == "ISTAT Lavoro" and "istatnewsletter" in title.lower():
                continue

            raw_desc = clean_text(item["description"], max_len=400)
            summary = clean_text(_strip_wp_boilerplate(raw_desc), max_len=240)

            if src["filter_keywords"]:
                blob = f"{title} {summary}".lower()
                if not any(k in blob for k in WORK_KEYWORDS):
                    continue

            news_list.append({
                "id": make_id("news", link),
                "title": title,
                "source_name": src["name"],
                "category": src["category"],
                "published_at": normalize_date(item["date"]) or today,
                "url": link,
                "summary": summary,
            })

    return news_list
