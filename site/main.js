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

  if (isSafeHttpUrl(offer.url)) {
    const link = createEl('a', 'btn-flow', "Vai all'annuncio originale");
    link.href = offer.url;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    link.appendChild(buildFlowArrowSvg());
    actions.appendChild(link);
  }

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
