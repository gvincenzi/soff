import json
from .utils import clean_text, fetch_text, normalize_date, today_iso


def _extract_location(item: dict) -> str:
    sedi = item.get("sedi")
    if isinstance(sedi, list) and sedi:
        first = sedi[0]
        if isinstance(first, dict):
            parts = [first.get("comune") or first.get("provincia") or first.get("regione") or ""]
            return clean_text(", ".join(p for p in parts if p), max_len=80) or "Italia"
        return clean_text(str(first), max_len=80) or "Italia"
    return "Italia"


def _extract_org(item: dict) -> str:
    enti = item.get("entiRiferimento") or item.get("ente")
    if isinstance(enti, list) and enti:
        return clean_text(str(enti[0]), max_len=120)
    if isinstance(enti, str) and enti.strip():
        return clean_text(enti, max_len=120)
    return "Pubblica Amministrazione"


def collect_inpa(size: int = 50) -> list[dict]:
    url = f"https://portale.inpa.gov.it/concorsi-smart/api/concorso-public-area/search-better?page=0&size={size}"
    raw = fetch_text(
        url,
        method="POST",
        payload={},
        extra_headers={
            "Accept": "application/json",
            "Origin": "https://www.inpa.gov.it",
            "Referer": "https://www.inpa.gov.it/",
        },
    )
    data = json.loads(raw)
    items = data.get("content") or data.get("results") or []
    today = today_iso()
    offers = []

    for item in items:
        bando_id = str(item.get("id") or "").strip()
        if not bando_id:
            continue

        expires_at = normalize_date(item.get("dataScadenza"))
        if expires_at and expires_at < today:
            continue

        title = clean_text(item.get("titolo") or item.get("figuraRicercata") or item.get("descrizioneBreve"), max_len=180)
        if not title:
            continue

        offers.append({
            "id": f"inpa_{bando_id}",
            "title": title,
            "organization": _extract_org(item),
            "location": _extract_location(item),
            "remote": False,
            "category": "Pubblica Amministrazione",
            "published_at": normalize_date(item.get("dataPubblicazione")) or today,
            "expires_at": expires_at,
            "url": f"https://www.inpa.gov.it/bandi-e-avvisi/dettaglio-bando-avviso/?concorso_id={bando_id}",
            "source_name": "inPA",
            "source_type": "API",
            "summary": clean_text(item.get("descrizioneBreve") or item.get("figuraRicercata") or "", max_len=240),
        })

    return offers
