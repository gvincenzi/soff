const PAGE_SIZE = 30;

const qInput = document.getElementById('filter-q');
const catSelect = document.getElementById('filter-category');
const srcSelect = document.getElementById('filter-source');
const remoteCheck = document.getElementById('filter-remote');
const remoteFilterWrap = document.getElementById('remote-filter-wrap');
const chipsWrap = document.getElementById('source-chips');
const counterEl = document.getElementById('results-counter');
const updatedEl = document.getElementById('last-updated');
const listEl = document.getElementById('offers-list');
const loadMoreWrap = document.getElementById('load-more-wrap');
const loadMoreBtn = document.getElementById('load-more-btn');
const themeToggle = document.getElementById('theme-toggle');
const scrollTopBtn = document.getElementById('scroll-top');

const statTotalEl = document.getElementById('stat-total');
const statSourcesEl = document.getElementById('stat-sources');
const statRemoteEl = document.getElementById('stat-remote');

const tabOffersBtn = document.getElementById('tab-offers');
const tabNewsBtn = document.getElementById('tab-news');
const tabCountOffersEl = document.getElementById('tab-count-offers');
const tabCountNewsEl = document.getElementById('tab-count-news');

const breakingBar = document.getElementById('breaking-bar');
const breakingBadge = document.getElementById('breaking-badge');
const breakingItemBtn = document.getElementById('breaking-item-btn');
const breakingSourceEl = document.getElementById('breaking-source');
const breakingTitleEl = document.getElementById('breaking-title');
const breakingToNewsBtn = document.getElementById('breaking-to-news');
const breakingCloseBtn = document.getElementById('breaking-close');

let allOffers = [];
let allNews = [];
let filteredItems = [];
let activeTab = 'offers';
let visibleLimit = PAGE_SIZE;
let debounceTimer = null;
let activeItemId = null;
let activeItemType = null;
let breakingPool = [];
let breakingIdx = 0;
let breakingTimer = null;

function getItemShareUrl(type, id) {
  const url = new URL(window.location.pathname, window.location.origin);
  if (type === 'news') {
    url.searchParams.set('tab', 'news');
    url.searchParams.set('news', id);
  } else {
    url.searchParams.set('offer', id);
  }
  return url.toString();
}

function buildShareIconSvg() {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('width', '15');
  svg.setAttribute('height', '15');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('fill', 'none');
  svg.setAttribute('stroke', 'currentColor');
  svg.setAttribute('stroke-width', '2.2');
  svg.setAttribute('stroke-linecap', 'round');
  svg.setAttribute('stroke-linejoin', 'round');
  svg.setAttribute('aria-hidden', 'true');

  for (const [cx, cy, r] of [['18', '5', '3'], ['6', '12', '3'], ['18', '19', '3']]) {
    const c = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
    c.setAttribute('cx', cx);
    c.setAttribute('cy', cy);
    c.setAttribute('r', r);
    svg.appendChild(c);
  }
  for (const [x1, y1, x2, y2] of [['8.59', '13.51', '15.42', '17.49'], ['15.41', '6.51', '8.59', '10.49']]) {
    const l = document.createElementNS('http://www.w3.org/2000/svg', 'line');
    l.setAttribute('x1', x1);
    l.setAttribute('y1', y1);
    l.setAttribute('x2', x2);
    l.setAttribute('y2', y2);
    svg.appendChild(l);
  }
  return svg;
}

async function shareSingleItem(item, type, btnEl, labelEl) {
  const shareUrl = getItemShareUrl(type, item.id);
  const sub = type === 'news' ? (item.source_name || 'SOFF') : (item.organization || 'SOFF');
  const shareData = {
    title: item.title || 'Contenuto su SOFF',
    text: `${item.title} — ${sub}`,
    url: shareUrl,
  };

  if (navigator.share) {
    try {
      await navigator.share(shareData);
      return;
    } catch (err) {
      if (err.name === 'AbortError') return;
    }
  }

  try {
    await navigator.clipboard.writeText(shareUrl);
    const originalText = labelEl.textContent;
    labelEl.textContent = 'Link copiato!';
    btnEl.classList.add('is-copied');
    setTimeout(() => {
      labelEl.textContent = originalText;
      btnEl.classList.remove('is-copied');
    }, 1800);
  } catch {
    window.prompt('Copia questo link per condividere:', shareUrl);
  }
}

function createEl(tag, className, text) {
  const el = document.createElement(tag);
  if (className) el.className = className;
  if (text !== undefined) el.textContent = text;
  return el;
}

function isSafeHttpUrl(url) {
  try {
    const parsed = new URL(url);
    return parsed.protocol === 'http:' || parsed.protocol === 'https:';
  } catch {
    return false;
  }
}

function daysUntil(dateStr) {
  if (!dateStr) return null;
  const target = new Date(`${dateStr}T23:59:59`);
  if (Number.isNaN(target.getTime())) return null;
  return Math.ceil((target.getTime() - Date.now()) / (1000 * 60 * 60 * 24));
}

function isWithin24Hours(dateStr) {
  if (!dateStr) return false;
  const now = new Date();
  const todayStr = now.toISOString().slice(0, 10);
  const yesterday = new Date(now.getTime() - 86400000);
  const yesterdayStr = yesterday.toISOString().slice(0, 10);
  return dateStr >= yesterdayStr && dateStr <= todayStr;
}

function buildFlowArrowSvg() {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('width', '16');
  svg.setAttribute('height', '16');
  svg.setAttribute('viewBox', '0 0 20 20');
  svg.setAttribute('fill', 'none');
  svg.setAttribute('aria-hidden', 'true');

  const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
  path.setAttribute('d', 'M3 10H16M11 5L16.5 10L11 15');
  path.setAttribute('stroke', 'currentColor');
  path.setAttribute('stroke-width', '2.2');
  path.setAttribute('stroke-linecap', 'round');
  path.setAttribute('stroke-linejoin', 'round');
  svg.appendChild(path);
  return svg;
}

function renderOfferCard(offer) {
  const card = createEl('article', 'offer-card');

  if (offer.id) {
    card.tabIndex = 0;
    card.addEventListener('click', (e) => {
      if (e.target.closest('a, button')) return;
      openItemDrawer('offer', offer.id);
    });
    card.addEventListener('keydown', (e) => {
      if (e.target !== card) return;
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        openItemDrawer('offer', offer.id);
      }
    });
  }

  const badges = createEl('div', 'offer-badges');
  badges.appendChild(createEl('span', 'badge badge-source', offer.source_name || 'Fonte'));
  badges.appendChild(createEl('span', 'badge', offer.category || 'Altro'));
  if (offer.remote) {
    badges.appendChild(createEl('span', 'badge badge-remote', 'Remoto'));
  }

  const remainingDays = daysUntil(offer.expires_at);
  if (remainingDays !== null && remainingDays >= 0 && remainingDays <= 7) {
    const label = remainingDays === 0 ? 'Scade oggi' : `Scade tra ${remainingDays}g`;
    badges.appendChild(createEl('span', 'badge badge-urgent', label));
  }
  card.appendChild(badges);

  card.appendChild(createEl('h2', 'offer-title', offer.title || 'Senza titolo'));

  const meta = createEl('div', 'offer-meta');
  const orgSpan = createEl('span');
  orgSpan.appendChild(createEl('strong', '', 'Ente: '));
  orgSpan.appendChild(document.createTextNode(offer.organization || 'N/D'));
  meta.appendChild(orgSpan);

  const locSpan = createEl('span');
  locSpan.appendChild(createEl('strong', '', 'Luogo: '));
  locSpan.appendChild(document.createTextNode(offer.location || 'Italia'));
  meta.appendChild(locSpan);
  card.appendChild(meta);

  if (offer.summary) {
    card.appendChild(createEl('p', 'offer-summary', offer.summary));
  }

  const actions = createEl('div', 'offer-actions');
  let dateText = `Pubblicato: ${offer.published_at || 'N/D'}`;
  if (offer.expires_at) {
    dateText += ` · Scadenza: ${offer.expires_at}`;
  }
  actions.appendChild(createEl('div', 'offer-dates', dateText));

  const actionsGroup = createEl('div', 'offer-actions-group');
  if (offer.id) {
    const shareBtn = createEl('button', 'btn-share-card');
    shareBtn.type = 'button';
    shareBtn.setAttribute('aria-label', `Condividi ${offer.title || 'offerta'}`);
    shareBtn.appendChild(buildShareIconSvg());
    const shareLbl = createEl('span', '', 'Condividi');
    shareBtn.appendChild(shareLbl);
    shareBtn.addEventListener('click', () => shareSingleItem(offer, 'offer', shareBtn, shareLbl));
    actionsGroup.appendChild(shareBtn);
  }

  if (isSafeHttpUrl(offer.url)) {
    const link = createEl('a', 'btn-flow', "Vai all'annuncio originale");
    link.href = offer.url;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    link.appendChild(buildFlowArrowSvg());
    actionsGroup.appendChild(link);
  }

  actions.appendChild(actionsGroup);
  card.appendChild(actions);
  return card;
}

function renderNewsCard(article) {
  const card = createEl('article', 'offer-card');

  if (article.id) {
    card.tabIndex = 0;
    card.addEventListener('click', (e) => {
      if (e.target.closest('a, button')) return;
      openItemDrawer('news', article.id);
    });
    card.addEventListener('keydown', (e) => {
      if (e.target !== card) return;
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        openItemDrawer('news', article.id);
      }
    });
  }

  const badges = createEl('div', 'offer-badges');
  badges.appendChild(createEl('span', 'badge badge-source', article.source_name || 'Fonte'));
  badges.appendChild(createEl('span', 'badge', article.category || 'Notizie'));
  if (isWithin24Hours(article.published_at)) {
    badges.appendChild(createEl('span', 'badge badge-urgent', 'Ultime 24 ore'));
  }
  card.appendChild(badges);

  card.appendChild(createEl('h2', 'offer-title', article.title || 'Senza titolo'));

  if (article.summary) {
    card.appendChild(createEl('p', 'offer-summary', article.summary));
  }

  const actions = createEl('div', 'offer-actions');
  actions.appendChild(createEl('div', 'offer-dates', `Pubblicato: ${article.published_at || 'N/D'}`));

  const actionsGroup = createEl('div', 'offer-actions-group');
  if (article.id) {
    const shareBtn = createEl('button', 'btn-share-card');
    shareBtn.type = 'button';
    shareBtn.setAttribute('aria-label', `Condividi ${article.title || 'notizia'}`);
    shareBtn.appendChild(buildShareIconSvg());
    const shareLbl = createEl('span', '', 'Condividi');
    shareBtn.appendChild(shareLbl);
    shareBtn.addEventListener('click', () => shareSingleItem(article, 'news', shareBtn, shareLbl));
    actionsGroup.appendChild(shareBtn);
  }

  if (isSafeHttpUrl(article.url)) {
    const link = createEl('a', 'btn-flow', "Leggi l'articolo");
    link.href = article.url;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    link.appendChild(buildFlowArrowSvg());
    actionsGroup.appendChild(link);
  }

  actions.appendChild(actionsGroup);
  card.appendChild(actions);
  return card;
}

function populateSelect(selectEl, defaultLabel, values) {
  selectEl.innerHTML = '';
  const def = document.createElement('option');
  def.value = '';
  def.textContent = defaultLabel;
  selectEl.appendChild(def);

  for (const val of values) {
    const opt = document.createElement('option');
    opt.value = val;
    opt.textContent = val;
    selectEl.appendChild(opt);
  }
}

function renderSourceChips(sources) {
  chipsWrap.innerHTML = '';

  const allChip = createEl('button', 'chip is-active', 'Tutte le fonti');
  allChip.type = 'button';
  allChip.dataset.source = '';
  chipsWrap.appendChild(allChip);

  for (const src of sources) {
    const btn = createEl('button', 'chip', src);
    btn.type = 'button';
    btn.dataset.source = src;
    chipsWrap.appendChild(btn);
  }
}

chipsWrap.addEventListener('click', (e) => {
  const btn = e.target.closest('.chip');
  if (!btn) return;
  srcSelect.value = btn.dataset.source || '';
  applyFilters(true);
});

function syncActiveChip() {
  const current = srcSelect.value;
  for (const chip of chipsWrap.querySelectorAll('.chip')) {
    chip.classList.toggle('is-active', (chip.dataset.source || '') === current);
  }
}

function refreshFilterControls() {
  const dataset = activeTab === 'news' ? allNews : allOffers;
  const categories = [...new Set(dataset.map((o) => o.category).filter(Boolean))].sort();
  const sources = [...new Set(dataset.map((o) => o.source_name).filter(Boolean))].sort();

  populateSelect(catSelect, 'Tutte le categorie', categories);
  populateSelect(srcSelect, 'Tutte le fonti', sources);
  renderSourceChips(sources);

  remoteFilterWrap.hidden = activeTab === 'news';
  document.querySelector('.filters-panel').classList.toggle('is-news-mode', activeTab === 'news');
  if (activeTab === 'news') {
    remoteCheck.checked = false;
  }
}

function setActiveTab(nextTab, resetFilters = true) {
  activeTab = nextTab === 'news' ? 'news' : 'offers';

  tabOffersBtn.classList.toggle('is-active', activeTab === 'offers');
  tabOffersBtn.setAttribute('aria-selected', String(activeTab === 'offers'));
  tabNewsBtn.classList.toggle('is-active', activeTab === 'news');
  tabNewsBtn.setAttribute('aria-selected', String(activeTab === 'news'));

  if (resetFilters) {
    qInput.value = '';
    remoteCheck.checked = false;
  }
  refreshFilterControls();
  applyFilters(true);
}

function syncUrlParams() {
  const params = new URLSearchParams();
  if (activeTab === 'news') params.set('tab', 'news');
  if (qInput.value.trim()) params.set('q', qInput.value.trim());
  if (catSelect.value) params.set('category', catSelect.value);
  if (srcSelect.value) params.set('source', srcSelect.value);
  if (activeTab === 'offers' && remoteCheck.checked) params.set('remote', '1');
  if (activeItemId) {
    params.set(activeItemType === 'news' ? 'news' : 'offer', activeItemId);
  }

  const query = params.toString();
  const nextUrl = query ? `${window.location.pathname}?${query}` : window.location.pathname;
  window.history.replaceState(null, '', nextUrl);
}

function restoreUrlParams() {
  const params = new URLSearchParams(window.location.search);
  const tabParam = params.get('tab');
  const newsParam = params.get('news');
  if (tabParam === 'news' || newsParam) {
    activeTab = 'news';
    tabOffersBtn.classList.remove('is-active');
    tabOffersBtn.setAttribute('aria-selected', 'false');
    tabNewsBtn.classList.add('is-active');
    tabNewsBtn.setAttribute('aria-selected', 'true');
  }

  refreshFilterControls();

  if (params.get('q')) qInput.value = params.get('q');
  if (params.get('category')) catSelect.value = params.get('category');
  if (params.get('source')) srcSelect.value = params.get('source');
  if (activeTab === 'offers' && params.get('remote') === '1') remoteCheck.checked = true;
}

function renderList() {
  listEl.innerHTML = '';
  const totalInTab = activeTab === 'news' ? allNews.length : allOffers.length;
  const noun = activeTab === 'news' ? 'notizie' : 'offerte';
  const slice = filteredItems.slice(0, visibleLimit);
  counterEl.textContent = `Trovate ${filteredItems.length} ${noun} (visualizzate ${slice.length} di ${totalInTab})`;

  if (filteredItems.length === 0) {
    loadMoreWrap.hidden = true;
    const empty = createEl('div', 'empty-state');
    empty.appendChild(createEl('p', '', `Nessun risultato corrisponde ai filtri selezionati.`));
    const resetBtn = createEl('button', 'btn-outline', 'Azzera filtri');
    resetBtn.type = 'button';
    resetBtn.addEventListener('click', () => {
      qInput.value = '';
      catSelect.value = '';
      srcSelect.value = '';
      remoteCheck.checked = false;
      applyFilters(true);
    });
    empty.appendChild(resetBtn);
    listEl.appendChild(empty);
    return;
  }

  const fragment = document.createDocumentFragment();
  for (const item of slice) {
    fragment.appendChild(activeTab === 'news' ? renderNewsCard(item) : renderOfferCard(item));
  }
  listEl.appendChild(fragment);

  const remaining = filteredItems.length - slice.length;
  loadMoreWrap.hidden = remaining <= 0;
  if (remaining > 0) {
    loadMoreBtn.textContent = `Mostra altre ${noun} (${remaining} rimanenti)`;
  }
}

function applyFilters(resetLimit = true) {
  if (resetLimit) visibleLimit = PAGE_SIZE;

  const q = qInput.value.trim().toLowerCase();
  const cat = catSelect.value;
  const src = srcSelect.value;
  const onlyRemote = activeTab === 'offers' && remoteCheck.checked;
  const dataset = activeTab === 'news' ? allNews : allOffers;

  filteredItems = dataset.filter((item) => {
    if (q && !item._searchBlob.includes(q)) return false;
    if (cat && item.category !== cat) return false;
    if (src && item.source_name !== src) return false;
    if (onlyRemote && !item.remote) return false;
    return true;
  });

  syncActiveChip();
  syncUrlParams();
  renderList();
}

/* ---------------- Breaking News Bar ---------------- */
function updateBreakingDisplay() {
  if (breakingPool.length === 0) return;
  const item = breakingPool[breakingIdx % breakingPool.length];
  breakingSourceEl.textContent = `${item.source_name}:`;
  breakingTitleEl.textContent = item.title || '';
  breakingItemBtn.onclick = () => openItemDrawer('news', item.id);
}

function initBreakingBar() {
  if (sessionStorage.getItem('soff-breaking-closed') === '1' || allNews.length === 0) {
    return;
  }

  const fresh24h = allNews.filter((n) => isWithin24Hours(n.published_at));
  if (fresh24h.length > 0) {
    breakingPool = fresh24h.slice(0, 8);
    breakingBadge.textContent = 'Ultime 24 ore';
  } else {
    breakingPool = allNews.slice(0, 5);
    breakingBadge.textContent = 'Dal lavoro';
  }

  breakingIdx = 0;
  updateBreakingDisplay();
  breakingBar.hidden = false;
  document.body.classList.add('has-breaking-bar');

  if (breakingPool.length > 1) {
    breakingTimer = setInterval(() => {
      breakingIdx = (breakingIdx + 1) % breakingPool.length;
      updateBreakingDisplay();
    }, 6000);
  }
}

if (breakingCloseBtn) {
  breakingCloseBtn.addEventListener('click', () => {
    breakingBar.hidden = true;
    document.body.classList.remove('has-breaking-bar');
    sessionStorage.setItem('soff-breaking-closed', '1');
    if (breakingTimer) clearInterval(breakingTimer);
  });
}

if (breakingToNewsBtn) {
  breakingToNewsBtn.addEventListener('click', () => {
    setActiveTab('news', true);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  });
}

async function init() {
  try {
    const [offersResp, newsResp] = await Promise.all([
      fetch('./data/offers.json'),
      fetch('./data/news.json').catch(() => null),
    ]);

    if (!offersResp.ok) throw new Error(`HTTP ${offersResp.status}`);
    const offersPayload = await offersResp.json();

    allOffers = (offersPayload.offers || []).map((o) => ({
      ...o,
      _searchBlob: `${o.title || ''} ${o.organization || ''} ${o.location || ''} ${o.summary || ''}`.toLowerCase(),
    }));

    if (newsResp && newsResp.ok) {
      const newsPayload = await newsResp.json();
      allNews = (newsPayload.news || []).map((n) => ({
        ...n,
        _searchBlob: `${n.title || ''} ${n.source_name || ''} ${n.category || ''} ${n.summary || ''}`.toLowerCase(),
      }));
    }

    const generatedAt = (offersPayload.generated_at || '').replace('T', ' ').replace('Z', ' UTC');
    if (generatedAt) {
      updatedEl.textContent = `Aggiornato: ${generatedAt}`;
    }

    const offerSources = [...new Set(allOffers.map((o) => o.source_name).filter(Boolean))];
    const remoteCount = allOffers.filter((o) => o.remote).length;

    statTotalEl.textContent = String(allOffers.length);
    statSourcesEl.textContent = String(offerSources.length);
    statRemoteEl.textContent = String(remoteCount);

    tabCountOffersEl.textContent = String(allOffers.length);
    tabCountNewsEl.textContent = String(allNews.length);

    restoreUrlParams();
    applyFilters(true);
    initBreakingBar();

    const params = new URLSearchParams(window.location.search);
    const initialOfferId = params.get('offer');
    const initialNewsId = params.get('news');
    if (initialNewsId) {
      openItemDrawer('news', initialNewsId);
    } else if (initialOfferId) {
      openItemDrawer('offer', initialOfferId);
    }
  } catch (err) {
    counterEl.textContent = 'Errore nel caricamento';
    listEl.innerHTML = '';
    const errBox = createEl('div', 'empty-state');
    errBox.appendChild(createEl('p', '', 'Impossibile caricare il dataset in questo momento.'));
    listEl.appendChild(errBox);
    console.error(err);
  }
}

/* Tema Chiaro / Scuro */
themeToggle.addEventListener('click', () => {
  const current = document.documentElement.getAttribute('data-theme');
  const next = current === 'dark' ? 'light' : 'dark';
  document.documentElement.setAttribute('data-theme', next);
  localStorage.setItem('soff-theme', next);
});

/* Pulsante Torna su */
window.addEventListener('scroll', () => {
  scrollTopBtn.hidden = window.scrollY < 400;
}, { passive: true });

scrollTopBtn.addEventListener('click', () => {
  window.scrollTo({ top: 0, behavior: 'smooth' });
});

tabOffersBtn.addEventListener('click', () => {
  if (activeTab !== 'offers') setActiveTab('offers', true);
});
tabNewsBtn.addEventListener('click', () => {
  if (activeTab !== 'news') setActiveTab('news', true);
});

qInput.addEventListener('input', () => {
  clearTimeout(debounceTimer);
  debounceTimer = setTimeout(() => applyFilters(true), 120);
});
catSelect.addEventListener('change', () => applyFilters(true));
srcSelect.addEventListener('change', () => applyFilters(true));
remoteCheck.addEventListener('change', () => applyFilters(true));
loadMoreBtn.addEventListener('click', () => {
  visibleLimit += PAGE_SIZE;
  renderList();
});

init();

/* ---------------- Drawer informativo ---------------- */
const drawerEl = document.getElementById('info-drawer');
const drawerBackdrop = document.getElementById('drawer-backdrop');
const drawerTitle = document.getElementById('drawer-title');
const drawerBody = document.getElementById('drawer-body');
const drawerCloseBtn = document.getElementById('drawer-close');
let lastFocusedEl = null;

const SOURCE_DETAILS = {
  'inPA': 'Portale unico del reclutamento nella Pubblica Amministrazione italiana (concorsi, mobilità, incarichi).',
  'Gazzetta Ufficiale S4': 'Feed ufficiale dei concorsi ed esami pubblicati nella 4ª Serie Speciale.',
  'CercoLavoro': 'Aggregatore nazionale con offerte di lavoro e percorsi di alta formazione.',
  'Remotive': 'API aperta dedicata al lavoro da remoto accessibile dall’Italia o Worldwide.',
  'Jobicy': 'API aperta per posizioni remote internazionali filtrabili per Europa/Italia.',
  'LavoroPerTe Emilia-Romagna': 'Feed ufficiale delle offerte dei Centri per l’Impiego della Regione Emilia-Romagna.',
  'Scambieuropei': 'Opportunità di formazione, tirocini, volontariato europeo, concorsi e borse di studio.',
  'We Work Remotely': 'Offerte di lavoro da remoto aperte a candidati in Europa o Worldwide.',
  'IProgrammatori.it': 'Offerte di lavoro in ambito IT, sviluppo software e consulenza digitale in Italia.',
  'Emeis Italia': 'Posizioni aperte in ambito sanitario, socio-assistenziale e gestionale presso le strutture Emeis in Italia.',
  'RomaLavora': 'Annunci di lavoro nel territorio di Roma e provincia.',
  'ANSA Economia': 'Notizie economiche e sul mercato del lavoro italiano filtrate per pertinenza.',
  'Il Sole 24 Ore': 'Approfondimenti su lavoro, contratti e normativa economica.',
  'Ministero del Lavoro': 'Comunicati e notizie ufficiali del Ministero del Lavoro e delle Politiche Sociali.',
  'INPS News': 'Novità su previdenza, congedi, ammortizzatori sociali e bonus.',
  'INAIL News': 'Notizie su sicurezza sul lavoro, prevenzione e bandi per le imprese.',
  'ISTAT Lavoro': 'Dati statistici ufficiali su occupazione, retribuzioni e mercato del lavoro.',
  'Orizzonte Scuola': 'Notizie e bandi su concorsi docenti/ATA, abilitazioni e mondo scuola.',
  'Tecnica della Scuola': 'Aggiornamenti normativi e concorsuali su scuola, formazione e PNRR.',
  'InfoBandi CSVnet': 'Bandi, finanziamenti e opportunità per il Terzo Settore, il volontariato e i giovani in Italia ed Europa.',
};

function buildItemDrawerContent(item, type) {
  const wrap = createEl('div', 'drawer-section');

  const badges = createEl('div', 'drawer-offer-badges');
  badges.appendChild(createEl('span', 'badge badge-source', item.source_name || 'Fonte'));
  badges.appendChild(createEl('span', 'badge', item.category || 'Altro'));

  if (type === 'offer') {
    if (item.remote) {
      badges.appendChild(createEl('span', 'badge badge-remote', 'Remoto'));
    }
    const remainingDays = daysUntil(item.expires_at);
    if (remainingDays !== null && remainingDays >= 0 && remainingDays <= 7) {
      const label = remainingDays === 0 ? 'Scade oggi' : `Scade tra ${remainingDays}g`;
      badges.appendChild(createEl('span', 'badge badge-urgent', label));
    }
  } else if (isWithin24Hours(item.published_at)) {
    badges.appendChild(createEl('span', 'badge badge-urgent', 'Ultime 24 ore'));
  }
  wrap.appendChild(badges);

  wrap.appendChild(createEl('h3', '', item.title || 'Senza titolo'));

  const meta = createEl('div', 'drawer-offer-meta');
  if (type === 'offer') {
    const orgLine = createEl('div');
    orgLine.appendChild(createEl('strong', '', 'Ente: '));
    orgLine.appendChild(document.createTextNode(item.organization || 'N/D'));
    meta.appendChild(orgLine);

    const locLine = createEl('div');
    locLine.appendChild(createEl('strong', '', 'Luogo: '));
    locLine.appendChild(document.createTextNode(item.location || 'Italia'));
    meta.appendChild(locLine);
  } else {
    const srcLine = createEl('div');
    srcLine.appendChild(createEl('strong', '', 'Fonte: '));
    srcLine.appendChild(document.createTextNode(item.source_name || 'N/D'));
    meta.appendChild(srcLine);
  }

  const pubLine = createEl('div');
  pubLine.appendChild(createEl('strong', '', 'Pubblicato: '));
  pubLine.appendChild(document.createTextNode(item.published_at || 'N/D'));
  meta.appendChild(pubLine);

  if (type === 'offer' && item.expires_at) {
    const expLine = createEl('div');
    expLine.appendChild(createEl('strong', '', 'Scadenza: '));
    expLine.appendChild(document.createTextNode(item.expires_at));
    meta.appendChild(expLine);
  }
  wrap.appendChild(meta);

  if (item.summary) {
    wrap.appendChild(createEl('p', '', item.summary));
  }

  const actions = createEl('div', 'drawer-offer-actions');
  if (isSafeHttpUrl(item.url)) {
    const linkLabel = type === 'news' ? "Leggi l'articolo originale" : "Vai all'annuncio originale";
    const link = createEl('a', 'btn-flow', linkLabel);
    link.href = item.url;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    link.appendChild(buildFlowArrowSvg());
    actions.appendChild(link);
  }

  const shareBtn = createEl('button', 'btn-share-card');
  shareBtn.type = 'button';
  shareBtn.appendChild(buildShareIconSvg());
  const shareLbl = createEl('span', '', type === 'news' ? 'Condividi notizia' : 'Condividi offerta');
  shareBtn.appendChild(shareLbl);
  shareBtn.addEventListener('click', () => shareSingleItem(item, type, shareBtn, shareLbl));
  actions.appendChild(shareBtn);

  wrap.appendChild(actions);
  return wrap;
}

function openItemDrawer(type, itemId) {
  drawerEl.classList.add('is-offer');
  lastFocusedEl = document.activeElement;
  drawerBody.innerHTML = '';

  const dataset = type === 'news' ? allNews : allOffers;
  const item = dataset.find((o) => o.id === itemId);
  if (item) {
    activeItemId = item.id;
    activeItemType = type;
    syncUrlParams();
    drawerTitle.textContent = type === 'news' ? 'Dettaglio notizia' : 'Dettaglio offerta';
    drawerBody.appendChild(buildItemDrawerContent(item, type));
  } else {
    activeItemId = null;
    activeItemType = null;
    syncUrlParams();
    drawerTitle.textContent = 'Contenuto non disponibile';
    const wrap = createEl('div', 'drawer-section');
    wrap.appendChild(createEl('span', 'drawer-kicker', 'Archivio aggiornato'));
    wrap.appendChild(createEl('h3', '', 'Questo contenuto è scaduto o non è più attivo'));
    wrap.appendChild(
      createEl(
        'p',
        '',
        'Il link che hai aperto si riferisce a un contenuto che ha superato la data di validità o è stato rimosso dalla fonte originale.'
      )
    );
    const exploreBtn = createEl('button', 'btn-outline', 'Torna alla bacheca');
    exploreBtn.type = 'button';
    exploreBtn.addEventListener('click', closeDrawer);
    wrap.appendChild(exploreBtn);
    drawerBody.appendChild(wrap);

    setActiveDrawerBtn(null);
  }

  drawerBackdrop.hidden = false;
  drawerEl.hidden = false;
  document.body.style.overflow = 'hidden';

  requestAnimationFrame(() => {
    drawerBackdrop.classList.add('is-open');
    drawerEl.classList.add('is-open');
    drawerCloseBtn.focus();
  });
}

function buildSourcesDrawerContent() {
  const wrap = createEl('div', 'drawer-section');
  wrap.appendChild(createEl('span', 'drawer-kicker', 'Pipeline automatica'));
  wrap.appendChild(createEl('h3', '', 'Fonti attive oggi'));
  wrap.appendChild(
    createEl(
      'p',
      '',
      'Offerte e notizie sono raccolte due volte al giorno da GitHub Actions, ripulite dai duplicati e pubblicate senza alcun database.'
    )
  );

  const renderGroup = (title, dataset, typeLabel, targetTab) => {
    const h4 = createEl('h3', '', title);
    h4.style.marginTop = '12px';
    wrap.appendChild(h4);

    const counts = {};
    const types = {};
    for (const item of dataset) {
      const name = item.source_name || 'Altro';
      counts[name] = (counts[name] || 0) + 1;
      types[name] = item.source_type || typeLabel;
    }

    const list = createEl('div', 'drawer-links');
    const names = Object.keys(counts).sort();

    if (names.length === 0) {
      list.appendChild(createEl('p', 'drawer-note', 'Nessuna sorgente ancora caricata.'));
    } else {
      for (const name of names) {
        const item = createEl('div', 'source-item');
        const top = createEl('div', 'source-item-top');
        top.appendChild(createEl('span', 'source-item-name', `${name} · ${types[name]}`));
        top.appendChild(createEl('span', 'source-item-count', `${counts[name]} ${targetTab === 'news' ? 'notizie' : 'offerte'}`));
        item.appendChild(top);

        if (SOURCE_DETAILS[name]) {
          item.appendChild(createEl('p', 'source-item-desc', SOURCE_DETAILS[name]));
        }

        const filterBtn = createEl('button', 'source-filter-btn', 'Mostra in bacheca →');
        filterBtn.type = 'button';
        filterBtn.addEventListener('click', () => {
          setActiveTab(targetTab, true);
          srcSelect.value = name;
          applyFilters(true);
          closeDrawer();
        });
        item.appendChild(filterBtn);
        list.appendChild(item);
      }
    }
    wrap.appendChild(list);
  };

  renderGroup('Offerte, concorsi e formazione', allOffers, 'API/RSS', 'offers');
  renderGroup('Notizie sul mondo del lavoro', allNews, 'RSS', 'news');
  return wrap;
}

function setActiveDrawerBtn(type) {
  for (const btn of document.querySelectorAll('[data-drawer]')) {
    btn.classList.toggle('is-active', btn.dataset.drawer === type);
  }
}

function openDrawer(type) {
  drawerEl.classList.remove('is-offer');
  lastFocusedEl = document.activeElement;
  drawerBody.innerHTML = '';

  if (type === 'project') {
    drawerTitle.textContent = 'Il progetto SOFF';
    const tpl = document.getElementById('tpl-drawer-project');
    drawerBody.appendChild(tpl.content.cloneNode(true));
  } else if (type === 'license') {
    drawerTitle.textContent = 'Licenza & Open Source';
    const tpl = document.getElementById('tpl-drawer-license');
    drawerBody.appendChild(tpl.content.cloneNode(true));
  } else if (type === 'sources') {
    drawerTitle.textContent = 'Sorgenti aperte';
    drawerBody.appendChild(buildSourcesDrawerContent());
  } else if (type === 'tips') {
    drawerTitle.textContent = "Consigli per l'uso";
    const tpl = document.getElementById('tpl-drawer-tips');
    drawerBody.appendChild(tpl.content.cloneNode(true));
  }

  drawerBackdrop.hidden = false;
  drawerEl.hidden = false;
  document.body.style.overflow = 'hidden';

  requestAnimationFrame(() => {
    drawerBackdrop.classList.add('is-open');
    drawerEl.classList.add('is-open');
    drawerCloseBtn.focus();
  });

  setActiveDrawerBtn(type);
}

function closeDrawer() {
  if (activeItemId) {
    activeItemId = null;
    activeItemType = null;
    syncUrlParams();
  }
  drawerBackdrop.classList.remove('is-open');
  drawerEl.classList.remove('is-open');
  document.body.style.overflow = '';

  setActiveDrawerBtn(null);

  setTimeout(() => {
    drawerBackdrop.hidden = true;
    drawerEl.hidden = true;
    if (lastFocusedEl && typeof lastFocusedEl.focus === 'function') {
      lastFocusedEl.focus();
    }
  }, 260);
}

for (const btn of document.querySelectorAll('[data-drawer]')) {
  btn.addEventListener('click', () => openDrawer(btn.dataset.drawer));
}

drawerCloseBtn.addEventListener('click', closeDrawer);
drawerBackdrop.addEventListener('click', closeDrawer);
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape' && !drawerEl.hidden) {
    closeDrawer();
  }
});

/* ---------------- Menu Condividi ---------------- */
const shareTrigger = document.getElementById('share-trigger');
const sharePopover = document.getElementById('share-popover');
const shareCopyBtn = document.getElementById('share-copy');
const shareCopyLabel = document.getElementById('share-copy-label');
const shareX = document.getElementById('share-x');
const shareLinkedin = document.getElementById('share-linkedin');
const shareWhatsapp = document.getElementById('share-whatsapp');

function updateShareLinks() {
  const url = window.location.href;
  const text = 'SOFF · Sorgenti Open Formazione & Futuro — Bacheca civica di lavoro e formazione da fonti aperte';
  const encUrl = encodeURIComponent(url);
  const encText = encodeURIComponent(text);

  shareX.href = `https://twitter.com/intent/tweet?text=${encText}&url=${encUrl}`;
  shareLinkedin.href = `https://www.linkedin.com/sharing/share-offsite/?url=${encUrl}`;
  shareWhatsapp.href = `https://wa.me/?text=${encodeURIComponent(`${text} ${url}`)}`;
}

function closeShareMenu() {
  if (!sharePopover || sharePopover.hidden) return;
  sharePopover.hidden = true;
  shareTrigger.setAttribute('aria-expanded', 'false');
}

if (shareTrigger && sharePopover) {
  shareTrigger.addEventListener('click', (e) => {
    e.stopPropagation();
    const isOpen = !sharePopover.hidden;
    if (isOpen) {
      closeShareMenu();
    } else {
      updateShareLinks();
      sharePopover.hidden = false;
      shareTrigger.setAttribute('aria-expanded', 'true');
    }
  });

  shareCopyBtn.addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(window.location.href);
      shareCopyLabel.textContent = 'Link copiato!';
      shareCopyBtn.classList.add('is-copied');
      setTimeout(() => {
        shareCopyLabel.textContent = 'Copia il link';
        shareCopyBtn.classList.remove('is-copied');
        closeShareMenu();
      }, 1100);
    } catch {
      window.prompt('Copia questo link per condividere SOFF:', window.location.href);
    }
  });

  document.addEventListener('click', (e) => {
    if (!sharePopover.hidden && !e.target.closest('.share-wrap')) {
      closeShareMenu();
    }
  });

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      closeShareMenu();
    }
  });
}
