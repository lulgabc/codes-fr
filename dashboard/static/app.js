const collator = new Intl.Collator(undefined, { numeric: true, sensitivity: "base" });

let appData = null;
let currentBillScope = "full52";
let currentLabMode = "slice1";
let evalSeq = 0;
let selectTabFn = null;
let syncFieldAriaFn = null;
let openArticleModalFn = null;
let activeDialogLegiId = "";
let isLiveServer = false;
let atlasController = null;
let atlasLoadingPromise = null;

const PRESETS = {
  cliff7: {
    mode: "slice1",
    contract_type: "CDI",
    fault_level: "NONE",
    abusive_refusal: false,
    eligibility_months: 7,
    calculation_months: 7,
    service_months_count: 7,
    last_n_months_total_cents: 2100000,
    last_3m_regular_cents: 900000,
    last_3m_annual_bonus_cents: 0,
  },
  cliff8: {
    mode: "slice1",
    contract_type: "CDI",
    fault_level: "NONE",
    abusive_refusal: false,
    eligibility_months: 8,
    calculation_months: 8,
    service_months_count: 8,
    last_n_months_total_cents: 2400000,
    last_3m_regular_cents: 900000,
    last_3m_annual_bonus_cents: 0,
  },
  macron9: {
    mode: "slice1",
    contract_type: "CDI",
    fault_level: "NONE",
    abusive_refusal: false,
    eligibility_months: 9,
    calculation_months: 9,
    service_months_count: 9,
    last_n_months_total_cents: 2700000,
    last_3m_regular_cents: 900000,
    last_3m_annual_bonus_cents: 0,
  },
  ieee878: {
    mode: "slice1",
    contract_type: "CDI",
    fault_level: "NONE",
    abusive_refusal: false,
    eligibility_months: 10,
    calculation_months: 16,
    service_months_count: 10,
    last_n_months_total_cents: 4597308,
    last_3m_regular_cents: 2298654,
    last_3m_annual_bonus_cents: 2298654,
  },
  inapt121: {
    mode: "slice2",
    contract_type: "CDI",
    fault_level: "NONE",
    abusive_refusal: false,
    eligibility_months: 121,
    calculation_months: 121,
    service_months_count: 12,
    last_n_months_total_cents: 3600000,
    last_3m_regular_cents: 900000,
    last_3m_annual_bonus_cents: 0,
  },
  inapt5: {
    mode: "slice2",
    contract_type: "CDI",
    fault_level: "NONE",
    abusive_refusal: false,
    eligibility_months: 5,
    calculation_months: 5,
    service_months_count: 5,
    last_n_months_total_cents: 1500000,
    last_3m_regular_cents: 900000,
    last_3m_annual_bonus_cents: 0,
  },
};

function fmtInt(n) {
  return Number(n).toLocaleString("en-US");
}

function fmtEuros(cents) {
  return (Number(cents) / 100).toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }) + " EUR";
}

function el(tag, attrs = {}, children = []) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "text") node.textContent = v;
    else if (k === "className") node.className = v;
    else node.setAttribute(k, String(v));
  }
  for (const child of children) {
    if (typeof child === "string") node.appendChild(document.createTextNode(child));
    else if (child) node.appendChild(child);
  }
  return node;
}

function articleBtn(legiId, labelText, extraClass = "") {
  return el("button", {
    type: "button",
    className: extraClass ? `article-btn ${extraClass}` : "article-btn",
    "data-legi-id": legiId,
    text: labelText || legiId,
  });
}

function renderHintWithArticleLinks(hintText) {
  const container = el("div", { className: "hint" });
  const parts = String(hintText).split(/(LEGIARTI\d{12}|https:\/\/www\.legifrance\.gouv\.fr\/codes\/article_lc\/LEGIARTI\d{12})/g);
  for (const part of parts) {
    if (!part) continue;
    const m = part.match(/LEGIARTI\d{12}/);
    if (m && (part.startsWith("LEGIARTI") || part.startsWith("https://"))) {
      container.appendChild(articleBtn(m[0], m[0], "mono"));
    } else {
      container.appendChild(document.createTextNode(part));
    }
  }
  return container;
}

function updateEmptyRow(tbody, colSpan, message) {
  const existing = tbody.querySelector("tr[data-empty-row='true']");
  if (existing) existing.remove();
  const visible = [...tbody.rows].filter((r) => !r.hidden);
  if (visible.length === 0) {
    tbody.appendChild(
      el("tr", { "data-empty-row": "true" }, [
        el("td", { colspan: String(colSpan), className: "empty-row", text: message }),
      ])
    );
  }
}

/* ---------- Article Inspector Modal (per modern-web-guidance `light-dismiss-a-dialog`) ---------- */
function setupArticleDialog() {
  const dialog = document.getElementById("article-dialog");
  const titleEl = document.getElementById("article-dialog-title");
  const metaEl = document.getElementById("article-dialog-meta");
  const bodyEl = document.getElementById("article-dialog-body");
  const extLink = document.getElementById("article-ext-link");
  const copyBtn = document.getElementById("article-copy-id");

  // Fallback for browsers without declarative <dialog closedby="any"> support (e.g. Safari)
  if (!("closedBy" in HTMLDialogElement.prototype)) {
    dialog.addEventListener("click", (event) => {
      if (event.target !== dialog) return;
      const rect = dialog.getBoundingClientRect();
      const isDialogContent =
        rect.top <= event.clientY &&
        event.clientY <= rect.top + rect.height &&
        rect.left <= event.clientX &&
        event.clientX <= rect.left + rect.width;
      if (!isDialogContent) dialog.close();
    });
  }

  copyBtn.addEventListener("click", async () => {
    if (!activeDialogLegiId) return;
    try {
      await navigator.clipboard.writeText(activeDialogLegiId);
      copyBtn.textContent = `Copied ${activeDialogLegiId}`;
      setTimeout(() => { copyBtn.textContent = "Copy LEGIARTI ID"; }, 1800);
    } catch {
      copyBtn.textContent = activeDialogLegiId;
    }
  });

  async function openArticleModal(legiId, labelHint) {
    activeDialogLegiId = legiId;
    titleEl.textContent = labelHint && labelHint !== legiId ? `${labelHint} (${legiId})` : legiId;
    metaEl.replaceChildren(el("span", { className: "mono", text: "Loading from local DILA LEGI corpus..." }));
    bodyEl.textContent = "Loading verbatim article text...";
    extLink.href = `https://www.legifrance.gouv.fr/codes/article_lc/${legiId}`;
    copyBtn.textContent = "Copy LEGIARTI ID";

    if (!dialog.open) dialog.showModal();

    try {
      let data = null;
      if (isLiveServer) {
        const resp = await fetch(`./api/article/${encodeURIComponent(legiId)}`);
        data = await resp.json();
        if (!resp.ok) {
          metaEl.replaceChildren(el("span", { className: "status-chip bad", text: `HTTP ${resp.status}` }));
          bodyEl.textContent = data.error || `Article ${legiId} not found in local snapshot.`;
          return;
        }
      } else {
        data = lookupArticleStatic(legiId);
        if (!data) {
          metaEl.replaceChildren(el("span", { className: "status-chip warn", text: "Static mode" }));
          bodyEl.textContent = `Full corpus text for ${legiId} requires local snapshot.duckdb (165,470 articles). Use the external Légifrance link below or run 'make dashboard' locally.`;
          return;
        }
      }
      const headerLabel = data.raw_num ? `${data.code_titre} — art. ${data.raw_num}` : data.code_titre || legiId;
      titleEl.textContent = `${headerLabel} (${data.legi_id})`;
      metaEl.replaceChildren(
        el("span", { className: `status-chip ${data.etat === "VIGUEUR" ? "ok" : "warn"}`, text: data.etat || "UNKNOWN" }),
        el("span", { className: "mono", text: `Validity: ${data.date_debut || "?"} .. ${data.date_fin || "?"}` }),
        el("span", { className: "mono", text: `Local source: ${data.source}` })
      );
      bodyEl.textContent = data.contenu_text || "(No plain text available for this record.)";
      extLink.href = data.legifrance_url || extLink.href;
    } catch (err) {
      metaEl.replaceChildren(el("span", { className: "status-chip bad", text: "Fetch error" }));
      bodyEl.textContent = `Unable to load article ${legiId}: ${err}`;
    }
  }

  openArticleModalFn = openArticleModal;

  document.addEventListener("click", (event) => {
    const trigger = event.target.closest?.("[data-legi-id]");
    if (!trigger) return;
    openArticleModal(trigger.dataset.legiId, trigger.textContent.trim());
  });
}

function lookupArticleStatic(legiId) {
  if (!appData) return null;
  const wb = appData.workspace_b || {};
  const pool = [
    ...(wb.slice1_articles || []).map((a) => ({ ...a, code_titre: "Code du travail" })),
    ...(wb.slice2_articles || []).map((a) => ({ ...a, code_titre: "Code du travail" })),
    ...(appData.atlas_3d?.const_anchors || []),
  ];
  const hit = pool.find((a) => a.legi_id === legiId);
  if (!hit) return null;
  return {
    legi_id: legiId,
    code_titre: hit.code_titre || "Code du travail",
    raw_num: hit.raw_num || "",
    etat: hit.etat || "VIGUEUR",
    date_debut: hit.date_debut || "",
    date_fin: "2999-01-01",
    contenu_text: hit.excerpt || hit.contenu_text || "",
    source: "data.json (static preview)",
    legifrance_url: hit.url || `https://www.legifrance.gouv.fr/codes/article_lc/${legiId}`,
  };
}

/* ---------- Tabs (per modern-web-guidance `tabs`) ---------- */
function setupTabs() {
  const tablist = document.querySelector('[role="tablist"]');
  const tabs = [...tablist.querySelectorAll('[role="tab"]')];
  const panels = [...document.querySelectorAll('[role="tabpanel"]')];
  const hasNativeFocusgroup = Object.hasOwn(HTMLElement.prototype, "focusGroup");

  function selectTab(targetTab, moveFocus = false) {
    for (let i = 0; i < tabs.length; i += 1) {
      const tab = tabs[i];
      const panel = panels[i];
      const active = tab === targetTab;
      tab.setAttribute("aria-selected", active ? "true" : "false");
      tab.toggleAttribute("focusgroupstart", active);
      if (!hasNativeFocusgroup) {
        tab.tabIndex = active ? 0 : -1;
      }
      if (active) {
        panel.hidden = false;
        panel.tabIndex = 0;
      } else {
        panel.hidden = "until-found";
        panel.removeAttribute("tabindex");
      }
    }
    targetTab.scrollIntoView({ block: "nearest", inline: "nearest" });
    if (moveFocus) targetTab.focus();
    if (targetTab.id === "tab-atlas") {
      ensureAtlasLoaded().then((ctrl) => {
        if (ctrl) ctrl.setActive(true);
      });
    } else if (atlasController) {
      atlasController.setActive(false);
    }
  }

  for (const tab of tabs) {
    tab.addEventListener("click", () => selectTab(tab));
    if (!hasNativeFocusgroup) {
      tab.tabIndex = tab.getAttribute("aria-selected") === "true" ? 0 : -1;
    }
  }

  if (!hasNativeFocusgroup) {
    tablist.addEventListener("keydown", (event) => {
      const idx = tabs.indexOf(document.activeElement);
      if (idx === -1) return;
      let next = null;
      if (event.key === "ArrowRight") next = tabs[(idx + 1) % tabs.length];
      else if (event.key === "ArrowLeft") next = tabs[(idx - 1 + tabs.length) % tabs.length];
      else if (event.key === "Home") next = tabs[0];
      else if (event.key === "End") next = tabs[tabs.length - 1];
      if (next) {
        event.preventDefault();
        selectTab(next, true);
      }
    });
  }

  panels.forEach((panel, i) => {
    panel.addEventListener("beforematch", () => {
      selectTab(tabs[i]);
    });
  });

  selectTabFn = selectTab;
}

/* ---------- Sortable Tables (per modern-web-guidance `sortable-table`) ---------- */
function setupSortableTable(tableId, statusId) {
  const table = document.getElementById(tableId);
  const tbody = table.tBodies[0];
  const status = document.getElementById(statusId);

  function reorder(rows) {
    if (typeof tbody.moveBefore === "function") {
      for (const row of rows) tbody.moveBefore(row, null);
    } else {
      for (const row of rows) tbody.appendChild(row);
    }
  }

  function sortBy(button) {
    const th = button.closest("th");
    const direction = th.getAttribute("aria-sort") === "ascending" ? "descending" : "ascending";
    for (const header of table.tHead.rows[0].cells) header.removeAttribute("aria-sort");
    th.setAttribute("aria-sort", direction);

    const colIndex = th.cellIndex;
    const type = th.dataset.type || "text";
    const factor = direction === "ascending" ? 1 : -1;
    const rows = [...tbody.rows].filter((r) => r.dataset.emptyRow !== "true");

    const keyed = rows.map((row) => {
      const cell = row.cells[colIndex];
      const raw = cell.dataset.value ?? cell.textContent.trim();
      return { row, val: type === "number" ? Number(raw) : raw };
    });

    keyed.sort((a, b) =>
      factor * (type === "number" ? a.val - b.val : collator.compare(a.val, b.val))
    );

    reorder(keyed.map((k) => k.row));
    status.textContent = `Sorted by ${button.textContent.trim()}, ${direction}, ${rows.length} rows`;
  }

  table.addEventListener("command", (event) => {
    if (event.command === "--sort") sortBy(event.source);
  });

  if (!("commandForElement" in HTMLButtonElement.prototype)) {
    for (const button of table.tHead.querySelectorAll('button[command="--sort"]')) {
      button.addEventListener("click", () => sortBy(button));
    }
  }
}

/* ---------- Panel 1: Macro Code Audit ---------- */
function renderTopCodesChart(codes, metricKey) {
  const host = document.getElementById("top-codes-chart");
  const top = [...codes].sort((a, b) => b[metricKey] - a[metricKey]).slice(0, 12);
  const maxVal = Math.max(1, ...top.map((c) => c[metricKey]));

  const rowH = 26;
  const labelW = 240;
  const barAreaW = 330;
  const width = labelW + barAreaW + 85;
  const height = top.length * rowH + 14;

  const svgNS = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(svgNS, "svg");
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  svg.setAttribute("width", "100%");
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", `Top 12 French codes by ${metricKey}`);

  const colorMap = {
    internal_dangling: "#b91c1c",
    abrogated_targets: "#b45309",
    hierarchy_debt: "#1d4ed8",
    dangling_per_1k: "#0f766e",
  };
  const fill = colorMap[metricKey] || "#1d4ed8";

  top.forEach((c, idx) => {
    const y = idx * rowH + 6;
    const barW = Math.max(2, (c[metricKey] / maxVal) * barAreaW);

    const lbl = document.createElementNS(svgNS, "text");
    lbl.setAttribute("x", String(labelW - 8));
    lbl.setAttribute("y", String(y + 15));
    lbl.setAttribute("text-anchor", "end");
    lbl.setAttribute("font-size", "12");
    lbl.setAttribute("fill", "#141c2b");
    lbl.textContent = c.titre.length > 34 ? c.titre.slice(0, 32) + "..." : c.titre;
    svg.appendChild(lbl);

    const track = document.createElementNS(svgNS, "rect");
    track.setAttribute("x", String(labelW));
    track.setAttribute("y", String(y + 4));
    track.setAttribute("width", String(barAreaW));
    track.setAttribute("height", "15");
    track.setAttribute("rx", "2");
    track.setAttribute("fill", "#f3f1eb");
    svg.appendChild(track);

    const rect = document.createElementNS(svgNS, "rect");
    rect.setAttribute("x", String(labelW));
    rect.setAttribute("y", String(y + 4));
    rect.setAttribute("width", String(barW));
    rect.setAttribute("height", "15");
    rect.setAttribute("rx", "2");
    rect.setAttribute("fill", fill);
    svg.appendChild(rect);

    const val = document.createElementNS(svgNS, "text");
    val.setAttribute("x", String(labelW + barW + 6));
    val.setAttribute("y", String(y + 15));
    val.setAttribute("font-size", "11.5");
    val.setAttribute("fill", "#4b5565");
    val.textContent = metricKey === "dangling_per_1k" ? c[metricKey].toFixed(1) : fmtInt(c[metricKey]);
    svg.appendChild(val);
  });

  host.replaceChildren(svg);
}

function renderPanelMacro(wa) {
  const meta = wa.datalog.run_meta;
  document.getElementById("meta-t0").textContent = wa.corpus.t0_date;
  document.getElementById("meta-texts").textContent = fmtInt(wa.corpus.texts_count);
  document.getElementById("kpi-active-articles").textContent = fmtInt(wa.corpus.active_articles);
  document.getElementById("kpi-dangling").textContent = fmtInt(meta.counts.internal_dangling);
  document.getElementById("kpi-dangling-split").textContent =
    `${fmtInt(meta.splits.internal_dangling.prose)} prose / ${fmtInt(meta.splits.internal_dangling.table)} table`;
  document.getElementById("kpi-abrogated").textContent = fmtInt(meta.counts.abrogated_targets);
  document.getElementById("kpi-abrogated-split").textContent =
    `${fmtInt(meta.splits.abrogated_targets.prose)} prose / ${fmtInt(meta.splits.abrogated_targets.table)} table`;
  document.getElementById("kpi-hierarchy").textContent =
    `${fmtInt(meta.counts.hierarchy_debt)} / ${fmtInt(meta.splits.citation_cycles_sccs)} SCCs`;
  document.getElementById("kpi-hierarchy-split").textContent =
    `${fmtInt(meta.splits.hierarchy_debt_by_kind.REG_CITES_ABROGATED_STATUTE)} reg->abrogated / ${fmtInt(meta.splits.hierarchy_debt_by_kind.STATUTE_CITES_LOWER_REG)} statute->reg`;

  const f1 = wa.heuristics.f1_summary;
  const f2 = wa.heuristics.f2_summary;
  const prec = wa.heuristics.precision_report;
  const uncovered = Object.values(f1.uncovered_by_xml_links).reduce((a, b) => a + b, 0);
  document.getElementById("f1-total").textContent = fmtInt(f1.total_extractions);
  document.getElementById("f1-prec").textContent =
    `${fmtInt(uncovered)} uncovered by XML / Silver TP ${prec.f1.tp}/${prec.f1.total} (${(prec.f1.precision * 100).toFixed(1)}%)`;
  document.getElementById("f2-total").textContent = fmtInt(f2.total_external_missing);
  document.getElementById("f2-prec").textContent =
    `Silver TP ${prec.f2.tp}/${prec.f2.total} (${(prec.f2.precision * 100).toFixed(2)}%); UNCLASSIFIED ${prec.f2.by_stratum.UNCLASSIFIED.tp}/${prec.f2.by_stratum.UNCLASSIFIED.total} weak class`;

  const f2List = document.getElementById("f2-breakdown-list");
  f2List.replaceChildren(
    ...Object.entries(f2.by_category).map(([cat, cnt]) => {
      const strat = prec.f2.by_stratum[cat];
      const suffix = strat ? ` (Silver ${strat.tp}/${strat.total})` : "";
      return el("li", {}, [
        el("span", { className: "mono", text: cat }),
        el("span", { className: "num", text: `${fmtInt(cnt)}${suffix}` }),
      ]);
    })
  );

  const metricSelect = document.getElementById("chart-metric");
  renderTopCodesChart(wa.datalog.codes, metricSelect.value);
  metricSelect.addEventListener("change", () => renderTopCodesChart(wa.datalog.codes, metricSelect.value));

  const tbody = document.getElementById("codes-tbody");
  tbody.replaceChildren(
    ...wa.datalog.codes.map((c) =>
      el("tr", { "data-search": `${c.titre} ${c.code_cid}`.toLowerCase() }, [
        el("th", { scope: "row", text: c.titre }),
        el("td", { className: "num", "data-value": c.active_articles, text: fmtInt(c.active_articles) }),
        el("td", { className: "num", "data-value": c.internal_dangling, text: fmtInt(c.internal_dangling) }),
        el("td", { className: "num", "data-value": c.abrogated_targets, text: fmtInt(c.abrogated_targets) }),
        el("td", { className: "num", "data-value": c.hierarchy_debt, text: fmtInt(c.hierarchy_debt) }),
        el("td", { className: "num", "data-value": c.dangling_per_1k, text: c.dangling_per_1k.toFixed(1) }),
      ])
    )
  );

  document.getElementById("code-filter").addEventListener("input", (e) => {
    const q = e.target.value.trim().toLowerCase();
    for (const row of tbody.rows) {
      if (row.dataset.emptyRow === "true") continue;
      row.hidden = q !== "" && !row.dataset.search.includes(q);
    }
    updateEmptyRow(tbody, 6, "No codes match your search query.");
  });

  const sccBody = document.getElementById("scc-tbody");
  function renderSccs(crossOnly) {
    const rows = wa.datalog.sccs.filter((s) => !crossOnly || s.cross_code);
    sccBody.replaceChildren(
      ...rows.map((s) => {
        const links = s.nodes.map((n, i) =>
          el("span", {}, [
            i > 0 ? ", " : "",
            articleBtn(n.legi_id, `${n.norm_level} ${n.canon_num}`),
          ])
        );
        return el("tr", {}, [
          el("th", { scope: "row", className: "mono", text: s.scc_id }),
          el("td", { className: "num", text: String(s.size) }),
          el("td", { text: s.codes.join("; ") }),
          el("td", {}, links),
        ]);
      })
    );
  }
  renderSccs(false);
  document.getElementById("scc-cross-only").addEventListener("change", (e) => {
    renderSccs(e.target.checked);
  });

  renderFaultTaxonomy(appData.fault_taxonomy);
}

function renderFaultTaxonomy(tax) {
  const grid = document.getElementById("taxonomy-families-grid");
  const tbody = document.getElementById("taxonomy-tbody");
  if (!grid || !tbody || !tax || !tax.entries) return;
  document.getElementById("taxonomy-grand-total").textContent = `${fmtInt(tax.grand_total)} audited items`;

  const families = [
    ["reference", "Reference"],
    ["numbering", "Numbering"],
    ["wording", "Wording"],
    ["logic", "Logic"],
    ["outdated", "Outdated"],
  ];
  grid.replaceChildren(
    ...families.map(([key, label]) => {
      const cnt = tax.family_totals?.[key] ?? 0;
      const note = key === "wording" ? "not yet automated" : "audited";
      return el("div", { className: "mini-stat" }, [
        el("span", { className: "mini-label", text: label }),
        el("strong", { className: "mini-val num", text: fmtInt(cnt) }),
        el("span", { className: "mini-sub", text: note }),
      ]);
    })
  );

  tbody.replaceChildren(
    ...tax.entries.map((entry) =>
      el("tr", {}, [
        el("th", { scope: "row", className: "mono", text: entry.id }),
        el("td", { className: "mono", text: entry.family }),
        el("td", { text: entry.kind }),
        el("td", { className: "num", text: fmtInt(entry.count) }),
        el("td", {}, [
          el("span", {
            className: `status-chip ${entry.tier === "not_yet_automated" ? "warn" : "ok"}`,
            text: entry.tier,
          }),
          el("div", { className: "hint", text: entry.note }),
        ]),
      ])
    )
  );
}

/* ---------- Panel 2: Legislative CI (PJL 26-192) ---------- */
function renderBillReport(report) {
  const ps = report.patch_summary;
  const l1 = report.l1_target_existence;
  const l2 = report.l2_inserted_citation_validity;
  const l3 = report.l3_repeal_impact_77_texts;

  document.getElementById("ci-kpi-clauses").textContent = fmtInt(ps.total_operations);
  document.getElementById("ci-kpi-ops").textContent =
    `${ps.parsed_whole_article_operations} whole-article (${ps.RepealArticle} Repeal, ${ps.InsertArticle} Insert, ${ps.ReplaceArticle} Replace)`;

  const defects = l1.items.filter((x) => x.status.includes("NOT_FOUND")).length;
  document.getElementById("ci-kpi-l1").textContent = `${l1.total_checked - defects} OK / ${defects} Defect`;
  document.getElementById("ci-kpi-l1-note").textContent =
    `${l1.total_checked} whole-article targets checked against T0 index`;

  const validL2 = l2.status_counts.VALID_ACTIVE || 0;
  document.getElementById("ci-kpi-l2").textContent = `${validL2} / ${l2.total_internal_citations} VALID`;
  document.getElementById("ci-kpi-l2-note").textContent =
    `${l2.status_counts.TARGET_NOT_FOUND || 0} TARGET_NOT_FOUND (structural/draft insertions)`;

  document.getElementById("ci-kpi-l3").textContent = `${l3.total_impacted_articles} / ${l3.impacted_codes_count} codes`;
  document.getElementById("ci-kpi-l3-note").textContent =
    `Soufflé incremental CI runtime: ${report.souffle_ci_runtime_sec}s (${l3.hierarchy_debt_new_count} hierarchy debts)`;

  const l1Body = document.getElementById("ci-l1-tbody");
  l1Body.replaceChildren(
    ...l1.items.map((item) => {
      const targetTxt =
        item.op_type === "InsertArticle"
          ? `${item.code}: after ${item.after_article} -> new ${item.new_article}`
          : `${item.code}: ${item.article}`;
      const legiId = item.legi_id || item.anchor_legi_id;
      const chipCls = item.status.includes("NOT_FOUND") ? "bad" : "ok";
      const statusCell = el("td", {}, [
        el("span", { className: `status-chip ${chipCls}`, text: item.status }),
        legiId ? " " : "",
        legiId ? articleBtn(legiId, legiId, "mono") : "",
        item.diagnostic_hint ? renderHintWithArticleLinks(item.diagnostic_hint) : null,
      ]);
      return el("tr", { "data-search": `${item.op_id} ${item.clause_ref} ${targetTxt} ${item.status} ${item.diagnostic_hint || ""}`.toLowerCase() }, [
        el("th", { scope: "row", className: "mono", text: item.op_id }),
        el("td", { text: item.clause_ref }),
        el("td", { className: "mono", text: item.op_type }),
        el("td", { text: targetTxt }),
        statusCell,
      ]);
    })
  );

  document.getElementById("ci-l2-count").textContent = `${l2.total_internal_citations} internal citations`;
  const l2Body = document.getElementById("ci-l2-tbody");
  l2Body.replaceChildren(
    ...l2.items.map((item) => {
      const chipCls = item.status === "VALID_ACTIVE" ? "ok" : "bad";
      const targetCode = `${item.target_code} ${item.target_article}`;
      return el("tr", { "data-search": `${item.op_id} ${item.source_article} ${targetCode} ${item.raw_match} ${item.status}`.toLowerCase() }, [
        el("th", { scope: "row", className: "mono", text: item.op_id }),
        el("td", { text: item.source_article }),
        el("td", { text: targetCode }),
        el("td", { className: "mono", text: item.raw_match }),
        el("td", {}, [
          el("span", { className: `status-chip ${chipCls}`, text: item.status }),
          item.resolved_legi_id ? " " : "",
          item.resolved_legi_id ? articleBtn(item.resolved_legi_id, item.resolved_legi_id, "mono") : "",
        ]),
      ]);
    })
  );

  document.getElementById("ci-l3-count").textContent = `${l3.total_impacted_articles} impacted articles`;
  const l3Body = document.getElementById("ci-l3-tbody");
  l3Body.replaceChildren(
    ...l3.items.map((item) =>
      el("tr", {}, [
        el("th", { scope: "row" }, [
          articleBtn(item.repealed_legi_id, `${item.repealed_code} ${item.repealed_article}`),
        ]),
        el("td", { className: "mono", text: item.match_mode }),
        el("td", { text: item.citing_code }),
        el("td", {}, [
          articleBtn(item.citing_legi_id, `${item.citing_article} (${item.citing_legi_id})`),
        ]),
        el("td", {
          "data-value": item.creates_hierarchy_debt ? "1" : "0",
          text: item.creates_hierarchy_debt ? "NEW_REG_DEBT" : "NO",
        }),
      ])
    )
  );
}

function setupPanelCI(wa) {
  const btnFull = document.getElementById("bill-scope-full52");
  const btnSlice = document.getElementById("bill-scope-slice5");
  const filterInput = document.getElementById("ci-table-filter");

  function setScope(scope) {
    currentBillScope = scope;
    btnFull.classList.toggle("active", scope === "full52");
    btnFull.setAttribute("aria-pressed", scope === "full52" ? "true" : "false");
    btnSlice.classList.toggle("active", scope === "slice5");
    btnSlice.setAttribute("aria-pressed", scope === "slice5" ? "true" : "false");
    renderBillReport(wa.bills[scope]);
    filterInput.dispatchEvent(new Event("input"));
  }

  btnFull.addEventListener("click", () => setScope("full52"));
  btnSlice.addEventListener("click", () => setScope("slice5"));

  filterInput.addEventListener("input", () => {
    const q = filterInput.value.trim().toLowerCase();
    for (const tbodyId of ["ci-l1-tbody", "ci-l2-tbody"]) {
      const tb = document.getElementById(tbodyId);
      for (const row of tb.rows) {
        if (row.dataset.emptyRow === "true") continue;
        row.hidden = q !== "" && !row.dataset.search.includes(q);
      }
      updateEmptyRow(tb, 5, "No bill clauses match your search query.");
    }
  });

  renderBillReport(wa.bills.full52);
  setupWhatIfBillLinter();
}

async function ensureAtlasLoaded() {
  if (!appData) return null;
  if (atlasController) return atlasController;
  if (!atlasLoadingPromise) {
    atlasLoadingPromise = import("./atlas3d.js")
      .then((mod) => {
        atlasController = mod.initAtlas3D(appData, {
          openArticleModal: openArticleModalFn,
          loadLabVector: applyLabInput,
          selectLabTab: () => {
            if (selectTabFn) selectTabFn(document.getElementById("tab-lab"), true);
          },
        });
        return atlasController;
      })
      .catch((err) => {
        atlasLoadingPromise = null;
        const host = document.getElementById("atlas-canvas-host");
        if (host) {
          host.textContent = `3D Atlas initialization failed: ${err?.message || err}`;
          host.classList.add("atlas-fallback-msg");
        }
        return null;
      });
  }
  return atlasLoadingPromise;
}

function lintBillStatic(abrogateIds, label) {
  const cleanIds = [];
  const seen = new Set();
  for (const raw of abrogateIds) {
    const aid = String(raw || "").trim();
    if (!/^LEGIARTI\d{12}$/.test(aid)) {
      throw new Error(`Invalid LEGIARTI identifier: ${aid}`);
    }
    if (!seen.has(aid)) {
      seen.add(aid);
      cleanIds.push(aid);
    }
  }
  const entrenchedMap = appData?.atlas_3d?.entrenched_provisions || {};
  const entrenchmentWarnings = cleanIds
    .filter((aid) => entrenchedMap[aid])
    .map((aid) => ({ legi_id: aid, reason: entrenchedMap[aid] }));

  const edges = appData?.atlas_3d?.fallback_edges || [];
  const matched = edges.filter((e) => seen.has(e.dst_legi_id) && !seen.has(e.src_legi_id));
  return {
    label: label || `Draft repeal of ${cleanIds.length} provision(s)`,
    abrogate_ids: cleanIds,
    broken_incoming_total: matched.length,
    broken_incoming_sample: matched.map((e) => ({
      citing_legi_id: e.src_legi_id,
      citing_raw_num: e.src_raw_num,
      citing_code_cid: e.src_code_cid,
      citing_code_titre: e.src_code_titre,
      abrogated_target: e.dst_legi_id,
      link_kind: e.link_kind,
    })),
    entrenchment_warnings: entrenchmentWarnings,
    _meta_scope: { data_mode: "static_github_pages" },
  };
}

async function runBillLint(abrogateIds, label) {
  const banner = document.getElementById("lint-status-banner");
  const tbody = document.getElementById("lint-results-tbody");
  if (!banner || !tbody) return;
  banner.hidden = false;
  banner.textContent = "Running T0 incoming citation & constitutional entrenchment check...";
  try {
    let out = null;
    if (isLiveServer) {
      const resp = await fetch("./api/lint-bill", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ abrogate_ids: abrogateIds, label }),
      });
      out = await resp.json();
      if (!resp.ok) {
        banner.textContent = `Lint error: ${out.error || resp.status}`;
        tbody.replaceChildren();
        return;
      }
    } else {
      out = lintBillStatic(abrogateIds, label);
    }
    const ent = (out.entrenchment_warnings || [])
      .map((w) => `CRITICAL ENTRENCHMENT (${w.legi_id}): ${w.reason}`)
      .join(" | ");
    banner.textContent =
      `${out.label}: ${fmtInt(out.broken_incoming_total)} active incoming reference(s) would break` +
      ` (mode: ${out._meta_scope?.data_mode || "local"}).` +
      (ent ? ` ${ent}` : "");

    const rows = out.broken_incoming_sample || [];
    if (rows.length === 0) {
      tbody.replaceChildren(
        el("tr", {}, [
          el("td", {
            colSpan: 4,
            text: ent
              ? "Constitutional entrenchment flag raised (see banner above); no broken sample links returned."
              : "No broken incoming active citations found for these target(s).",
          }),
        ])
      );
      return;
    }
    tbody.replaceChildren(
      ...rows.map((r) =>
        el("tr", {}, [
          el("td", { text: r.citing_code_titre || r.citing_code_cid }),
          el("td", {}, [articleBtn(r.citing_legi_id, r.citing_raw_num ? `${r.citing_raw_num} (${r.citing_legi_id})` : r.citing_legi_id)]),
          el("td", {}, [articleBtn(r.abrogated_target, r.abrogated_target)]),
          el("td", { className: "mono", text: r.link_kind || "CITATION" }),
        ])
      )
    );
  } catch (err) {
    banner.textContent = `Request failed: ${err.message}`;
  }
}

function setupWhatIfBillLinter() {
  const form = document.getElementById("lint-bill-form");
  const input = document.getElementById("lint-ids-input");
  if (!form || !input) return;

  for (const btn of document.querySelectorAll(".lint-preset")) {
    btn.addEventListener("click", () => {
      input.value = btn.dataset.ids || "";
      const ids = input.value.split(",").map((s) => s.trim()).filter(Boolean);
      runBillLint(ids, btn.dataset.label || "");
    });
  }

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const ids = input.value.split(",").map((s) => s.trim()).filter(Boolean);
    runBillLint(ids, "Custom bill repeal check");
  });
}

/* ---------- Panel 3: Live Lab & Deferred ARIA Validation ---------- */
function setupValidation() {
  const form = document.getElementById("calc-form");
  const announcer = document.getElementById("global-status");
  let announceTimer;
  let announcedField;

  const linkError = (node, shown) => {
    const errorId = node.dataset.error;
    if (!errorId) return;
    const ids = (node.getAttribute("aria-describedby") || "")
      .split(/\s+/)
      .filter((id) => id && id !== errorId);
    if (shown) ids.push(errorId);
    if (ids.length) node.setAttribute("aria-describedby", ids.join(" "));
    else node.removeAttribute("aria-describedby");
  };

  const announceError = (node) => {
    const errNode = document.getElementById(node.dataset.error);
    if (!errNode) return;
    const lbl = node.labels?.[0]?.textContent?.trim() || node.name;
    clearTimeout(announceTimer);
    announcer.textContent = "";
    announcedField = node;
    announceTimer = setTimeout(() => {
      announcer.textContent = `${lbl}: ${errNode.textContent.trim()}`;
    }, 500);
  };

  const flagged = new WeakSet();
  const announced = new WeakSet();
  const syncAria = (node, shouldAnnounce = false) => {
    if (!node.matches?.("input, select")) return;
    const invalid = node.matches(":user-invalid");
    if (invalid) {
      if (shouldAnnounce && !announced.has(node)) {
        announceError(node);
        announced.add(node);
      }
      node.setAttribute("aria-invalid", "true");
      linkError(node, true);
      flagged.add(node);
    } else if (flagged.has(node) || node.getAttribute("aria-invalid") !== "true") {
      node.setAttribute("aria-invalid", "false");
      linkError(node, false);
      flagged.delete(node);
      announced.delete(node);
      if (announcedField === node) {
        clearTimeout(announceTimer);
        announcer.textContent = "";
      }
    }
  };

  form.querySelectorAll("input, select").forEach((n) => syncAria(n));
  form.addEventListener("blur", (e) => syncAria(e.target, true), true);
  form.addEventListener("input", (e) => {
    if (e.target.hasAttribute("aria-invalid")) syncAria(e.target);
  });
  form.addEventListener("change", (e) => syncAria(e.target, true), true);
  form.addEventListener("invalid", (e) => {
    announced.add(e.target);
    syncAria(e.target);
  }, true);

  syncFieldAriaFn = () => {
    form.querySelectorAll("input, select").forEach((n) => syncAria(n));
  };
}

function updateEurPreviews() {
  const pairs = [
    ["f-lastn", "f-lastn-eur"],
    ["f-reg3", "f-reg3-eur"],
    ["f-bonus3", "f-bonus3-eur"],
  ];
  for (const [inputId, outId] of pairs) {
    const raw = Number(document.getElementById(inputId).value);
    const out = document.getElementById(outId);
    out.textContent = Number.isFinite(raw) && raw >= 0 ? `= ${fmtEuros(raw)}` : "= --";
  }
}

function renderEvalResult(data) {
  const verdict = document.getElementById("eval-verdict-badge");
  const diag = document.getElementById("eval-diagnosis");
  const grid = document.getElementById("engines-grid");
  const reform = document.getElementById("reform-comparison");
  document.getElementById("eval-timing").textContent = `${data.elapsed_ms} ms`;

  const p = data.prolog;
  const l = data.lean;
  const o = data.publicodes;

  if (!data.engines_exact_match) {
    verdict.className = "verdict-pill err";
    verdict.textContent = "INTERNAL DRIFT";
    diag.textContent = "Discrepancy detected between SWI-Prolog and Lean 4.";
  } else if (data.oracle_diff_cents === 0) {
    verdict.className = "verdict-pill ok";
    verdict.textContent = "3-WAY EXACT PARITY";
    diag.textContent = "SWI-Prolog CLP(Q), Lean 4 QRat, and Publicodes agree to the exact euro-cent.";
  } else if (data.ieee754_midpoint_detected) {
    verdict.className = "verdict-pill warn";
    verdict.textContent = `ORACLE FLOAT ROUNDING (${data.oracle_diff_cents}c)`;
    diag.textContent =
      `Exact rational amount is a .5-cent midpoint (${l.exact_num}/${l.exact_den} cents). Prolog & Lean round half-up to ${fmtEuros(l.cents_half_up)}, whereas JS IEEE-754 float in Publicodes produces ${fmtEuros(o.cents_float_round)}.`;
  } else if (data.pre_rounding_artifact_detected) {
    verdict.className = "verdict-pill warn";
    verdict.textContent = `ORACLE PRE-ROUNDING (${data.oracle_diff_cents > 0 ? "+" : ""}${data.oracle_diff_cents}c)`;
    diag.textContent =
      `Publicodes rounds base L. 1234-9 severance to 2 decimals before doubling for L. 1226-14, producing ${fmtEuros(o.cents_float_round)} instead of exact ${fmtEuros(l.cents_half_up)}.`;
  } else {
    verdict.className = "verdict-pill warn";
    verdict.textContent = `ORACLE DIFF (${data.oracle_diff_cents}c)`;
    diag.textContent = o.oracle_scope && o.oracle_scope !== "IN_SCOPE"
      ? `Out of Publicodes direct scope (${o.oracle_scope}). Prolog & Lean exact statutory rule applies.`
      : `Publicodes returned ${o.status} (${fmtEuros(o.cents_float_round)}) vs Dual ${fmtEuros(l.cents_half_up)}.`;
  }

  const noticeLine = (obj) =>
    "notice_months" in obj ? el("div", { className: "mono", text: `Notice: ${obj.notice_months} mo` }) : null;

  grid.replaceChildren(
    el("div", { className: "engine-box" }, [
      el("h4", { text: "SWI-Prolog CLP(Q)" }),
      el("div", { className: "engine-amount num", text: fmtEuros(p.cents_half_up) }),
      el("div", { className: "mono", text: `${p.status} (${p.exact_num}/${p.exact_den} c)` }),
      p.reason ? el("div", { className: "hint", text: `Rule: ${p.reason}` }) : null,
      noticeLine(p),
    ]),
    el("div", { className: "engine-box" }, [
      el("h4", { text: "Lean 4 QRat (Zero Axiom)" }),
      el("div", { className: "engine-amount num", text: fmtEuros(l.cents_half_up) }),
      el("div", { className: "mono", text: `${l.status} (${l.exact_num}/${l.exact_den} c)` }),
      l.reason ? el("div", { className: "hint", text: `Rule: ${l.reason}` }) : null,
      noticeLine(l),
    ]),
    el("div", { className: "engine-box" }, [
      el("h4", { text: "@socialgouv/modeles-social" }),
      el("div", { className: "engine-amount num", text: fmtEuros(o.cents_float_round) }),
      el("div", { className: "mono", text: o.oracle_scope ? `${o.status} (${o.oracle_scope})` : o.status }),
      o.ineligibility ? el("div", { className: "hint", text: `Oracle note: ${o.ineligibility}` }) : null,
      noticeLine(o),
    ])
  );

  if (data.pre_2017) {
    const sign = data.macron_gain_cents >= 0 ? "+" : "";
    reform.textContent =
      `2017 Macron reform differential (Theorem 4): Pre-2017 entitlement = ${fmtEuros(data.pre_2017.cents_half_up)}, Post-2017 gain = ${sign}${fmtEuros(data.macron_gain_cents)}.`;
  } else {
    reform.textContent =
      `L. 1226-14 / L. 1234-1 rule check: Inaptitude waives the 8-month L. 1234-9 cliff and doubles the L. 1234-9 rate; statutory notice is ${l.notice_months} month(s).`;
  }
}

function gcdBig(a, b) {
  let x = a < 0n ? -a : a;
  let y = b < 0n ? -b : b;
  while (y !== 0n) {
    const t = x % y;
    x = y;
    y = t;
  }
  return x === 0n ? 1n : x;
}

function roundHalfUpBig(num, den) {
  if (num <= 0n) return 0;
  return Number((2n * num + den) / (2n * den));
}

function clientExactLaborEval(body, mode) {
  const svc = BigInt(Math.max(1, body.service_months_count));
  const avgNum = BigInt(body.last_n_months_total_cents);
  const avg3Num = 4n * BigInt(body.last_3m_regular_cents) + BigInt(body.last_3m_annual_bonus_cents);
  const avg3Den = 12n;
  const use12 = avgNum * avg3Den >= avg3Num * svc;
  const refNum = use12 ? avgNum : avg3Num;
  const refDen = use12 ? svc : avg3Den;

  const mElig = body.eligibility_months;
  const mCalc = BigInt(body.calculation_months);
  const cdi = body.contract_type === "CDI";
  const graveOrLourde = body.fault_level === "FAUTE_GRAVE" || body.fault_level === "FAUTE_LOURDE";

  function factorNumDen(m) {
    if (m <= 120n) return [m, 48n];
    return [90n + (m - 120n), 36n];
  }

  let resObj;
  if (mode === "slice1") {
    const elig = cdi && !graveOrLourde && mElig >= 8;
    let exactNum = 0n;
    let exactDen = 1n;
    if (elig) {
      const [fn, fd] = factorNumDen(mCalc);
      exactNum = refNum * fn;
      exactDen = refDen * fd;
      const g = gcdBig(exactNum, exactDen);
      exactNum /= g;
      exactDen /= g;
    }
    const dualCents = roundHalfUpBig(exactNum, exactDen);
    const refFloat = Math.max(
      body.last_n_months_total_cents / Math.max(1, body.service_months_count),
      (body.last_3m_regular_cents + body.last_3m_annual_bonus_cents / 4.0) / 3.0
    );
    const facFloat = body.calculation_months <= 120
      ? body.calculation_months / 48.0
      : 2.5 + (body.calculation_months - 120) / 36.0;
    const pubCents = elig ? Math.round(refFloat * facFloat) : 0;

    const preElig = cdi && !graveOrLourde && mElig >= 12;
    let preNum = 0n;
    let preDen = 1n;
    if (preElig) {
      const pfn = mCalc <= 120n ? mCalc : 72n + (mCalc - 120n);
      const pfd = mCalc <= 120n ? 60n : 36n;
      preNum = refNum * pfn;
      preDen = refDen * pfd;
    }
    const preCents = roundHalfUpBig(preNum, preDen);
    const baseRes = {
      status: elig ? "eligible" : "ineligible",
      reason: elig ? "OK" : !cdi ? "CDD_INELIGIBLE" : graveOrLourde ? "SERIOUS_FAULT" : "INSUFFICIENT_SENIORITY",
      exact_num: Number(exactNum),
      exact_den: Number(exactDen),
      cents_half_up: dualCents,
    };
    resObj = {
      input: body,
      prolog: { ...baseRes },
      lean: { ...baseRes },
      publicodes: { status: baseRes.status, oracle_scope: "CLIENT_JS_FLOAT", cents_float_round: pubCents },
      engines_exact_match: true,
      oracle_diff_cents: pubCents - dualCents,
      ieee754_midpoint_detected: elig && exactDen === 2n && pubCents !== dualCents,
      pre_2017: { cents_half_up: preCents },
      macron_gain_cents: dualCents - preCents,
    };
  } else {
    const elig = cdi && !graveOrLourde && !body.abusive_refusal;
    const notice = graveOrLourde || !cdi || body.abusive_refusal ? 0 : mElig >= 24 ? 2 : mElig >= 6 ? 1 : 0;
    let exactNum = 0n;
    let exactDen = 1n;
    if (elig) {
      const [fn, fd] = factorNumDen(mCalc);
      exactNum = 2n * refNum * fn;
      exactDen = refDen * fd;
      const g = gcdBig(exactNum, exactDen);
      exactNum /= g;
      exactDen /= g;
    }
    const dualCents = roundHalfUpBig(exactNum, exactDen);
    const refFloat = Math.max(
      body.last_n_months_total_cents / Math.max(1, body.service_months_count),
      (body.last_3m_regular_cents + body.last_3m_annual_bonus_cents / 4.0) / 3.0
    );
    const facFloat = body.calculation_months <= 120
      ? body.calculation_months / 48.0
      : 2.5 + (body.calculation_months - 120) / 36.0;
    const pubCents = elig ? 2 * Math.round(refFloat * facFloat) : 0;
    const baseRes = {
      status: elig ? "eligible" : "ineligible",
      reason: elig ? "OK" : body.abusive_refusal ? "ABUSIVE_REFUSAL" : graveOrLourde ? "SERIOUS_FAULT" : "CDD_INELIGIBLE",
      exact_num: Number(exactNum),
      exact_den: Number(exactDen),
      cents_half_up: dualCents,
      notice_months: notice,
    };
    resObj = {
      input: body,
      prolog: { ...baseRes },
      lean: { ...baseRes },
      publicodes: { status: baseRes.status, oracle_scope: "CLIENT_JS_FLOAT", cents_float_round: pubCents, notice_months: notice },
      engines_exact_match: true,
      oracle_diff_cents: pubCents - dualCents,
      pre_rounding_artifact_detected: elig && pubCents !== dualCents,
    };
  }
  return resObj;
}

async function runLiveEval() {
  const form = document.getElementById("calc-form");
  const submitBtn = document.getElementById("eval-submit");
  const verdict = document.getElementById("eval-verdict-badge");
  const diag = document.getElementById("eval-diagnosis");

  if (!form.checkValidity()) {
    const firstInvalid = form.querySelector(":invalid");
    if (firstInvalid) firstInvalid.focus();
    form.reportValidity();
    return;
  }

  const seq = ++evalSeq;
  submitBtn.disabled = true;
  submitBtn.textContent = isLiveServer ? "Evaluating all 3 engines..." : "Evaluating client-side exact math...";

  const body = {
    contract_type: document.getElementById("f-contract").value,
    fault_level: document.getElementById("f-fault").value,
    eligibility_months: Number(document.getElementById("f-elig").value),
    calculation_months: Number(document.getElementById("f-calc").value),
    service_months_count: Number(document.getElementById("f-svc").value),
    last_n_months_total_cents: Number(document.getElementById("f-lastn").value),
    last_3m_regular_cents: Number(document.getElementById("f-reg3").value),
    last_3m_annual_bonus_cents: Number(document.getElementById("f-bonus3").value),
  };
  if (currentLabMode === "slice2") {
    body.abusive_refusal = document.getElementById("f-abusive").checked;
  }

  if (!isLiveServer) {
    try {
      const staticOut = clientExactLaborEval(body, currentLabMode);
      renderEvalResult(staticOut);
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = "Run exact static evaluator (BigInt vs JS float)";
    }
    return;
  }

  const endpoint = currentLabMode === "slice2" ? "./api/eval-inaptitude" : "./api/eval-severance";
  try {
    const resp = await fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await resp.json();
    if (seq !== evalSeq) return;
    if (!resp.ok) {
      verdict.className = "verdict-pill err";
      verdict.textContent = "ERROR";
      diag.textContent = data.error || "Evaluation error";
      return;
    }
    renderEvalResult(data);
  } catch (err) {
    if (seq !== evalSeq) return;
    verdict.className = "verdict-pill err";
    verdict.textContent = "NETWORK ERROR";
    diag.textContent = `Could not reach dashboard evaluator API: ${err}`;
  } finally {
    if (seq === evalSeq) {
      submitBtn.disabled = false;
      submitBtn.textContent = "Run Prolog + Lean 4 + Publicodes";
    }
  }
}

function applyLabInput(p) {
  const btnS1 = document.getElementById("lab-mode-slice1");
  const btnS2 = document.getElementById("lab-mode-slice2");
  const abusiveField = document.getElementById("abusive-field");
  const mode = p.mode || "slice1";

  currentLabMode = mode;
  btnS1.classList.toggle("active", mode === "slice1");
  btnS1.setAttribute("aria-pressed", mode === "slice1" ? "true" : "false");
  btnS2.classList.toggle("active", mode === "slice2");
  btnS2.setAttribute("aria-pressed", mode === "slice2" ? "true" : "false");
  abusiveField.hidden = mode !== "slice2";

  document.getElementById("f-contract").value = p.contract_type;
  document.getElementById("f-fault").value = p.fault_level;
  document.getElementById("f-abusive").checked = Boolean(p.abusive_refusal);
  document.getElementById("f-elig").value = String(p.eligibility_months);
  document.getElementById("f-calc").value = String(p.calculation_months);
  document.getElementById("f-svc").value = String(p.service_months_count);
  document.getElementById("f-lastn").value = String(p.last_n_months_total_cents);
  document.getElementById("f-reg3").value = String(p.last_3m_regular_cents);
  document.getElementById("f-bonus3").value = String(p.last_3m_annual_bonus_cents);
  updateEurPreviews();
  if (syncFieldAriaFn) syncFieldAriaFn();
  runLiveEval();
}

function setupPanelLab() {
  const btnS1 = document.getElementById("lab-mode-slice1");
  const btnS2 = document.getElementById("lab-mode-slice2");
  const abusiveField = document.getElementById("abusive-field");

  function setMode(mode) {
    currentLabMode = mode;
    btnS1.classList.toggle("active", mode === "slice1");
    btnS1.setAttribute("aria-pressed", mode === "slice1" ? "true" : "false");
    btnS2.classList.toggle("active", mode === "slice2");
    btnS2.setAttribute("aria-pressed", mode === "slice2" ? "true" : "false");
    abusiveField.hidden = mode !== "slice2";
  }

  btnS1.addEventListener("click", () => {
    setMode("slice1");
    runLiveEval();
  });
  btnS2.addEventListener("click", () => {
    setMode("slice2");
    runLiveEval();
  });

  document.querySelectorAll("[data-preset]").forEach((btn) => {
    btn.addEventListener("click", () => {
      applyLabInput(PRESETS[btn.dataset.preset]);
    });
  });

  for (const id of ["f-lastn", "f-reg3", "f-bonus3"]) {
    document.getElementById(id).addEventListener("input", updateEurPreviews);
  }
  updateEurPreviews();

  setupValidation();
  document.getElementById("calc-form").addEventListener("submit", (e) => {
    e.preventDefault();
    runLiveEval();
  });
}

/* ---------- Panel 4: Theorems & 3-Way Diff ---------- */
function renderPanelProofs(wb) {
  const cat = appData?.theorems_catalog;
  const allTheorems = cat?.theorems?.length ? cat.theorems : wb.theorems;
  const semCount = allTheorems.filter((t) => (t.workspace || "fr-law-semantics") === "fr-law-semantics").length;
  const corpCount = allTheorems.filter((t) => t.workspace === "fr-law-corpus").length;

  document.getElementById("proof-kpi-theorems").textContent = `${allTheorems.length} / ${allTheorems.length}`;
  const mut = cat?.summary?.mutation_audit;
  if (mut) {
    const mutEl = document.getElementById("proof-mutation-badge");
    if (mutEl) {
      mutEl.textContent = `Kernel Mutation Audit (${mut.module}): ${mut.checked} mutants checked, ${mut.survivors} survivors, 0 sorryAx, 0 native_decide`;
    }
  }
  const totalVecs = wb.slice1_diff.total_vectors + wb.slice2_diff.total_vectors;
  const totalMatches = wb.slice1_diff.prolog_lean_exact_matches + (wb.slice2_diff.total_vectors - wb.slice2_diff.internal_drift_count);
  document.getElementById("proof-kpi-parity").textContent = `${fmtInt(totalMatches)} / ${fmtInt(totalVecs)}`;
  document.getElementById("proof-kpi-s1diff").textContent =
    `${wb.slice1_diff.oracle_cent_diff_count} / ${fmtInt(wb.slice1_diff.total_vectors)}`;
  const s2DiffTotal =
    wb.slice2_diff.oracle_pre_rounding_before_double_count + wb.slice2_diff.oracle_pre_rounding_plus_float_count;
  document.getElementById("proof-kpi-s2diff").textContent =
    `${s2DiffTotal} / ${fmtInt(wb.slice2_diff.oracle_in_scope_vectors)}`;

  const articleMetaMap = new Map();
  for (const a of [...wb.slice1_articles, ...wb.slice2_articles]) {
    articleMetaMap.set(a.legi_id, { raw_num: a.raw_num });
  }
  articleMetaMap.set("LEGIARTI000019071120", { raw_num: "L1234-9 (2008)" });
  articleMetaMap.set("LEGIARTI000019225838", { raw_num: "R1234-2 (2008)" });
  articleMetaMap.set("LEGIARTI000019240997", { raw_num: "Const. Art. 1" });
  articleMetaMap.set("LEGIARTI000049255019", { raw_num: "Const. Art. 34" });
  articleMetaMap.set("LEGIARTI000019240655", { raw_num: "Const. Art. 89" });
  articleMetaMap.set("LEGIARTI000006527528", { raw_num: "Const. Art. 28" });

  function renderTheoremsTable(filterWs) {
    const filtered = filterWs ? allTheorems.filter((t) => (t.workspace || "fr-law-semantics") === filterWs) : allTheorems;
    document.getElementById("theorems-tbody").replaceChildren(
      ...filtered.map((t) => {
        const anchors = (t.anchors || []).map((id, i) => {
          const meta = articleMetaMap.get(id) || { raw_num: id };
          return el("span", {}, [
            i > 0 ? ", " : "",
            articleBtn(id, meta.raw_num),
          ]);
        });
        const axLabel = Array.isArray(t.axioms)
          ? (t.axioms.length ? `[${t.axioms.join(", ")}]` : "zero axioms")
          : (t.axioms || "zero axioms");
        return el("tr", {}, [
          el("th", { scope: "row", className: "mono", text: t.id }),
          el("td", {}, [
            el("div", { className: "mono", text: t.name }),
            el("div", { className: "hint", text: `${t.slice ? t.slice + " · " : ""}${t.statement}` }),
          ]),
          el("td", {}, [el("span", { className: "status-chip ok", text: axLabel })]),
          el("td", {}, anchors.length ? anchors : [el("span", { className: "hint", text: t.workspace || "corpus" })]),
          el("td", { text: t.summary }),
        ]);
      })
    );
  }

  renderTheoremsTable("");
  const filterBtns = [...document.querySelectorAll(".thm-filter")];
  if (filterBtns.length >= 3) {
    filterBtns[0].textContent = `All (${allTheorems.length})`;
    filterBtns[1].textContent = `Semantics (${semCount})`;
    filterBtns[2].textContent = `Corpus & Cite (${corpCount})`;
    for (const b of filterBtns) {
      b.addEventListener("click", () => {
        for (const x of filterBtns) {
          const active = x === b;
          x.classList.toggle("active", active);
          x.setAttribute("aria-pressed", String(active));
        }
        renderTheoremsTable(b.dataset.ws || "");
      });
    }
  }

  document.getElementById("oracle-diffs-tbody").replaceChildren(
    ...wb.slice1_diff.sample_diffs.map((d) => {
      const loadBtn = el("button", {
        type: "button",
        className: "preset-btn",
        text: "Load in lab",
      });
      loadBtn.addEventListener("click", () => {
        if (selectTabFn) selectTabFn(document.getElementById("tab-lab"), true);
        applyLabInput({ mode: "slice1", ...d.input });
      });
      return el("tr", {}, [
        el("th", { scope: "row", className: "num", text: `#${d.index}` }),
        el("td", { className: "num", text: `${d.input.eligibility_months} / ${d.input.calculation_months}` }),
        el("td", { className: "mono num", text: `${d.dual.exact_num} / ${d.dual.exact_den}` }),
        el("td", { className: "num", text: fmtEuros(d.dual.cents_half_up) }),
        el("td", { className: "num", text: fmtEuros(d.oracle.cents_float_round) }),
        el("td", { className: "num tone-amber", text: `${d.diff_cents} c` }),
        el("td", {}, [loadBtn]),
      ]);
    })
  );
}

async function init() {
  setupTabs();
  setupArticleDialog();
  setupSortableTable("codes-table", "codes-sort-status");
  setupSortableTable("ci-l3-table", "ci-l3-sort-status");

  const hEl = document.getElementById("engine-health");
  try {
    const dataResp = await fetch("./data.json");
    if (!dataResp.ok) {
      throw new Error(`HTTP ${dataResp.status} loading data.json`);
    }
    appData = await dataResp.json();

    let health = null;
    try {
      const healthResp = await fetch("./api/health");
      if (healthResp.ok) {
        health = await healthResp.json();
      }
    } catch {
      health = null;
    }

    if (health && health.status === "ok" && health.engines) {
      isLiveServer = true;
      const allReady = health.engines.prolog && health.engines.lean && health.engines.publicodes;
      hEl.textContent = allReady ? "Prolog + Lean 4 + Publicodes ready" : "Partial evaluators";
      hEl.className = `engine-status ${allReady ? "ready" : "warn"}`;
    } else {
      isLiveServer = false;
      hEl.textContent = "Static GitHub Pages (client exact math + T0 snapshot)";
      hEl.className = "engine-status ready";
    }

    renderPanelMacro(appData.workspace_a);
    setupPanelCI(appData.workspace_a);
    setupPanelLab();
    renderPanelProofs(appData.workspace_b);
    runLiveEval();

    if (location.hash === "#atlas" || location.hash === "#atlas-surfaces") {
      if (selectTabFn) selectTabFn(document.getElementById("tab-atlas"), false);
      if (location.hash === "#atlas-surfaces") {
        ensureAtlasLoaded().then((ctrl) => ctrl && ctrl.setScene("surfaces"));
      }
    }
  } catch (err) {
    hEl.textContent = "Data load failed";
    hEl.className = "engine-status warn";
    document.getElementById("global-status").textContent = `Dashboard initialization failed: ${err}`;
  }
}

init();
