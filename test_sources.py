import json
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET


HEADERS = {
    "User-Agent": "SOFF-Civic-Test/0.1 (Open Data & RSS exploration)"
}


def fetch_text(url: str, method: str = "GET", payload: dict | None = None, extra_headers: dict | None = None) -> tuple[int, str]:
    headers = dict(HEADERS)
    if extra_headers:
        headers.update(extra_headers)

    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.status, resp.read().decode("utf-8", errors="replace")


def test_inpa():
    print("\n================ inPA (verifica endpoint ricerca) ================")
    url = "https://portale.inpa.gov.it/concorsi-open/api/bando/search"
    payload = {"page": 0, "size": 5}

    try:
        status, body = fetch_text(
            url,
            method="POST",
            payload=payload,
            extra_headers={"Accept": "application/json"}
        )
        print(f"HTTP {status} ricevuto.")
        data = json.loads(body)
        items = data.get("content") or data.get("results") or []
        print(f"Elementi trovati nella pagina: {len(items)} (totale: {data.get('totalElements', 'N/D')})")
        for item in items[:5]:
            titolo = item.get("titolo") or item.get("descrizione") or "Senza titolo"
            ente = item.get("ente") or item.get("nomeEnte") or "Ente N/D"
            scadenza = str(item.get("dataScadenza") or "")[:10]
            print(f"- {titolo[:90]} | {ente} (scad: {scadenza})")
    except urllib.error.HTTPError as e:
        snippet = e.read().decode("utf-8", errors="replace")[:200].replace("\n", " ")
        print(f"Errore HTTP {e.code} da inPA: {snippet}")
    except Exception as e:
        print(f"Errore connessione inPA: {e}")


def is_valid_for_italy(title: str, location_text: str) -> bool:
    loc = (location_text or "").lower()
    ttl = (title or "").lower()

    allowed_geo = ["italy", "italia", "europe", "emea", "worldwide", "anywhere"]
    if not any(k in loc for k in allowed_geo):
        return False

    # Esclude offerte etichettate Europe/EMEA ma vincolate ad altri paesi nel titolo o nella location
    excluded_markers = [
        "usa only", "us only", "uk only", "united kingdom", "germany", "deutschland",
        "switzerland", "france", "spain", "netherlands", "poland", "nordics",
        "latam", "canada", "australia", "(m/w/d)", "(m/f/d)"
    ]
    combined = f"{loc} {ttl}"
    if any(ex in combined for ex in excluded_markers) and "italy" not in combined and "italia" not in combined:
        return False

    return True


def test_remotive():
    print("\n================ REMOTIVE (filtro stretto Italia/EU/Worldwide) ================")
    try:
        _, body = fetch_text("https://remotive.com/api/remote-jobs?limit=50")
        jobs = json.loads(body).get("jobs", [])
        relevant = [
            j for j in jobs
            if is_valid_for_italy(j.get("title", ""), j.get("candidate_required_location", ""))
        ]
        print(f"Ricevute {len(jobs)} offerte | Valide per Italia: {len(relevant)}")
        for j in relevant[:5]:
            print(f"- {j.get('title')} | {j.get('company_name')} | {j.get('candidate_required_location')}")
    except Exception as e:
        print(f"Errore Remotive: {e}")


def test_jobicy():
    print("\n================ JOBICY (filtro stretto Italia/EU/Worldwide) ================")
    try:
        _, body = fetch_text("https://jobicy.com/api/v2/remote-jobs?count=50")
        jobs = json.loads(body).get("jobs", [])
        relevant = [
            j for j in jobs
            if is_valid_for_italy(j.get("jobTitle", ""), j.get("jobGeo", ""))
        ]
        print(f"Ricevute {len(jobs)} offerte | Valide per Italia: {len(relevant)}")
        for j in relevant[:5]:
            print(f"- {j.get('jobTitle')} | {j.get('companyName')} | {j.get('jobGeo')}")
    except Exception as e:
        print(f"Errore Jobicy: {e}")


def parse_rss_or_atom(xml_text: str) -> list[dict]:
    root = ET.fromstring(xml_text)
    entries = []

    # Caso 1: RSS 2.0 (<channel><item>...)
    items = root.findall(".//item")
    if items:
        for item in items:
            entries.append({
                "title": (item.findtext("title") or "").strip(),
                "link": (item.findtext("link") or "").strip(),
                "date": (item.findtext("pubDate") or "").strip(),
            })
        return entries

    # Caso 2: Atom (<entry>...)
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    atom_entries = root.findall(".//atom:entry", ns) or root.findall(".//entry")
    for entry in atom_entries:
        title_el = entry.find("atom:title", ns) or entry.find("title")
        link_el = entry.find("atom:link", ns) or entry.find("link")
        date_el = (
            entry.find("atom:updated", ns)
            or entry.find("atom:published", ns)
            or entry.find("updated")
            or entry.find("published")
        )
        entries.append({
            "title": (title_el.text or "").strip() if title_el is not None and title_el.text else "",
            "link": link_el.attrib.get("href", "").strip() if link_el is not None else "",
            "date": (date_el.text or "").strip() if date_el is not None and date_el.text else "",
        })
    return entries


def test_rss_feeds():
    print("\n================ TEST LETTORE RSS / ATOM ================")
    # Aggiungi qui eventuali feed RSS storici di SoffBlog o nuovi portali italiani da verificare
    rss_feeds = [
        ("Gazzetta Ufficiale - Concorsi (verifica storica)", "https://www.gazzettaufficiale.it/rss/S4"),
    ]

    for name, url in rss_feeds:
        print(f"\n--- {name} ---")
        try:
            status, xml_body = fetch_text(url)
            items = parse_rss_or_atom(xml_body)
            print(f"HTTP {status} | Trovati {len(items)} elementi")
            for it in items[:5]:
                print(f"- {it['title'][:90]} ({it['date'][:16]})")
        except Exception as e:
            print(f"Errore lettura feed {url}: {e}")


if __name__ == "__main__":
    test_inpa()
    test_remotive()
    test_jobicy()
    test_rss_feeds()
