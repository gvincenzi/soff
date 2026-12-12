import json
import urllib.parse
import urllib.request


def fetch_json(url: str) -> dict:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "SOFF-Civic-Test/0.1 (Open Data exploration)"}
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def test_datigov_ckan(query: str, rows: int = 6):
    print(f"\n================ dati.gov.it: {query.upper()} ================")
    params = urllib.parse.urlencode({
        "q": query,
        "rows": rows,
        "sort": "metadata_modified desc"
    })
    url = f"https://www.dati.gov.it/opendata/api/3/action/package_search?{params}"

    try:
        data = fetch_json(url)
        if not data.get("success"):
            print("Risposta non riuscita:", data)
            return

        results = data["result"]["results"]
        print(f"Trovati {data['result']['count']} dataset (mostro i {len(results)} più recenti):\n")

        for item in results:
            title = item.get("title", "Senza titolo")
            org = (item.get("organization") or {}).get("title", "Ente non indicato")
            modified = item.get("metadata_modified", "")[:10]
            license_id = item.get("license_title") or item.get("license_id") or "N/D"
            print(f"- {title}")
            print(f"  Ente: {org} | Aggiornato: {modified} | Licenza: {license_id}")

            for res in item.get("resources", [])[:3]:
                fmt = (res.get("format") or "N/D").upper()
                res_url = res.get("url", "")
                if fmt in {"CSV", "JSON", "XML", "RSS", "API"} or "api" in res_url.lower():
                    print(f"    [{fmt}] {res_url}")
    except Exception as e:
        print(f"Errore dati.gov.it: {e}")


def is_italy_or_eu_remote(location_text: str) -> bool:
    text = (location_text or "").lower()
    keywords = ["italy", "italia", "europe", "emea", "worldwide", "anywhere"]
    return any(k in text for k in keywords)


def test_remotive():
    print("\n================ REMOTIVE (API aperta) ================")
    url = "https://remotive.com/api/remote-jobs?limit=50"
    try:
        data = fetch_json(url)
        jobs = data.get("jobs", [])
        relevant = [j for j in jobs if is_italy_or_eu_remote(j.get("candidate_required_location", ""))]
        print(f"Ricevute {len(jobs)} offerte | Pertinenti Italia/EU/Worldwide: {len(relevant)}")
        for j in relevant[:5]:
            print(f"- {j.get('title')} | {j.get('company_name')} | {j.get('candidate_required_location')} ({str(j.get('publication_date', ''))[:10]})")
    except Exception as e:
        print(f"Errore Remotive: {e}")


def test_arbeitnow():
    print("\n================ ARBEITNOW (API aperta) ================")
    url = "https://www.arbeitnow.com/api/job-board-api"
    try:
        data = fetch_json(url)
        jobs = data.get("data", [])
        relevant = [j for j in jobs if j.get("remote") or is_italy_or_eu_remote(j.get("location", ""))]
        print(f"Ricevute {len(jobs)} offerte | Remote o Italia/EU: {len(relevant)}")
        for j in relevant[:5]:
            print(f"- {j.get('title')} | {j.get('company_name')} | {j.get('location')} (remote={j.get('remote')})")
    except Exception as e:
        print(f"Errore Arbeitnow: {e}")


def test_jobicy():
    print("\n================ JOBICY (API aperta) ================")
    url = "https://jobicy.com/api/v2/remote-jobs?count=50"
    try:
        data = fetch_json(url)
        jobs = data.get("jobs", [])
        relevant = [j for j in jobs if is_italy_or_eu_remote(j.get("jobGeo", ""))]
        print(f"Ricevute {len(jobs)} offerte | Pertinenti Italia/EU/Worldwide: {len(relevant)}")
        for j in relevant[:5]:
            print(f"- {j.get('jobTitle')} | {j.get('companyName')} | {j.get('jobGeo')} ({str(j.get('pubDate', ''))[:10]})")
    except Exception as e:
        print(f"Errore Jobicy: {e}")


if __name__ == "__main__":
    for q in ["offerte lavoro", "concorsi pubblici", "tirocini", "borse di studio"]:
        test_datigov_ckan(q, rows=5)

    test_remotive()
    test_arbeitnow()
    test_jobicy()
