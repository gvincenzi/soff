const PAGE_SIZE = 30;

const qInput = document.getElementById('filter-q');
const catSelect = document.getElementById('filter-category');
const srcSelect = document.getElementById('filter-source');
const remoteCheck = document.getElementById('filter-remote');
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

let allOffers = [];
let filteredOffers = [];
let visibleLimit = PAGE_SIZE;
let debounceTimer = null;
let activeOfferId = null;

function getOfferShareUrl(offerId) {
  const url = new URL(window.location.pathname, window.location.origin);
  url.searchParams.set('offer', offerId);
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

  const circles = [
    ['18', '5', '3'],
    ['6', '12', '3'],
    ['18', '19', '3'],
  ];
  for (const [cx, cy, r] of circles) {
    const c = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
    c.setAttribute('cx', cx);
    c.setAttribute('cy', cy);
    c.setAttribute('r', r);
    svg.appendChild(c);
  }
  const lines = [
    ['8.59', '13.51', '15.42', '17.49'],
    ['15.41', '6.51', '8.59', '10.49'],
  ];
  for (const [x1, y1, x2, y2] of lines) {
    const l = document.createElementNS('http://www.w3.org/2000/svg', 'line');
    l.setAttribute('x1', x1);
    l.setAttribute('y1', y1);
    l.setAttribute('x2', x2);
    l.setAttribute('y2', y2);
    svg.appendChild(l);
  }
  return svg;
}

async function shareSingleOffer(offer, btnEl, labelEl) {
  const shareUrl = getOfferShareUrl(offer.id);
  const shareData = {
    title: offer.title || 'Offerta su SOFF',
    text: `${offer.title} — ${offer.organization || 'SOFF'}`,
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
    window.prompt('Copia questo link per condividere l’offerta:', shareUrl);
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
  const diffMs = target.getTime() - Date.now();
  return Math.ceil(diffMs / (1000 * 60 * 60 * 24));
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

function renderCard(offer) {
  const card = createEl('article', 'offer-card');

  if (offer.id) {
    card.tabIndex = 0;
    card.addEventListener('click', (e) => {
      if (e.target.closest('a, button')) return;
      openOfferDrawer(offer.id);
    });
    card.addEventListener('keydown', (e) => {
      if (e.target !== card) return;
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        openOfferDrawer(offer.id);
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
    shareBtn.addEventListener('click', () => shareSingleOffer(offer, shareBtn, shareLbl));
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

function populateSelect(selectEl, values) {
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

  chipsWrap.addEventListener('click', (e) => {
    const btn = e.target.closest('.chip');
    if (!btn) return;
    srcSelect.value = btn.dataset.source || '';
    applyFilters(true);
  });
}

function syncActiveChip() {
  const current = srcSelect.value;
  for (const chip of chipsWrap.querySelectorAll('.chip')) {
    chip.classList.toggle('is-active', (chip.dataset.source || '') === current);
  }
}

function syncUrlParams() {
  const params = new URLSearchParams();
  if (qInput.value.trim()) params.set('q', qInput.value.trim());
  if (catSelect.value) params.set('category', catSelect.value);
  if (srcSelect.value) params.set('source', srcSelect.value);
  if (remoteCheck.checked) params.set('remote', '1');
  if (activeOfferId) params.set('offer', activeOfferId);

  const query = params.toString();
  const nextUrl = query ? `${window.location.pathname}?${query}` : window.location.pathname;
  window.history.replaceState(null, '', nextUrl);
}

function restoreUrlParams() {
  const params = new URLSearchParams(window.location.search);
  if (params.get('q')) qInput.value = params.get('q');
  if (params.get('category')) catSelect.value = params.get('category');
  if (params.get('source')) srcSelect.value = params.get('source');
  if (params.get('remote') === '1') remoteCheck.checked = true;
}

function renderList() {
  listEl.innerHTML = '';
  const slice = filteredOffers.slice(0, visibleLimit);
  counterEl.textContent = `Trovate ${filteredOffers.length} offerte (visualizzate ${slice.length} di ${allOffers.length})`;

  if (filteredOffers.length === 0) {
    loadMoreWrap.hidden = true;
    const empty = createEl('div', 'empty-state');
    empty.appendChild(createEl('p', '', 'Nessuna offerta corrisponde ai filtri selezionati.'));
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
  for (const offer of slice) {
    fragment.appendChild(renderCard(offer));
  }
  listEl.appendChild(fragment);

  const remaining = filteredOffers.length - slice.length;
  loadMoreWrap.hidden = remaining <= 0;
  if (remaining > 0) {
    loadMoreBtn.textContent = `Mostra altre offerte (${remaining} rimanenti)`;
  }
}

function applyFilters(resetLimit = true) {
  if (resetLimit) visibleLimit = PAGE_SIZE;

  const q = qInput.value.trim().toLowerCase();
  const cat = catSelect.value;
  const src = srcSelect.value;
  const onlyRemote = remoteCheck.checked;

  filteredOffers = allOffers.filter((offer) => {
    if (q && !offer._searchBlob.includes(q)) return false;
    if (cat && offer.category !== cat) return false;
    if (src && offer.source_name !== src) return false;
    if (onlyRemote && !offer.remote) return false;
    return true;
  });

  syncActiveChip();
  syncUrlParams();
  renderList();
}

async function init() {
  try {
    const resp = await fetch('./data/offers.json');
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const payload = await resp.json();

    allOffers = (payload.offers || []).map((o) => ({
      ...o,
      _searchBlob: `${o.title || ''} ${o.organization || ''} ${o.location || ''} ${o.summary || ''}`.toLowerCase(),
    }));

    const generatedAt = (payload.generated_at || '').replace('T', ' ').replace('Z', ' UTC');
    if (generatedAt) {
      updatedEl.textContent = `Aggiornato: ${generatedAt}`;
    }

    const categories = [...new Set(allOffers.map((o) => o.category).filter(Boolean))].sort();
    const sources = [...new Set(allOffers.map((o) => o.source_name).filter(Boolean))].sort();
    const remoteCount = allOffers.filter((o) => o.remote).length;

    statTotalEl.textContent = String(allOffers.length);
    statSourcesEl.textContent = String(sources.length);
    statRemoteEl.textContent = String(remoteCount);

    populateSelect(catSelect, categories);
    populateSelect(srcSelect, sources);
    renderSourceChips(sources);

    restoreUrlParams();

    const initialOfferId = new URLSearchParams(window.location.search).get('offer');
    restoreUrlParams();
    applyFilters(true);

    if (initialOfferId) {
      openOfferDrawer(initialOfferId);
    }

    applyFilters(true);
  } catch (err) {
    counterEl.textContent = 'Errore nel caricamento';
    listEl.innerHTML = '';
    const errBox = createEl('div', 'empty-state');
    errBox.appendChild(createEl('p', '', 'Impossibile caricare il dataset delle offerte in questo momento.'));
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
};

function buildOfferDrawerContent(offer) {
  const wrap = createEl('div', 'drawer-section');

  const badges = createEl('div', 'drawer-offer-badges');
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
  wrap.appendChild(badges);

  wrap.appendChild(createEl('h3', '', offer.title || 'Senza titolo'));

  const meta = createEl('div', 'drawer-offer-meta');
  const orgLine = createEl('div');
  orgLine.appendChild(createEl('strong', '', 'Ente: '));
  orgLine.appendChild(document.createTextNode(offer.organization || 'N/D'));
  meta.appendChild(orgLine);

  const locLine = createEl('div');
  locLine.appendChild(createEl('strong', '', 'Luogo: '));
  locLine.appendChild(document.createTextNode(offer.location || 'Italia'));
  meta.appendChild(locLine);

  const pubLine = createEl('div');
  pubLine.appendChild(createEl('strong', '', 'Pubblicato: '));
  pubLine.appendChild(document.createTextNode(offer.published_at || 'N/D'));
  meta.appendChild(pubLine);

  if (offer.expires_at) {
    const expLine = createEl('div');
    expLine.appendChild(createEl('strong', '', 'Scadenza: '));
    expLine.appendChild(document.createTextNode(offer.expires_at));
    meta.appendChild(expLine);
  }
  wrap.appendChild(meta);

  if (offer.summary) {
    wrap.appendChild(createEl('p', '', offer.summary));
  }

  const actions = createEl('div', 'drawer-offer-actions');
  if (isSafeHttpUrl(offer.url)) {
    const link = createEl('a', 'btn-flow', "Vai all'annuncio originale");
    link.href = offer.url;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    link.appendChild(buildFlowArrowSvg());
    actions.appendChild(link);
  }

  const shareBtn = createEl('button', 'btn-share-card');
  shareBtn.type = 'button';
  shareBtn.appendChild(buildShareIconSvg());
  const shareLbl = createEl('span', '', 'Condividi offerta');
  shareBtn.appendChild(shareLbl);
  shareBtn.addEventListener('click', () => shareSingleOffer(offer, shareBtn, shareLbl));
  actions.appendChild(shareBtn);

  wrap.appendChild(actions);
  return wrap;
}

function openOfferDrawer(offerId) {
  drawerEl.classList.add('is-offer');
  lastFocusedEl = document.activeElement;
  drawerBody.innerHTML = '';

  const offer = allOffers.find((o) => o.id === offerId);
  if (offer) {
    activeOfferId = offer.id;
    syncUrlParams();
    drawerTitle.textContent = 'Dettaglio offerta';
    drawerBody.appendChild(buildOfferDrawerContent(offer));
  } else {
    activeOfferId = null;
    syncUrlParams();
    drawerTitle.textContent = 'Offerta non disponibile';
    const wrap = createEl('div', 'drawer-section');
    wrap.appendChild(createEl('span', 'drawer-kicker', 'Archivio aggiornato'));
    wrap.appendChild(createEl('h3', '', 'Questa offerta è scaduta o non è più attiva'));
    wrap.appendChild(
      createEl(
        'p',
        '',
        'Il link che hai aperto si riferisce a un annuncio che ha superato la data di scadenza o è stato rimosso dalla fonte originale.'
      )
    );
    const exploreBtn = createEl('button', 'btn-outline', 'Esplora le offerte attive');
    exploreBtn.type = 'button';
    exploreBtn.addEventListener('click', closeDrawer);
    wrap.appendChild(exploreBtn);
    drawerBody.appendChild(wrap);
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
  const h3 = createEl('h3', '', 'Fonti attive oggi');
  wrap.appendChild(h3);

  const intro = createEl(
    'p',
    '',
    'Le offerte sono raccolte due volte al giorno da GitHub Actions, ripulite dai duplicati e pubblicate senza alcun database.'
  );
  wrap.appendChild(intro);

  const counts = {};
  const types = {};
  for (const offer of allOffers) {
    const name = offer.source_name || 'Altro';
    counts[name] = (counts[name] || 0) + 1;
    types[name] = offer.source_type || 'API';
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
      top.appendChild(createEl('span', 'source-item-count', `${counts[name]} offerte`));
      item.appendChild(top);

      if (SOURCE_DETAILS[name]) {
        item.appendChild(createEl('p', 'source-item-desc', SOURCE_DETAILS[name]));
      }

      const filterBtn = createEl('button', 'source-filter-btn', 'Mostra in bacheca →');
      filterBtn.type = 'button';
      filterBtn.addEventListener('click', () => {
        srcSelect.value = name;
        applyFilters(true);
        closeDrawer();
      });
      item.appendChild(filterBtn);
      list.appendChild(item);
    }
  }

  wrap.appendChild(list);
  return wrap;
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

function closeDrawer() {
  if (activeOfferId) {
    activeOfferId = null;
    syncUrlParams();
  }
  drawerBackdrop.classList.remove('is-open');
  drawerEl.classList.remove('is-open');
  document.body.style.overflow = '';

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
