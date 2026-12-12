<p align="center">
  <img src="./site/icon-180.png" alt="Logo SOFF" width="96" height="96" />
</p>

# SOFF · Sorgenti Open Formazione & Futuro

> Bacheca civica di lavoro, concorsi e formazione da fonti aperte · Erede di **SoffBlog** (dal 17 maggio 2012).

Sito pubblico: **[https://gvincenzi.github.io/soff/](https://gvincenzi.github.io/soff/)**

---

## Il progetto

**SOFF** nasce nel 2026 per rinnovare l'esperienza quindicennale di *SoffBlog* (il cui primo articolo fu pubblicato il 17 maggio 2012) e dei relativi motori open source di aggregazione ([byoflow](https://github.com/gvincenzi/byoflow) e [gistflow](https://github.com/gvincenzi/gistflow)).

L'obiettivo è offrire ai cittadini un punto di accesso gratuito, senza pubblicità e senza tracciamento, per consultare offerte di lavoro, bandi della Pubblica Amministrazione e percorsi formativi raccolti da API pubbliche, Open Data e feed RSS.

## Architettura (senza database)

Il progetto è interamente statico e gira a costo zero su **GitHub Actions** e **GitHub Pages**:

```text
API pubbliche & RSS Italia
        ↓  (GitHub Actions schedulata 2 volte al giorno)
collector/collect.py (Python 3.12, zero dipendenze esterne)
        ↓
data/offers.json + data/feed.xml
        ↓
site/ (HTML + CSS + JS puro, senza build)
        ↓
GitHub Pages
```

### Struttura del repository

- `collector/` — Script Python modulare (`collect.py` e connettori in `sources/`) per raccolta, normalizzazione, filtro scadenze e deduplicazione.
- `data/` — Dataset generato automaticamente (`offers.json` e `feed.xml`).
- `site/` — Interfaccia web statica (`index.html`, `style.css`, `drawer.css`, `main.js`, `favicon.svg`) con tema Light/Dark, filtri istantanei e pannelli informativi.
- `.github/workflows/update-and-deploy.yml` — Workflow automatico di raccolta dati e pubblicazione su GitHub Pages.

## Sorgenti aggregate

- **inPA** (API) — Portale unico del reclutamento nella Pubblica Amministrazione.
- **Gazzetta Ufficiale S4** (RSS) — Concorsi ed esami.
- **CercoLavoro / JobAnnunci / E-Recruitment** (RSS) — Offerte di lavoro e alta formazione in Italia.
- **Remotive / Jobicy** (API) — Posizioni remote accessibili dall'Italia o Worldwide.

## Sviluppo in locale

Per avviare il sito in locale senza dipendenze esterne, copia i dati nella cartella `site/data/` (ignorata da Git) e avvia un server HTTP statico puntando a `site/`:

**PowerShell (Windows):**
```powershell
New-Item -ItemType Directory -Force -Path site\data | Out-Null
Copy-Item data\offers.json, data\feed.xml site\data\
php -S localhost:8080 -t site
```

**macOS / Linux:**
```bash
mkdir -p site/data && cp data/offers.json data/feed.xml site/data/
python3 -m http.server 8080 --directory site
```

Per aggiornare manualmente il dataset in locale:
```bash
python3 collector/collect.py
```

## Dati aperti

- Dataset JSON aggiornato: `https://gvincenzi.github.io/soff/data/offers.json`
- Feed RSS in uscita: `https://gvincenzi.github.io/soff/data/feed.xml`

*Nota: i singoli annunci restano soggetti ai termini e alle licenze delle rispettive fonti originali.*

## Autori

- **Giancarlo Vivone** ([LinkedIn](https://www.linkedin.com/in/giancarlo-vivone-36007432/)) — Esperto di sviluppo locale, RSI e finanza etica; già Responsabile del Servizio Orientamento e Fabbisogno Formativo (SOFF) della Provincia di Cosenza da cui nacque l'iniziativa originaria.
- **Giuseppe Vincenzi** ([Sito personale](https://gvincenzi.github.io)) — Ingegnere dell'automazione industriale e IT Process / Technical Architect. SOFF è inserito tra le soluzioni software del suo **[Hub Civic Tech](https://gvincenzi.github.io/civictech)**.

## Licenza

Il codice sorgente di questo repository è distribuito sotto **licenza MIT** — vedi il file [LICENSE](./LICENSE) per i dettagli.
```

---

### 3. Aggiornamento rapido nel drawer del sito (`site/index.html`)
Dentro `<template id="tpl-drawer-license">`, puoi aggiungere questo breve riferimento alla licenza MIT così è visibile anche dall'interfaccia web:

```html
    <div class="drawer-section">
      <span class="drawer-kicker">Codice &amp; Dati Aperti</span>
      <h3>Open Source · Licenza MIT</h3>
      <p>
        Il codice sorgente di SOFF (raccoglitore Python, workflow GitHub Actions e interfaccia web) è rilasciato sotto <strong>licenza MIT</strong> ed è liberamente riutilizzabile.
      </p>
      <div class="drawer-links">
        <a class="drawer-link-card" href="https://github.com/gvincenzi/soff/blob/master/LICENSE" target="_blank" rel="noopener">
          <strong>Licenza MIT su GitHub</strong>
          <span>Testo completo della licenza del software</span>
        </a>
        <a class="drawer-link-card" href="https://github.com/gvincenzi/soff" target="_blank" rel="noopener">
          <strong>Repository SOFF su GitHub</strong>
          <span>Codice sorgente, workflow e segnalazione nuove fonti</span>
        </a>
        <a class="drawer-link-card" href="https://github.com/gvincenzi/gistflow" target="_blank" rel="noopener">
          <strong>GistFlow (progetto storico)</strong>
          <span>L'evoluzione Java da cui nasce l'idea dei connettori modulari</span>
        </a>
      </div>
    </div>
```