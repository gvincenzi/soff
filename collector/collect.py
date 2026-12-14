from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from sources.inpa import collect_inpa
from sources.news import collect_news
from sources.remote_apis import collect_jobicy, collect_remotive
from sources.rss import collect_rss


ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"


def deduplicate_and_filter(offers: list[dict], max_age_days: int = 45) -> list[dict]:
    cutoff = (datetime.now(timezone.utc) - timedelta(days=max_age_days)).strftime("%Y-%m-%d")
    seen_urls = set()
    cleaned = []

    for offer in offers:
        url = offer.get("url", "").strip()
        if not url or url in seen_urls:
            continue

        pub_date = offer.get("published_at", "")
        if not offer.get("expires_at") and pub_date and pub_date < cutoff:
            continue

        seen_urls.add(url)
        cleaned.append(offer)

    cleaned.sort(key=lambda x: x.get("published_at", ""), reverse=True)
    return cleaned


def deduplicate_news(items: list[dict], max_age_days: int = 14, limit: int = 120) -> list[dict]:
    cutoff = (datetime.now(timezone.utc) - timedelta(days=max_age_days)).strftime("%Y-%m-%d")
    seen_urls = set()
    cleaned = []

    for item in items:
        url = item.get("url", "").strip()
        if not url or url in seen_urls:
            continue

        pub_date = item.get("published_at", "")
        if pub_date and pub_date < cutoff:
            continue

        seen_urls.add(url)
        cleaned.append(item)

    cleaned.sort(key=lambda x: x.get("published_at", ""), reverse=True)
    return cleaned[:limit]


def write_rss_feed(offers: list[dict], output_path: Path, limit: int = 50):
    rss = ET.Element("rss", version="2.0")
    channel = ET.SubElement(rss, "channel")
    ET.SubElement(channel, "title").text = "SOFF · Sorgenti Open Formazione & Futuro"
    ET.SubElement(channel, "link").text = "https://gvincenzi.github.io/soff/"
    ET.SubElement(channel, "description").text = "Bacheca civica di lavoro e formazione da fonti aperte · Erede di SoffBlog (dal 17 maggio 2012)"
    ET.SubElement(channel, "language").text = "it"
    ET.SubElement(channel, "lastBuildDate").text = format_datetime(datetime.now(timezone.utc))

    for offer in offers[:limit]:
        item = ET.SubElement(channel, "item")
        ET.SubElement(item, "title").text = f"[{offer['source_name']}] {offer['title']}"
        ET.SubElement(item, "link").text = offer["url"]
        ET.SubElement(item, "guid", isPermaLink="false").text = offer["id"]
        desc = f"{offer['organization']} — {offer['location']}"
        if offer.get("expires_at"):
            desc += f" (Scadenza: {offer['expires_at']})"
        if offer.get("summary"):
            desc += f" | {offer['summary']}"
        ET.SubElement(item, "description").text = desc

    tree = ET.ElementTree(rss)
    ET.indent(tree, space="  ")
    tree.write(output_path, encoding="utf-8", xml_declaration=True)


def main():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    all_offers = []

    collectors = [
        ("inPA", collect_inpa),
        ("RSS Italia", collect_rss),
        ("Remotive", collect_remotive),
        ("Jobicy", collect_jobicy),
    ]

    for label, fn in collectors:
        try:
            res = fn()
            print(f"[OK] {label}: {len(res)} offerte raccolte")
            all_offers.extend(res)
        except Exception as e:
            print(f"[ERR] {label}: {e}")

    final_offers = deduplicate_and_filter(all_offers)
    sources_present = sorted({o["source_name"] for o in final_offers})
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    payload = {
        "generated_at": now_iso,
        "count": len(final_offers),
        "sources": sources_present,
        "offers": final_offers,
    }

    offers_path = DATA_DIR / "offers.json"
    offers_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    feed_path = DATA_DIR / "feed.xml"
    write_rss_feed(final_offers, feed_path)

    # Raccolta notizie sul mondo del lavoro
    raw_news = []
    try:
        raw_news = collect_news()
        print(f"[OK] Notizie Lavoro: {len(raw_news)} articoli raccolti")
    except Exception as e:
        print(f"[ERR] Notizie Lavoro: {e}")

    final_news = deduplicate_news(raw_news)
    news_sources = sorted({n["source_name"] for n in final_news})
    news_payload = {
        "generated_at": now_iso,
        "count": len(final_news),
        "sources": news_sources,
        "news": final_news,
    }

    news_path = DATA_DIR / "news.json"
    news_path.write_text(json.dumps(news_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\nSalvati {len(final_offers)} annunci e {len(final_news)} notizie in {DATA_DIR}")


if __name__ == "__main__":
    main()
