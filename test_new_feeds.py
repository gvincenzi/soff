import ssl
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET


HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; SOFF-Feed-Test/0.1; +https://github.com/gvincenzi/soff)"
}


def fetch_text(url: str) -> tuple[int, str]:
    req = urllib.request.Request(url, headers=HEADERS)
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(req, timeout=15, context=ctx) as resp:
        return resp.status, resp.read().decode("utf-8", errors="replace")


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
        t = entry.find("atom:title", ns) or entry.find("title")
        l = entry.find("atom:link", ns) or entry.find("link")
        d = (
            entry.find("atom:updated", ns)
            or entry.find("atom:published", ns)
            or entry.find("updated")
            or entry.find("published")
        )
        entries.append({
            "title": (t.text or "").strip() if t is not None and t.text else "",
            "link": l.attrib.get("href", "").strip() if l is not None else "",
            "date": (d.text or "").strip() if d is not None and d.text else "",
        })
    return entries


CANDIDATE_FEEDS = [
    # Formazione, Giovani & Europa
    ("Portale dei Giovani (generale)", "https://www.portaledeigiovani.it/rss.xml"),
    ("Portale dei Giovani (lavoro)", "https://www.portaledeigiovani.it/canali/lavoro/rss.xml"),
    ("Scambieuropei (tutti)", "https://www.scambieuropei.info/feed/"),

    # Terzo settore / Cooperazione / Sociale
    ("InfoCooperazione (lavoro/bandi)", "https://www.infocooperazione.it/feed/"),
    ("Lavoro Sociale / NonProfit (Vita)", "https://www.vita.it/feed/"),

    # Lavoro remoto / Tech
    ("We Work Remotely (tutti)", "https://weworkremotely.com/remote-jobs.rss"),

    # Regioni / PA / Ricerca
    ("LavoroPerTe Emilia-Romagna", "https://lavoroperte.regione.emilia-romagna.it/MyPortal/RssVacancy"),
    ("ClicLavoro Veneto", "https://www.cliclavoroveneto.it/rss"),
    ("EURAXESS Jobs", "https://euraxess.ec.europa.eu/jobs/rss.xml"),
]


if __name__ == "__main__":
    print("=== CENSIMENTO NUOVI FEED RSS ===\n")
    for name, url in CANDIDATE_FEEDS:
        try:
            status, body = fetch_text(url)
            items = parse_rss_or_atom(body)
            sample = ""
            if items:
                sample = f" | Ultimo: '{items[0]['title'][:60]}' ({items[0]['date'][:22]})"
            print(f"[OK] {name}: HTTP {status}, {len(items)} elementi{sample}")
        except urllib.error.HTTPError as e:
            print(f"[KO] {name}: HTTP {e.code}")
        except ET.ParseError:
            print(f"[KO] {name}: Risposta ricevuta ma non è XML/RSS valido")
        except Exception as e:
            print(f"[KO] {name}: {type(e).__name__} - {str(e)[:80]}")
