import json
from .utils import clean_text, fetch_text, normalize_date, today_iso


def _is_valid_for_italy(title: str, location_text: str) -> bool:
    loc = (location_text or "").lower()
    ttl = (title or "").lower()

    allowed_geo = ["italy", "italia", "europe", "emea", "worldwide", "anywhere"]
    if not any(k in loc for k in allowed_geo):
        return False

    excluded = [
        "usa only", "us only", "uk only", "united kingdom", "germany", "deutschland",
        "switzerland", "france", "spain", "netherlands", "poland", "nordics",
        "latam", "canada", "australia", "(m/w/d)", "(m/f/d)"
    ]
    combined = f"{loc} {ttl}"
    if any(ex in combined for ex in excluded) and "italy" not in combined and "italia" not in combined:
        return False

    return True


def collect_remotive() -> list[dict]:
    today = today_iso()
    raw = fetch_text("https://remotive.com/api/remote-jobs?limit=50")
    jobs = json.loads(raw).get("jobs", [])
    offers = []

    for j in jobs:
        title = clean_text(j.get("title"), max_len=180)
        loc = clean_text(j.get("candidate_required_location"), max_len=80)
        url = (j.get("url") or "").strip()
        if not title or not url or not _is_valid_for_italy(title, loc):
            continue

        offers.append({
            "id": f"remotive_{j.get('id')}",
            "title": title,
            "organization": clean_text(j.get("company_name"), max_len=100) or "Azienda remota",
            "location": loc or "Remoto",
            "remote": True,
            "category": "Lavoro Remoto / Tech",
            "published_at": normalize_date(j.get("publication_date")) or today,
            "expires_at": "",
            "url": url,
            "source_name": "Remotive",
            "source_type": "API",
            "summary": clean_text(j.get("description"), max_len=240),
        })

    return offers


def collect_jobicy() -> list[dict]:
    today = today_iso()
    raw = fetch_text("https://jobicy.com/api/v2/remote-jobs?count=50")
    jobs = json.loads(raw).get("jobs", [])
    offers = []

    for j in jobs:
        title = clean_text(j.get("jobTitle"), max_len=180)
        loc = clean_text(j.get("jobGeo"), max_len=80)
        url = (j.get("url") or "").strip()
        if not title or not url or not _is_valid_for_italy(title, loc):
            continue

        offers.append({
            "id": f"jobicy_{j.get('id')}",
            "title": title,
            "organization": clean_text(j.get("companyName"), max_len=100) or "Azienda remota",
            "location": loc or "Remoto",
            "remote": True,
            "category": "Lavoro Remoto / Tech",
            "published_at": normalize_date(j.get("pubDate")) or today,
            "expires_at": "",
            "url": url,
            "source_name": "Jobicy",
            "source_type": "API",
            "summary": clean_text(j.get("jobExcerpt"), max_len=240),
        })

    return offers
