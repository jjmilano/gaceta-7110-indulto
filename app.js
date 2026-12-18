"use strict";

const PAGE_SIZE = 50;
const CANONICAL_URL = "https://jjmilano.github.io/gaceta-7110-indulto/";

const CHARGE_BUCKETS = [
  { key: "Conspiración", label: "Conspiración", match: (c) => normalizeText(c).includes("conspiracion") },
  { key: "Terrorismo", label: "Terrorismo", match: (c) => normalizeText(c).includes("terrorismo") },
  { key: "Traición a la patria", label: "Traición a la patria", match: (c) => normalizeText(c).includes("traicion a la patria") },
  { key: "Asociación para delinquir", label: "Asociación para delinquir", match: (c) => normalizeText(c).includes("asociacion para delinquir") || normalizeText(c).includes("concierto para delinquir") },
  { key: "Espionaje", label: "Espionaje / inteligencia", match: (c) => normalizeText(c).includes("espionaje") },
  { key: "Legitimación de capitales", label: "Legitimación de capitales", match: (c) => normalizeText(c).includes("legitimacion de capitales") },
  { key: "sin_cargos", label: "Sin cargos formales claros", match: (c) => normalizeText(c).includes("sin cargos formales") },
  { key: "Rebelión", label: "Rebelión / instigación", match: (c) => normalizeText(c).includes("rebelion") },
  { key: "armas", label: "Tráfico / posesión de armas", match: (c) => normalizeText(c).includes("armas") || normalizeText(c).includes("explosiv") },
  { key: "Usurpación de funciones", label: "Usurpación de funciones", match: (c) => normalizeText(c).includes("usurpacion de funciones") },
];

const state = {
  beneficiaries: [],
  sourceMeta: null,
  dossiers: [],
  dossiersByNumber: new Map(),
  categoriesById: new Map(),
  decree: null,

  // Dossier index filters
  dossierCategory: "all",
  dossierCharge: "all",
  filteredDossiers: [],

  // Registry filters
  searchQuery: "",
  registryFilter: "all",
  pageFilter: "all",
  currentPage: 1,
  showAll: false,
  expandedRowNumber: null,
  filteredEntries: [],
  searchTimer: null,

  // Drawer
  activeDrawerNumber: null,
  lastFocusedElement: null,
  toastTimer: null,
};

function normalizeText(value) {
  return String(value || "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .trim();
}

function formatNumberEs(num) {
  return new Intl.NumberFormat("es-VE").format(Number(num));
}

function el(tag, attrs, text) {
  const node = document.createElement(tag);
  if (attrs) {
    for (const [key, val] of Object.entries(attrs)) {
      if (val === null || val === undefined || val === false) continue;
      if (key === "className") {
        node.className = String(val);
      } else if (key === "textContent") {
        node.textContent = String(val);
      } else {
        node.setAttribute(key, val === true ? "" : String(val));
      }
    }
  }
  if (text !== undefined) {
    node.textContent = String(text);
  }
  return node;
}

function appendHighlightedText(parent, rawText, query) {
  const text = String(rawText || "");
  const trimmed = query.trim();
  if (!trimmed) {
    parent.appendChild(document.createTextNode(text));
    return;
  }

  const normalizedChars = [];
  const indexMap = [];
  for (let i = 0; i < text.length; i += 1) {
    const ch = text[i]
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase();
    for (let j = 0; j < ch.length; j += 1) {
      normalizedChars.push(ch[j]);
      indexMap.push(i);
    }
  }
  const haystack = normalizedChars.join("");
  const needle = normalizeText(trimmed);

  if (!needle) {
    parent.appendChild(document.createTextNode(text));
    return;
  }

  let cursor = 0;
  let searchPos = 0;
  while (searchPos < haystack.length) {
    const matchIdx = haystack.indexOf(needle, searchPos);
    if (matchIdx === -1) break;
    const origStart = indexMap[matchIdx];
    const origEnd = indexMap[matchIdx + needle.length - 1] + 1;
    if (origStart > cursor) {
      parent.appendChild(document.createTextNode(text.slice(cursor, origStart)));
    }
    const mark = document.createElement("mark");
    mark.textContent = text.slice(origStart, origEnd);
    parent.appendChild(mark);
    cursor = origEnd;
    searchPos = matchIdx + needle.length;
  }

  if (cursor < text.length) {
    parent.appendChild(document.createTextNode(text.slice(cursor)));
  }
}

function docTypeLabel(docType) {
  switch (docType) {
    case "V":
      return "V-";
    case "PASAPORTE":
      return "Pasaporte";
    case "CC":
      return "C.C.";
    case "E":
      return "E-";
    default:
      return docType || "";
  }
}

function showToast(message) {
  const toast = document.getElementById("toast");
  if (!toast) return;
  toast.textContent = message;
  toast.hidden = false;
  if (state.toastTimer) {
    clearTimeout(state.toastTimer);
  }
  state.toastTimer = setTimeout(() => {
    toast.hidden = true;
  }, 2600);
}

async function copyToClipboard(text, successMsg) {
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
    } else {
      const textarea = document.createElement("textarea");
      textarea.value = text;
      textarea.setAttribute("readonly", "");
      textarea.style.position = "fixed";
      textarea.style.left = "-9999px";
      document.body.appendChild(textarea);
      textarea.select();
      document.execCommand("copy");
      document.body.removeChild(textarea);
    }
    showToast(successMsg);
  } catch {
    showToast("No se pudo copiar automáticamente.");
  }
}

function matchesQuery(entry, normalizedQuery, compactQuery, numericTarget) {
  if (!normalizedQuery) return true;
  return (
    entry._normName.includes(normalizedQuery) ||
    entry._normDoc.includes(normalizedQuery) ||
    (compactQuery.length >= 2 && entry._compactDoc.includes(compactQuery)) ||
    entry._numStr === numericTarget
  );
}

function matchesChargeFilter(dossier, chargeFilter) {
  if (chargeFilter === "all") return true;
  const bucket = CHARGE_BUCKETS.find((b) => b.key === chargeFilter);
  if (bucket) {
    return dossier.officialCharges.some((charge) => bucket.match(charge));
  }
  const target = normalizeText(chargeFilter);
  return dossier.officialCharges.some((charge) => normalizeText(charge).includes(target));
}

function renderChargeChart() {
  const container = document.getElementById("charge-bars");
  if (!container || !state.dossiers.length) return;

  const counts = CHARGE_BUCKETS.map((bucket) => ({
    key: bucket.key,
    label: bucket.label,
    count: state.dossiers.filter((d) =>
      d.officialCharges.some((charge) => bucket.match(charge))
    ).length,
  })).sort((a, b) => b.count - a.count);

  const maxCount = Math.max(1, ...counts.map((c) => c.count));
  container.textContent = "";

  for (const item of counts) {
    if (item.count === 0) continue;
    const btn = el("button", {
      type: "button",
      className: "charge-bar-row",
      "aria-label": `Filtrar expedientes por ${item.label} (${item.count} casos)`,
    });
    btn.appendChild(el("span", { className: "charge-bar-row__label" }, item.label));

    const track = el("span", { className: "charge-bar-row__track", "aria-hidden": "true" });
    const fill = el("span", { className: "charge-bar-row__fill" });
    fill.style.width = `${Math.max(4, Math.round((item.count / maxCount) * 100))}%`;
    track.appendChild(fill);
    btn.appendChild(track);

    btn.appendChild(el("span", { className: "charge-bar-row__count" }, String(item.count)));

    btn.addEventListener("click", () => {
      state.dossierCategory = "all";
      state.dossierCharge = item.key;
      const chargeSelect = document.getElementById("charge-filter");
      if (chargeSelect) chargeSelect.value = item.key;
      updateCategoryTabUI("all");
      renderDossierList();
      const target = document.getElementById("expedientes");
      if (target) target.scrollIntoView({ behavior: "smooth", block: "start" });
    });

    container.appendChild(btn);
  }
}

function updateCategoryTabUI(activeCategory) {
  document.querySelectorAll("#category-tabs .filter-tab").forEach((tab) => {
    const isSelected = (tab.getAttribute("data-category") || "all") === activeCategory;
    tab.classList.toggle("is-active", isSelected);
    tab.setAttribute("aria-selected", isSelected ? "true" : "false");
    tab.setAttribute("tabindex", isSelected ? "0" : "-1");
  });
}

function resetDossierFilters() {
  state.dossierCategory = "all";
  state.dossierCharge = "all";
  const chargeSelect = document.getElementById("charge-filter");
  if (chargeSelect) chargeSelect.value = "all";
  updateCategoryTabUI("all");
  renderDossierList();
}

function renderDossierList() {
  const container = document.getElementById("dossier-list");
  const statusEl = document.getElementById("dossier-status");
  const resetBtn = document.getElementById("reset-dossier-filters");
  if (!container || !statusEl) return;

  state.filteredDossiers = state.dossiers.filter((dossier) => {
    const catOk =
      state.dossierCategory === "all" || dossier.category === state.dossierCategory;
    const chargeOk = matchesChargeFilter(dossier, state.dossierCharge);
    return catOk && chargeOk;
  });

  const isFiltered = state.dossierCategory !== "all" || state.dossierCharge !== "all";
  if (resetBtn) resetBtn.hidden = !isFiltered;

  statusEl.textContent = `Mostrando ${state.filteredDossiers.length} de ${state.dossiers.length} expedientes documentados.`;
  container.textContent = "";

  if (state.filteredDossiers.length === 0) {
    const empty = el("div", { className: "empty-state" });
    empty.appendChild(el("strong", null, "Sin expedientes para esa combinación de filtros"));
    empty.appendChild(
      el("span", null, "Pruebe seleccionando otra categoría o restableciendo el filtro de delito.")
    );
    const actions = el("div", { className: "empty-actions" });
    const btn = el("button", { type: "button", className: "btn btn--secondary" }, "Restablecer filtros");
    btn.addEventListener("click", resetDossierFilters);
    actions.appendChild(btn);
    empty.appendChild(actions);
    container.appendChild(empty);
    return;
  }

  for (const item of state.filteredDossiers) {
    const rowBtn = el("button", {
      type: "button",
      className: "dossier-row",
      "data-gazette-number": item.gazetteNumber,
    });

    const numCol = el("div", { className: "dossier-row__num" });
    numCol.appendChild(document.createTextNode(`N.° ${item.gazetteNumber}`));
    numCol.appendChild(el("small", null, `Pág. ${item.page}`));

    const identityCol = el("div", { className: "dossier-row__identity" });
    const nameEl = el("span", { className: "dossier-row__name" }, item.displayName);
    identityCol.appendChild(nameEl);
    if (item.nationality) {
      identityCol.appendChild(el("span", { className: "nat-tag" }, item.nationality));
    }
    if (item.profileTag) {
      identityCol.appendChild(el("span", { className: "profile-tag" }, item.profileTag));
    }
    identityCol.appendChild(el("span", { className: "dossier-row__role" }, item.role));
    identityCol.appendChild(el("span", { className: "dossier-row__docid", translate: "no" }, item.docId));

    const chargesCol = el("div", { className: "dossier-row__charges" });
    const visibleCharges = item.officialCharges.slice(0, 4);
    for (const charge of visibleCharges) {
      chargesCol.appendChild(el("span", { className: "charge-chip charge-chip--crimson" }, charge));
    }
    if (item.officialCharges.length > 4) {
      chargesCol.appendChild(
        el("span", { className: "charge-chip" }, `+${item.officialCharges.length - 4}`)
      );
    }

    const ctaCol = el("div", { className: "dossier-row__cta" }, "Ver expediente →");

    rowBtn.appendChild(numCol);
    rowBtn.appendChild(identityCol);
    rowBtn.appendChild(chargesCol);
    rowBtn.appendChild(ctaCol);

    rowBtn.addEventListener("click", () => {
      openDossierDrawer(item.gazetteNumber, rowBtn);
    });

    container.appendChild(rowBtn);
  }
}

function updateRegistryFilterPillUI(activeFilter) {
  document.querySelectorAll("#registry-type-filters .filter-pill").forEach((pill) => {
    const isActive = (pill.getAttribute("data-filter") || "all") === activeFilter;
    pill.classList.toggle("is-active", isActive);
    pill.setAttribute("aria-pressed", isActive ? "true" : "false");
  });
}

function resetRegistryFilters() {
  state.searchQuery = "";
  state.registryFilter = "all";
  state.pageFilter = "all";
  state.showAll = false;
  const input = document.getElementById("registry-search");
  const clearBtn = document.getElementById("search-clear");
  const pageSelect = document.getElementById("page-filter");
  if (input) input.value = "";
  if (clearBtn) clearBtn.hidden = true;
  if (pageSelect) pageSelect.value = "all";
  updateRegistryFilterPillUI("all");
  applyRegistryFilters();
}

function applyRegistryFilters() {
  const rawQuery = state.searchQuery.trim();
  const normalizedQuery = normalizeText(rawQuery);
  const compactQuery = normalizedQuery.replace(/[.\-\s]/g, "");
  const numericTarget = rawQuery.replace(/^#/, "");

  state.filteredEntries = state.beneficiaries.filter((entry) => {
    if (state.registryFilter === "documented" && !state.dossiersByNumber.has(entry.n)) {
      return false;
    }
    if (state.registryFilter === "V" && entry.docType !== "V") {
      return false;
    }
    if (state.registryFilter === "PASAPORTE" && entry.docType !== "PASAPORTE") {
      return false;
    }
    if (
      state.registryFilter === "OTHER_DOC" &&
      entry.docType !== "CC" &&
      entry.docType !== "E"
    ) {
      return false;
    }
    if (state.pageFilter !== "all" && String(entry.page) !== state.pageFilter) {
      return false;
    }
    return matchesQuery(entry, normalizedQuery, compactQuery, numericTarget);
  });

  state.currentPage = 1;
  renderRegistryTable();
}

function renderRegistryTable() {
  const tbody = document.getElementById("registry-tbody");
  const countEl = document.getElementById("registry-count");
  const paginationEl = document.getElementById("pagination-bar");
  const toggleAllBtn = document.getElementById("toggle-show-all");
  if (!tbody || !countEl || !paginationEl || !toggleAllBtn) return;

  const totalMatches = state.filteredEntries.length;
  const totalAll = state.beneficiaries.length;

  const showToggle = totalMatches > PAGE_SIZE && totalMatches <= totalAll;
  toggleAllBtn.hidden = !showToggle;
  toggleAllBtn.textContent = state.showAll
    ? `Paginar de ${PAGE_SIZE} en ${PAGE_SIZE}`
    : `Ver los ${formatNumberEs(totalMatches)} en una lista`;

  let pageSlice = state.filteredEntries;
  let totalPages = 1;
  if (!state.showAll) {
    totalPages = Math.max(1, Math.ceil(totalMatches / PAGE_SIZE));
    if (state.currentPage > totalPages) state.currentPage = totalPages;
    const start = (state.currentPage - 1) * PAGE_SIZE;
    pageSlice = state.filteredEntries.slice(start, start + PAGE_SIZE);
  }

  const startLabel = totalMatches === 0 ? 0 : state.showAll ? 1 : (state.currentPage - 1) * PAGE_SIZE + 1;
  const endLabel = state.showAll ? totalMatches : startLabel + pageSlice.length - 1;
  countEl.textContent =
    totalMatches === 0
      ? `Mostrando 0 de ${formatNumberEs(totalAll)} registros.`
      : `Mostrando ${formatNumberEs(startLabel)}–${formatNumberEs(endLabel)} de ${formatNumberEs(totalMatches)} registros encontrados (total en Gaceta: ${formatNumberEs(totalAll)}).`;

  tbody.textContent = "";

  if (totalMatches === 0) {
    const tr = el("tr");
    const td = el("td", { colspan: "5" });
    const empty = el("div", { className: "empty-state" });
    empty.appendChild(el("strong", null, "No se encontraron coincidencias en la Gaceta N.° 7.110"));
    empty.appendChild(
      el(
        "span",
        null,
        "Verifique la ortografía o pruebe buscando únicamente por un apellido, número de cédula sin puntos o pasaporte."
      )
    );
    const actions = el("div", { className: "empty-actions" });
    const resetBtn = el("button", { type: "button", className: "btn btn--secondary" }, "Limpiar búsqueda y filtros");
    resetBtn.addEventListener("click", resetRegistryFilters);
    actions.appendChild(resetBtn);
    empty.appendChild(actions);
    td.appendChild(empty);
    tr.appendChild(td);
    tbody.appendChild(tr);
    paginationEl.textContent = "";
    return;
  }

  const frag = document.createDocumentFragment();
  for (const entry of pageSlice) {
    const dossier = state.dossiersByNumber.get(entry.n);
    const tr = el("tr", { id: `registro-${entry.n}` });

    const tdNum = el("td", { className: "col-num", translate: "no" }, String(entry.n));

    const tdName = el("td", { className: "col-name", translate: "no" });
    appendHighlightedText(tdName, entry.name, state.searchQuery);

    const tdDoc = el("td", { className: "col-doc", translate: "no" });
    appendHighlightedText(tdDoc, entry.docId, state.searchQuery);
    if (entry.docType === "CC" || entry.docType === "E") {
      tdDoc.appendChild(el("span", { className: "doc-type-tag" }, docTypeLabel(entry.docType)));
    }

    const tdPage = el("td", { className: "col-page" }, String(entry.page));

    const tdAction = el("td", { className: "col-action" });
    if (dossier) {
      const btn = el("button", { type: "button", className: "row-dossier-btn" }, "Ver expediente →");
      btn.addEventListener("click", () => {
        openDossierDrawer(entry.n, btn);
      });
      tdAction.appendChild(btn);
    } else {
      const isExpanded = state.expandedRowNumber === entry.n;
      const btn = el(
        "button",
        {
          type: "button",
          className: "row-detail-btn",
          "aria-expanded": isExpanded ? "true" : "false",
        },
        isExpanded ? "Ocultar nota" : "Detalles"
      );
      btn.addEventListener("click", () => {
        state.expandedRowNumber = state.expandedRowNumber === entry.n ? null : entry.n;
        renderRegistryTable();
      });
      tdAction.appendChild(btn);
    }

    tr.appendChild(tdNum);
    tr.appendChild(tdName);
    tr.appendChild(tdDoc);
    tr.appendChild(tdPage);
    tr.appendChild(tdAction);
    frag.appendChild(tr);

    if (!dossier && state.expandedRowNumber === entry.n) {
      const detailTr = el("tr", { className: "ledger-detail-row" });
      const detailTd = el("td", { colspan: "5" });
      const inner = el("div", { className: "ledger-detail-inner" });
      const note = el(
        "span",
        null,
        `Este ciudadano figura en el Artículo 1° del Decreto N.° 5.476 (Gaceta Oficial Extraordinaria N.° 7.110, pág. ${entry.page}). La Gaceta Oficial no publica los cargos individuales ni el expediente judicial de cada beneficiario.`
      );
      const copyBtn = el("button", { type: "button", className: "text-btn" }, "Copiar enlace a este registro");
      copyBtn.addEventListener("click", () => {
        const url = new URL(CANONICAL_URL);
        url.hash = `registro-${entry.n}`;
        copyToClipboard(url.toString(), `Enlace al registro N.° ${entry.n} copiado.`);
      });
      inner.appendChild(note);
      inner.appendChild(copyBtn);
      detailTd.appendChild(inner);
      detailTr.appendChild(detailTd);
      frag.appendChild(detailTr);
    }
  }

  tbody.appendChild(frag);
  renderPagination(paginationEl, totalPages);
}

function renderPagination(container, totalPages) {
  container.textContent = "";
  if (state.showAll || totalPages <= 1) return;

  const info = el("span", { className: "registry-count" }, `Página ${state.currentPage} de ${totalPages}`);
  const controls = el("div", { className: "pagination-controls" });

  const prevBtn = el("button", {
    type: "button",
    className: "page-btn",
    disabled: state.currentPage <= 1,
  }, "← Anterior");
  prevBtn.addEventListener("click", () => goToRegistryPage(state.currentPage - 1));
  controls.appendChild(prevBtn);

  const pageNumbers = new Set([1, totalPages, state.currentPage, state.currentPage - 1, state.currentPage + 1]);
  const sorted = [...pageNumbers].filter((p) => p >= 1 && p <= totalPages).sort((a, b) => a - b);

  let prevNum = 0;
  for (const num of sorted) {
    if (prevNum && num - prevNum > 1) {
      controls.appendChild(el("span", { className: "page-ellipsis", "aria-hidden": "true" }, "…"));
    }
    const btn = el(
      "button",
      {
        type: "button",
        className: num === state.currentPage ? "page-btn is-active" : "page-btn",
        "aria-current": num === state.currentPage ? "page" : null,
        "aria-label": `Ir a la página ${num}`,
      },
      String(num)
    );
    btn.addEventListener("click", () => goToRegistryPage(num));
    controls.appendChild(btn);
    prevNum = num;
  }

  const nextBtn = el("button", {
    type: "button",
    className: "page-btn",
    disabled: state.currentPage >= totalPages,
  }, "Siguiente →");
  nextBtn.addEventListener("click", () => goToRegistryPage(state.currentPage + 1));
  controls.appendChild(nextBtn);

  container.appendChild(info);
  container.appendChild(controls);
}

function goToRegistryPage(pageNum) {
  state.currentPage = pageNum;
  renderRegistryTable();
  const tableEl = document.getElementById("registry-table");
  if (tableEl) {
    tableEl.scrollIntoView({ behavior: "smooth", block: "start" });
  }
}

function renderDecreeFolio() {
  const container = document.getElementById("decree-folio");
  const pdfLink = document.getElementById("decree-pdf-link");
  if (!container || !state.decree) return;

  const d = state.decree;
  if (pdfLink && d.pdfReferenceUrl) {
    pdfLink.href = d.pdfReferenceUrl;
  }

  container.textContent = "";

  const masthead = el("div", { className: "folio-masthead" });
  masthead.appendChild(el("p", { className: "folio-masthead__republic" }, "República Bolivariana de Venezuela · Presidencia de la República"));
  masthead.appendChild(el("p", { className: "folio-masthead__edition" }, `${d.yearMonth} · ${d.edition} · ${d.dateLine}`));
  masthead.appendChild(el("h3", { className: "folio-masthead__title" }, `${d.decreeNumber} — ${d.decreeDate}`));
  masthead.appendChild(el("p", { className: "folio-masthead__authority" }, `${d.authority.name} · ${d.authority.title}`));
  container.appendChild(masthead);

  const preambleRow = el("div", { className: "folio-row" });
  preambleRow.appendChild(el("div", { className: "folio-margin" }, "Base legal"));
  preambleRow.appendChild(el("p", { className: "folio-text" }, d.preamble));
  container.appendChild(preambleRow);

  container.appendChild(el("div", { className: "folio-heading" }, "CONSIDERANDO"));

  const consideringLabels = [
    "1.° Considerando",
    "2.° Considerando",
    "3.° Considerando",
    "4.° · Sistema de justicia",
    "5.° Considerando",
    "6.° · Efecto penal",
    "7.° · Exclusiones Art. 29",
  ];

  d.considerandos.forEach((text, idx) => {
    const row = el("div", { className: "folio-row" });
    const label = consideringLabels[idx] || `${idx + 1}.° Considerando`;
    const isHighlight = idx === 3 || idx === 5 || idx === 6;
    row.appendChild(
      el("div", { className: isHighlight ? "folio-margin" : "folio-margin folio-margin--muted" }, label)
    );
    row.appendChild(el("p", { className: "folio-text" }, text));
    container.appendChild(row);
  });

  container.appendChild(el("div", { className: "folio-heading" }, "DECRETA"));

  const articleLabels = {
    "1°": "Indulto nominal",
    "2°": "Remisión judicial",
    "3°": "Ejecución inmediata",
    "4°": "Ministerios a cargo",
    "5°": "Vigencia",
  };

  for (const art of d.articles) {
    const row = el("div", { className: "folio-row" });
    row.appendChild(
      el("div", { className: "folio-margin" }, `${articleLabels[art.number] || "Disposición"} · p.${art.page}`)
    );
    const bodyWrap = el("div");
    const p = el("p", { className: "folio-text" });
    p.appendChild(el("strong", null, `${art.title}. `));
    p.appendChild(document.createTextNode(art.text));
    bodyWrap.appendChild(p);
    if (art.note) {
      bodyWrap.appendChild(el("p", { className: "folio-note" }, art.note));
    }
    row.appendChild(bodyWrap);
    container.appendChild(row);
  }

  const sigWrap = el("div", { className: "folio-signature" });
  const closingP = el("p", { className: "folio-signature__closing" }, `${d.closingFormula} ${d.promulgation}`);
  const sigBlock = el("div", { className: "folio-signature__block" });
  sigBlock.appendChild(el("p", { className: "folio-signature__name" }, d.signature.name));
  sigBlock.appendChild(el("p", { className: "folio-signature__role" }, d.signature.title));
  sigWrap.appendChild(closingP);
  sigWrap.appendChild(sigBlock);
  container.appendChild(sigWrap);
}

function getDrawerNavList() {
  return state.filteredDossiers.length > 0 ? state.filteredDossiers : state.dossiers;
}

function updateDrawerFooter(gazetteNumber) {
  const prevBtn = document.getElementById("drawer-prev");
  const nextBtn = document.getElementById("drawer-next");
  const posEl = document.getElementById("drawer-position");
  if (!prevBtn || !nextBtn || !posEl) return;

  const navList = getDrawerNavList();
  const idx = navList.findIndex((item) => item.gazetteNumber === gazetteNumber);
  if (idx === -1) {
    prevBtn.disabled = true;
    nextBtn.disabled = true;
    posEl.textContent = "";
    return;
  }

  prevBtn.disabled = idx <= 0;
  nextBtn.disabled = idx >= navList.length - 1;
  posEl.textContent = `${idx + 1} / ${navList.length}`;
}

function stepDrawer(delta) {
  if (state.activeDrawerNumber === null) return;
  const navList = getDrawerNavList();
  const idx = navList.findIndex((item) => item.gazetteNumber === state.activeDrawerNumber);
  if (idx === -1) return;
  const target = navList[idx + delta];
  if (target) {
    openDossierDrawer(target.gazetteNumber, state.lastFocusedElement);
  }
}

function openDossierDrawer(gazetteNumber, triggerEl) {
  const dossier = state.dossiersByNumber.get(gazetteNumber);
  if (!dossier) return;

  const drawer = document.getElementById("dossier-drawer");
  const backdrop = document.getElementById("drawer-backdrop");
  const badge = document.getElementById("drawer-badge");
  const pageEl = document.getElementById("drawer-page");
  const body = document.getElementById("drawer-body");
  if (!drawer || !backdrop || !badge || !pageEl || !body) return;

  state.activeDrawerNumber = gazetteNumber;
  if (triggerEl && triggerEl !== state.lastFocusedElement) {
    state.lastFocusedElement = triggerEl;
  } else if (!state.lastFocusedElement) {
    state.lastFocusedElement = document.activeElement;
  }

  badge.textContent = `N.° ${dossier.gazetteNumber} · ${dossier.docId}`;
  pageEl.textContent = `Gaceta pág. ${dossier.page}`;

  body.textContent = "";
  const categoryLabel = state.categoriesById.get(dossier.category) || "Expediente público";
  const kicker = el("p", { className: "drawer-kicker" }, categoryLabel);
  if (dossier.nationality) {
    kicker.appendChild(document.createTextNode(` · ${dossier.nationality}`));
  }
  body.appendChild(kicker);
  body.appendChild(el("h2", { className: "drawer-title", id: "drawer-title" }, dossier.displayName));
  body.appendChild(el("p", { className: "drawer-official-name", translate: "no" }, `En Gaceta Oficial: ${dossier.officialName}`));
  if (dossier.profileTag) {
    body.appendChild(el("span", { className: "profile-tag drawer-profile-tag" }, dossier.profileTag));
  }
  body.appendChild(el("p", { className: "drawer-role" }, dossier.role));
  if (dossier.timelineNote) {
    body.appendChild(el("p", { className: "drawer-timeline" }, dossier.timelineNote));
  }

  const prosecutionSec = el("div", { className: "drawer-section" });
  prosecutionSec.appendChild(el("h3", null, "Acusación o señalamiento oficial reportado"));
  const chargeList = el("div", { className: "drawer-charges" });
  for (const charge of dossier.officialCharges) {
    chargeList.appendChild(el("span", { className: "charge-chip charge-chip--crimson" }, charge));
  }
  prosecutionSec.appendChild(chargeList);
  prosecutionSec.appendChild(el("p", null, dossier.prosecutionSummary));
  body.appendChild(prosecutionSec);

  const defenseSec = el("div", { className: "drawer-section" });
  defenseSec.appendChild(el("h3", null, "Contexto de defensa, ONG y organismos internacionales"));
  defenseSec.appendChild(el("p", null, dossier.defenseAndNgoContext));
  body.appendChild(defenseSec);

  const pardonSec = el("div", { className: "drawer-section" });
  pardonSec.appendChild(el("h3", null, "Efecto bajo el Decreto N.° 5.476"));
  pardonSec.appendChild(el("p", null, dossier.pardonEffect));
  body.appendChild(pardonSec);

  const sourcesSec = el("div", { className: "drawer-section" });
  sourcesSec.appendChild(el("h3", null, "Fuentes documentales"));
  const srcList = el("ul", { className: "drawer-sources" });
  for (const src of dossier.sources) {
    srcList.appendChild(el("li", null, src));
  }
  sourcesSec.appendChild(srcList);
  body.appendChild(sourcesSec);

  body.scrollTop = 0;
  updateDrawerFooter(gazetteNumber);

  backdrop.hidden = false;
  drawer.classList.add("is-open");
  drawer.setAttribute("aria-hidden", "false");
  document.body.classList.add("drawer-open");
  drawer.focus();

  if (window.location.hash !== `#registro-${gazetteNumber}`) {
    history.replaceState(null, "", `#registro-${gazetteNumber}`);
  }
}

function closeDossierDrawer() {
  const drawer = document.getElementById("dossier-drawer");
  const backdrop = document.getElementById("drawer-backdrop");
  if (!drawer || !backdrop) return;

  drawer.classList.remove("is-open");
  drawer.setAttribute("aria-hidden", "true");
  backdrop.hidden = true;
  document.body.classList.remove("drawer-open");
  state.activeDrawerNumber = null;

  if (window.location.hash.startsWith("#registro-")) {
    history.replaceState(null, "", window.location.pathname + window.location.search);
  }
  if (state.lastFocusedElement && typeof state.lastFocusedElement.focus === "function") {
    state.lastFocusedElement.focus();
  }
  state.lastFocusedElement = null;
}

function getFocusableElements(container) {
  return [...container.querySelectorAll(
    'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
  )].filter((node) => node.offsetParent !== null);
}

function escapeCsvCell(value) {
  const str = String(value ?? "");
  if (/[",;\n\r]/.test(str)) {
    return `"${str.replace(/"/g, '""')}"`;
  }
  return str;
}

function exportFilteredCsv() {
  if (!state.filteredEntries.length) {
    showToast("No hay registros filtrados para exportar.");
    return;
  }

  const header = [
    "N",
    "Nombre_Gaceta",
    "Documento",
    "Tipo_Documento",
    "Pagina_Gaceta",
    "Tiene_Expediente_Documentado",
    "Perfil_Adicional",
    "Nacionalidad_Reportada",
    "Cargos_Reportados_Fuentes_Publicas",
    "Fuentes_Expediente",
  ];

  const lines = [header.join(",")];
  for (const entry of state.filteredEntries) {
    const dossier = state.dossiersByNumber.get(entry.n);
    const row = [
      entry.n,
      entry.name,
      entry.docId,
      entry.docType,
      entry.page,
      dossier ? "SI" : "NO",
      dossier ? (dossier.profileTag || "") : "",
      dossier ? (dossier.nationality || "") : "",
      dossier ? dossier.officialCharges.join(" | ") : "",
      dossier ? dossier.sources.join(" | ") : "",
    ];
    lines.push(row.map(escapeCsvCell).join(","));
  }

  const csvContent = "\uFEFF" + lines.join("\r\n");
  const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `gaceta-7110-decreto-5476-${state.filteredEntries.length}-registros.csv`;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
  showToast(`Exportados ${formatNumberEs(state.filteredEntries.length)} registros en CSV.`);
}

function buildShareableRegistryUrl() {
  const url = new URL(window.location.href);
  if (state.searchQuery.trim()) {
    url.searchParams.set("q", state.searchQuery.trim());
  } else {
    url.searchParams.delete("q");
  }
  if (state.registryFilter !== "all") {
    url.searchParams.set("tipo", state.registryFilter);
  } else {
    url.searchParams.delete("tipo");
  }
  if (state.pageFilter !== "all") {
    url.searchParams.set("pag", state.pageFilter);
  } else {
    url.searchParams.delete("pag");
  }
  url.hash = "registro";
  return url.toString();
}

function handleInitialUrlState() {
  const params = new URLSearchParams(window.location.search);
  const q = params.get("q");
  const tipo = params.get("tipo");
  const pag = params.get("pag");
  let shouldScrollRegistry = false;

  if (tipo && ["all", "documented", "V", "PASAPORTE", "OTHER_DOC"].includes(tipo)) {
    state.registryFilter = tipo;
    updateRegistryFilterPillUI(tipo);
    shouldScrollRegistry = true;
  }
  if (pag && ["all", "1", "2", "3", "4", "5", "6", "7"].includes(pag)) {
    state.pageFilter = pag;
    const pageSelect = document.getElementById("page-filter");
    if (pageSelect) pageSelect.value = pag;
    shouldScrollRegistry = true;
  }
  if (q) {
    state.searchQuery = q;
    const input = document.getElementById("registry-search");
    const clearBtn = document.getElementById("search-clear");
    if (input) input.value = q;
    if (clearBtn) clearBtn.hidden = !q;
    shouldScrollRegistry = true;
  }
  if (shouldScrollRegistry) {
    applyRegistryFilters();
    const section = document.getElementById("registro");
    if (section) section.scrollIntoView({ behavior: "auto", block: "start" });
  }

  const hashMatch = /^#registro-(\d+)$/.exec(window.location.hash);
  if (hashMatch) {
    const num = Number(hashMatch[1]);
    if (state.dossiersByNumber.has(num)) {
      openDossierDrawer(num);
    } else if (num >= 1 && num <= state.beneficiaries.length) {
      state.searchQuery = String(num);
      state.expandedRowNumber = num;
      const input = document.getElementById("registry-search");
      const clearBtn = document.getElementById("search-clear");
      if (input) input.value = String(num);
      if (clearBtn) clearBtn.hidden = false;
      applyRegistryFilters();
      const section = document.getElementById("registro");
      if (section) section.scrollIntoView({ behavior: "auto", block: "start" });
    }
  }
}

function initScrollSpyAndBackToTop() {
  const navLinks = [...document.querySelectorAll('#site-nav a[href^="#"]')];
  const sections = navLinks
    .map((link) => document.querySelector(link.getAttribute("href")))
    .filter(Boolean);

  if ("IntersectionObserver" in window && sections.length > 0) {
    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) {
            const id = `#${entry.target.id}`;
            navLinks.forEach((link) => {
              if (link.getAttribute("href") === id) {
                link.setAttribute("aria-current", "location");
              } else {
                link.removeAttribute("aria-current");
              }
            });
          }
        }
      },
      { rootMargin: "-25% 0px -65% 0px", threshold: 0 }
    );
    sections.forEach((sec) => observer.observe(sec));
  }

  const backBtn = document.getElementById("back-to-top");
  if (backBtn) {
    const onScroll = () => {
      backBtn.hidden = window.scrollY < 600;
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    backBtn.addEventListener("click", () => {
      window.scrollTo({ top: 0, behavior: "smooth" });
    });
    onScroll();
  }
}

function bindEvents() {
  // Hero quick search
  const heroForm = document.getElementById("hero-search-form");
  const heroInput = document.getElementById("hero-search");
  const heroHint = document.getElementById("hero-search-hint");
  if (heroInput && heroHint) {
    heroInput.addEventListener("input", () => {
      const q = heroInput.value.trim();
      if (!q || !state.beneficiaries.length) {
        heroHint.textContent = "";
        return;
      }
      const norm = normalizeText(q);
      const compact = norm.replace(/[.\-\s]/g, "");
      const numTarget = q.replace(/^#/, "");
      const matches = state.beneficiaries.filter((entry) =>
        matchesQuery(entry, norm, compact, numTarget)
      ).length;
      heroHint.textContent =
        matches === 1
          ? "1 coincidencia en la Gaceta N.° 7.110. Presione Enter para verla."
          : `${formatNumberEs(matches)} coincidencias en la Gaceta N.° 7.110. Presione Enter para verlas.`;
    });
  }
  if (heroForm && heroInput) {
    heroForm.addEventListener("submit", (event) => {
      event.preventDefault();
      const q = heroInput.value.trim();
      state.searchQuery = q;
      const regInput = document.getElementById("registry-search");
      const clearBtn = document.getElementById("search-clear");
      if (regInput) regInput.value = q;
      if (clearBtn) clearBtn.hidden = !q;
      applyRegistryFilters();
      const section = document.getElementById("registro");
      if (section) section.scrollIntoView({ behavior: "smooth", block: "start" });
      if (regInput) regInput.focus({ preventScroll: true });
    });
  }

  // Dossier category tabs + WAI-ARIA arrow-key navigation
  const tabs = [...document.querySelectorAll("#category-tabs .filter-tab")];
  tabs.forEach((tab, index) => {
    tab.addEventListener("click", () => {
      state.dossierCategory = tab.getAttribute("data-category") || "all";
      updateCategoryTabUI(state.dossierCategory);
      renderDossierList();
    });
    tab.addEventListener("keydown", (event) => {
      let nextIndex = null;
      if (event.key === "ArrowRight") nextIndex = (index + 1) % tabs.length;
      if (event.key === "ArrowLeft") nextIndex = (index - 1 + tabs.length) % tabs.length;
      if (event.key === "Home") nextIndex = 0;
      if (event.key === "End") nextIndex = tabs.length - 1;
      if (nextIndex !== null) {
        event.preventDefault();
        tabs[nextIndex].focus();
        tabs[nextIndex].click();
      }
    });
  });

  // Dossier charge dropdown & reset
  const chargeFilter = document.getElementById("charge-filter");
  if (chargeFilter) {
    chargeFilter.addEventListener("change", () => {
      state.dossierCharge = chargeFilter.value;
      renderDossierList();
    });
  }
  const resetDossierBtn = document.getElementById("reset-dossier-filters");
  if (resetDossierBtn) {
    resetDossierBtn.addEventListener("click", resetDossierFilters);
  }

  // Registry search input (debounced 80ms)
  const searchInput = document.getElementById("registry-search");
  const clearBtn = document.getElementById("search-clear");
  if (searchInput && clearBtn) {
    searchInput.addEventListener("input", () => {
      const value = searchInput.value;
      clearBtn.hidden = !value;
      if (state.searchTimer) clearTimeout(state.searchTimer);
      state.searchTimer = setTimeout(() => {
        state.searchQuery = value;
        applyRegistryFilters();
      }, 80);
    });
    clearBtn.addEventListener("click", () => {
      if (state.searchTimer) clearTimeout(state.searchTimer);
      searchInput.value = "";
      state.searchQuery = "";
      clearBtn.hidden = true;
      searchInput.focus();
      applyRegistryFilters();
    });
  }

  // Registry type filter pills
  document.querySelectorAll("#registry-type-filters .filter-pill").forEach((pill) => {
    pill.addEventListener("click", () => {
      state.registryFilter = pill.getAttribute("data-filter") || "all";
      updateRegistryFilterPillUI(state.registryFilter);
      applyRegistryFilters();
    });
  });

  // Page filter select
  const pageFilter = document.getElementById("page-filter");
  if (pageFilter) {
    pageFilter.addEventListener("change", () => {
      state.pageFilter = pageFilter.value;
      applyRegistryFilters();
    });
  }

  // Show all toggle
  const toggleAllBtn = document.getElementById("toggle-show-all");
  if (toggleAllBtn) {
    toggleAllBtn.addEventListener("click", () => {
      state.showAll = !state.showAll;
      renderRegistryTable();
    });
  }

  // Copy shareable search link
  const copySearchBtn = document.getElementById("copy-search-link");
  if (copySearchBtn) {
    copySearchBtn.addEventListener("click", () => {
      copyToClipboard(buildShareableRegistryUrl(), "Enlace de búsqueda copiado al portapapeles.");
    });
  }

  // CSV export
  const exportBtn = document.getElementById("export-csv");
  if (exportBtn) {
    exportBtn.addEventListener("click", exportFilteredCsv);
  }

  // Drawer controls
  const closeBtn = document.getElementById("drawer-close");
  const backdrop = document.getElementById("drawer-backdrop");
  const drawerCopyLinkBtn = document.getElementById("drawer-copy-link");
  const drawerCopyCitationBtn = document.getElementById("drawer-copy-citation");
  const prevBtn = document.getElementById("drawer-prev");
  const nextBtn = document.getElementById("drawer-next");

  if (closeBtn) closeBtn.addEventListener("click", closeDossierDrawer);
  if (backdrop) backdrop.addEventListener("click", closeDossierDrawer);
  if (prevBtn) prevBtn.addEventListener("click", () => stepDrawer(-1));
  if (nextBtn) nextBtn.addEventListener("click", () => stepDrawer(1));

  if (drawerCopyLinkBtn) {
    drawerCopyLinkBtn.addEventListener("click", () => {
      if (!state.activeDrawerNumber) return;
      const url = new URL(CANONICAL_URL);
      url.hash = `registro-${state.activeDrawerNumber}`;
      copyToClipboard(url.toString(), `Enlace al expediente N.° ${state.activeDrawerNumber} copiado.`);
    });
  }

  if (drawerCopyCitationBtn) {
    drawerCopyCitationBtn.addEventListener("click", () => {
      const dossier = state.dossiersByNumber.get(state.activeDrawerNumber);
      if (!dossier) return;
      const citation = `${dossier.displayName} (${dossier.officialName}, ${dossier.docId}) — N.° ${dossier.gazetteNumber}, pág. ${dossier.page}, Gaceta Oficial N.° 7.110 Extraordinaria / Decreto N.° 5.476 (14 dic. 2026). ${CANONICAL_URL}#registro-${dossier.gazetteNumber}`;
      copyToClipboard(citation, "Cita oficial copiada al portapapeles.");
    });
  }

  // Global keyboard shortcuts: Escape, Focus Trap, ArrowLeft/Right in drawer, '/' for search
  document.addEventListener("keydown", (event) => {
    if (state.activeDrawerNumber !== null) {
      if (event.key === "Escape") {
        closeDossierDrawer();
        return;
      }
      if (event.key === "ArrowLeft") {
        event.preventDefault();
        stepDrawer(-1);
        return;
      }
      if (event.key === "ArrowRight") {
        event.preventDefault();
        stepDrawer(1);
        return;
      }
      if (event.key === "Tab") {
        const drawer = document.getElementById("dossier-drawer");
        if (!drawer) return;
        const focusable = getFocusableElements(drawer);
        if (!focusable.length) return;
        const first = focusable[0];
        const last = focusable[focusable.length - 1];
        if (event.shiftKey && (document.activeElement === first || document.activeElement === drawer)) {
          event.preventDefault();
          last.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault();
          first.focus();
        }
      }
      return;
    }

    const activeTag = document.activeElement ? document.activeElement.tagName : "";
    const inField = activeTag === "INPUT" || activeTag === "TEXTAREA" || activeTag === "SELECT";
    if (event.key === "/" && !inField && !event.ctrlKey && !event.metaKey && !event.altKey) {
      event.preventDefault();
      const target = document.getElementById("registry-search");
      if (target) {
        target.scrollIntoView({ behavior: "smooth", block: "center" });
        target.focus({ preventScroll: true });
      }
    }
  });
}

function hydrateStats() {
  if (state.sourceMeta && state.sourceMeta.countsByDocType) {
    const c = state.sourceMeta.countsByDocType;
    const totalDossiers = state.dossiers.length;
    const map = {
      "stat-total": formatNumberEs(state.sourceMeta.totalCount),
      "stat-v": formatNumberEs(c.V),
      "stat-p": formatNumberEs(c.PASAPORTE),
      "stat-cc": formatNumberEs(c.CC),
      "stat-e": formatNumberEs(c.E),
      "stat-dossiers": formatNumberEs(totalDossiers),
      "nav-dossier-count": String(totalDossiers),
      "lead-dossier-count": `${totalDossiers} expedientes públicos documentados`,
      "pill-documented": `Con expediente (${totalDossiers})`,
    };
    for (const [id, text] of Object.entries(map)) {
      const node = document.getElementById(id);
      if (node) node.textContent = text;
    }
  }
}

function renderLoadError(message) {
  const targets = ["registry-count", "dossier-list", "decree-folio", "charge-bars"];
  for (const id of targets) {
    const node = document.getElementById(id);
    if (!node) continue;
    node.textContent = "";
    const wrap = el("div", { className: "empty-state" });
    wrap.appendChild(el("strong", null, "No se pudieron cargar los datos"));
    wrap.appendChild(el("span", null, `${message} Verifique su conexión o intente recargar.`));
    const actions = el("div", { className: "empty-actions" });
    const retryBtn = el("button", { type: "button", className: "btn btn--secondary" }, "Reintentar carga");
    retryBtn.addEventListener("click", loadArchiveData);
    actions.appendChild(retryBtn);
    wrap.appendChild(actions);
    node.appendChild(wrap);
  }
}

async function loadArchiveData() {
  try {
    const [beneficiariesRes, dossiersRes, decreeRes] = await Promise.all([
      fetch("data/beneficiaries.json"),
      fetch("data/documented_cases.json"),
      fetch("data/decree.json"),
    ]);

    if (!beneficiariesRes.ok || !dossiersRes.ok || !decreeRes.ok) {
      throw new Error("El servidor no devolvió los archivos JSON esperados.");
    }

    const beneficiariesPayload = await beneficiariesRes.json();
    const dossiersPayload = await dossiersRes.json();
    const decreePayload = await decreeRes.json();

    state.sourceMeta = beneficiariesPayload.source;
    state.beneficiaries = beneficiariesPayload.entries.map((entry) => ({
      ...entry,
      _normName: normalizeText(entry.name),
      _normDoc: normalizeText(entry.docId),
      _compactDoc: normalizeText(entry.docId).replace(/[.\-\s]/g, ""),
      _numStr: String(entry.n),
    }));
    state.dossiers = dossiersPayload.cases;
    state.decree = decreePayload;

    state.categoriesById.clear();
    state.dossiersByNumber.clear();
    for (const cat of dossiersPayload.categories || []) {
      state.categoriesById.set(cat.id, cat.label);
    }
    for (const item of state.dossiers) {
      state.dossiersByNumber.set(item.gazetteNumber, item);
    }

    hydrateStats();
    renderChargeChart();
    renderDossierList();
    applyRegistryFilters();
    renderDecreeFolio();
    handleInitialUrlState();
  } catch (err) {
    const msg =
      err instanceof Error ? err.message : "Error inesperado al cargar los datos.";
    renderLoadError(msg);
  }
}

function init() {
  bindEvents();
  initScrollSpyAndBackToTop();
  loadArchiveData();
}

document.addEventListener("DOMContentLoaded", init);
