import json
import ssl
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET


HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; SOFF-Civic-Test/0.1; +https://github.com/gvincenzi/soff)"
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
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(req, timeout=15, context=ctx) as resp:
        return resp.status, resp.read().decode("utf-8", errors="replace")


def test_inpa():
    print("\n================ inPA (endpoint reale) ================")
    url = "https://portale.inpa.gov.it/concorsi-smart/api/concorso-public-area/search-better?page=0&size=10"
    payload = {}

    try:
        status, body = fetch_text(
            url,
            method="POST",
            payload=payload,
            extra_headers={
                "Accept": "application/json",
                "Origin": "https://www.inpa.gov.it",
                "Referer": "https://www.inpa.gov.it/"
            }
        )
        print(f"HTTP {status} ricevuto!")
        data = json.loads(body)
        items = data.get("content") or data.get("results") or []
        print(f"Elementi nella pagina: {len(items)} | Totale bandi: {data.get('totalElements', 'N/D')}")

        if items:
            print(f"Chiavi disponibili nel JSON: {list(items[0].keys())}\n")
            for item in items[:5]:
                titolo = item.get("titolo") or item.get("descrizioneBreve") or item.get("codice") or "Senza titolo"
                enti = item.get("entiRiferimento") or item.get("ente") or "N/D"
                scad = str(item.get("dataScadenza") or "")[:10]
                print(f"- {str(titolo)[:95]}")
                print(f"  Ente: {enti} | Scadenza: {scad} | ID: {item.get('id', 'N/D')}")
    except urllib.error.HTTPError as e:
        snippet = e.read().decode("utf-8", errors="replace")[:300].replace("\n", " ")
        print(f"Errore HTTP {e.code} da inPA: {snippet}")
    except Exception as e:
        print(f"Errore connessione inPA: {e}")


def parse_rss_or_atom(xml_text: str) -> list[dict]:
    root = ET.fromstring(xml_text)
    entries = []

    items = root.findall(".//item")
    if items:
        for item in items:
            entries.append({
                "title": (item.findtext("title") or "").strip(),
                "link": (item.findtext("link") or "").strip(),
                "date": (item.findtext("pubDate") or "").strip(),
            })
        return entries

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


def test_historical_rss():
    print("\n================ TEST FEED RSS STORICI + GAZZETTA ================")
    feeds = [
        ("Gazzetta Ufficiale S4", "https://www.gazzettaufficiale.it/rss/S4"),
        ("LavoroPerTe Calabria", "https://lavoroperte.politicheattivecalabria.it/MyPortal/RssVacancy"),
        ("Monster Italia", "http://rss.jobsearch.monster.com/rssquery.ashx?rad_units=km&cy=it&pp=15&sort=rv.di.dt&geo=Calabria%2c2%2c0%2c0%2c1257&baseurl=offerte-lavoro.monster.it"),
        ("Corriere Lavoro", "https://lavoro.corriere.it/Annunci.aspx?XSLTTYpe=2&SedeID=/2568724/2568746/2568747/&btnCercaClicked=True&btnCercaClicked=True"),
        ("Repubblica MioJob", "https://www.repubblica.it/economia/miojob/rss/offerte/lavoro/cerca/offer_location_region-calabria"),
        ("Jobbydoo Blog", "https://www.jobbydoo.it/blog/feed"),
        ("LavoraConNoi Italia", "https://www.lavoraconnoi-italia.it/feed/"),
        ("CercoLavoro", "https://www.cercolavoro.com/rss/offerte+lavoro+rss.jsp?idsettore=&idprovincia=62&idfunzione=&qualifica=&cmd=CERCA"),
        ("Corriere del Lavoro", "https://www.corrieredellavoro.com/feed-rss-lavoro/offerte-di-lavoro.asp?p=CS"),
        ("JobAnnunci", "http://www.jobannunci.com/rss/OfferteLavoro.php"),
        ("E-Recruitment", "http://www.e-recruitment.it/rss/Ultimi.php"),
    ]

    for name, url in feeds:
        try:
            status, body = fetch_text(url)
            items = parse_rss_or_atom(body)
            first_info = ""
            if items:
                first_info = f" | Ultimo: '{items[0]['title'][:50]}' ({items[0]['date'][:20]})"
            print(f"[OK] {name}: HTTP {status}, {len(items)} elementi{first_info}")
        except urllib.error.HTTPError as e:
            print(f"[KO] {name}: HTTP {e.code}")
        except ET.ParseError:
            print(f"[KO] {name}: Risposta ricevuta ma non è XML/RSS valido (probabile pagina HTML/redirect)")
        except Exception as e:
            print(f"[KO] {name}: {type(e).__name__} - {str(e)[:80]}")


if __name__ == "__main__":
    test_inpa()
    test_historical_rss()
