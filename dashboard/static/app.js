const collator = new Intl.Collator(undefined, { numeric: true, sensitivity: "base" });

let appData = null;
let currentBillScope = "full52";
let currentLabMode = "slice1";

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
  }

  for (const tab of tabs) {
    tab.addEventListener("click", () => selectTab(tab));
    if (!hasNativeFocusgroup) {
      tab.tabIndex = tab.getAttribute("aria-selected") === "true" ? 0 : -1;
    }
  }

  // Fallback keyboard roving tabindex when native focusgroup is unsupported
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

  // Sync tab selection when find-in-page reveals a hidden="until-found" panel
  panels.forEach((panel, i) => {
    panel.addEventListener("beforematch", () => {
      selectTab(tabs[i]);
    });
  });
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
    const rows = [...tbody.rows];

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
    ...wa.datalog.codes.map((c) => {
      const tr = el("tr", { "data-search": `${c.titre} ${c.code_cid}`.toLowerCase() }, [
        el("th", { scope: "row", text: c.titre }),
        el("td", { className: "num", "data-value": c.active_articles, text: fmtInt(c.active_articles) }),
        el("td", { className: "num", "data-value": c.internal_dangling, text: fmtInt(c.internal_dangling) }),
        el("td", { className: "num", "data-value": c.abrogated_targets, text: fmtInt(c.abrogated_targets) }),
        el("td", { className: "num", "data-value": c.hierarchy_debt, text: fmtInt(c.hierarchy_debt) }),
        el("td", { className: "num", "data-value": c.dangling_per_1k, text: c.dangling_per_1k.toFixed(1) }),
      ]);
      return tr;
    })
  );

  document.getElementById("code-filter").addEventListener("input", (e) => {
    const q = e.target.value.trim().toLowerCase();
    for (const row of tbody.rows) {
      row.hidden = q !== "" && !row.dataset.search.includes(q);
    }
  });

  const sccBody = document.getElementById("scc-tbody");
  function renderSccs(crossOnly) {
    const rows = wa.datalog.sccs.filter((s) => !crossOnly || s.cross_code);
    sccBody.replaceChildren(
      ...rows.map((s) => {
        const links = s.nodes.map((n, i) => {
          const a = el("a", {
            href: n.legi_url,
            target: "_blank",
            rel: "noopener",
            text: `${n.norm_level} ${n.canon_num}`,
          });
          return el("span", {}, [i > 0 ? ", " : "", a]);
        });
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
      const url = item.url || item.anchor_url;
      const chipCls = item.status.includes("NOT_FOUND") ? "bad" : "ok";
      const statusCell = el("td", {}, [
        el("span", { className: `status-chip ${chipCls}`, text: item.status }),
        url ? " " : "",
        url ? el("a", { href: url, target: "_blank", rel: "noopener", className: "mono", text: item.legi_id || item.anchor_legi_id }) : "",
        item.diagnostic_hint ? el("div", { className: "hint", text: item.diagnostic_hint }) : null,
      ]);
      return el("tr", { "data-search": `${item.op_id} ${item.clause_ref} ${targetTxt} ${item.status}`.toLowerCase() }, [
        el("th", { scope: "row", className: "mono", text: item.op_id }),
        el("td", { text: item.clause_ref }),
        el("td", { className: "mono", text: item.op_type }),
        el("td", { text: targetTxt }),
        statusCell,
      ]);
    })
  );

  document.getElementById("ci-l3-count").textContent = `${l3.total_impacted_articles} impacted articles`;
  const l3Body = document.getElementById("ci-l3-tbody");
  l3Body.replaceChildren(
    ...l3.items.map((item) =>
      el("tr", {}, [
        el("th", { scope: "row" }, [
          el("a", { href: item.repealed_url, target: "_blank", rel: "noopener", text: `${item.repealed_code} ${item.repealed_article}` }),
        ]),
        el("td", { className: "mono", text: item.match_mode }),
        el("td", { text: item.citing_code }),
        el("td", {}, [
          el("a", { href: item.citing_url, target: "_blank", rel: "noopener", text: `${item.citing_article} (${item.citing_legi_id})` }),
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
    for (const row of document.getElementById("ci-l1-tbody").rows) {
      row.hidden = q !== "" && !row.dataset.search.includes(q);
    }
  });

  renderBillReport(wa.bills.full52);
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
      noticeLine(p),
    ]),
    el("div", { className: "engine-box" }, [
      el("h4", { text: "Lean 4 QRat (Zero Axiom)" }),
      el("div", { className: "engine-amount num", text: fmtEuros(l.cents_half_up) }),
      el("div", { className: "mono", text: `${l.status} (${l.exact_num}/${l.exact_den} c)` }),
      noticeLine(l),
    ]),
    el("div", { className: "engine-box" }, [
      el("h4", { text: "@socialgouv/modeles-social" }),
      el("div", { className: "engine-amount num", text: fmtEuros(o.cents_float_round) }),
      el("div", { className: "mono", text: o.oracle_scope ? `${o.status} (${o.oracle_scope})` : o.status }),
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

async function runLiveEval() {
  const form = document.getElementById("calc-form");
  if (!form.checkValidity()) {
    const firstInvalid = form.querySelector(":invalid");
    if (firstInvalid) firstInvalid.focus();
    form.reportValidity();
    return;
  }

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

  const endpoint = currentLabMode === "slice2" ? "/api/eval-inaptitude" : "/api/eval-severance";
  const resp = await fetch(endpoint, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await resp.json();
  if (!resp.ok) {
    document.getElementById("eval-verdict-badge").className = "verdict-pill err";
    document.getElementById("eval-verdict-badge").textContent = "ERROR";
    document.getElementById("eval-diagnosis").textContent = data.error || "Evaluation error";
    return;
  }
  renderEvalResult(data);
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
      const p = PRESETS[btn.dataset.preset];
      setMode(p.mode);
      document.getElementById("f-contract").value = p.contract_type;
      document.getElementById("f-fault").value = p.fault_level;
      document.getElementById("f-abusive").checked = p.abusive_refusal;
      document.getElementById("f-elig").value = String(p.eligibility_months);
      document.getElementById("f-calc").value = String(p.calculation_months);
      document.getElementById("f-svc").value = String(p.service_months_count);
      document.getElementById("f-lastn").value = String(p.last_n_months_total_cents);
      document.getElementById("f-reg3").value = String(p.last_3m_regular_cents);
      document.getElementById("f-bonus3").value = String(p.last_3m_annual_bonus_cents);
      runLiveEval();
    });
  });

  setupValidation();
  document.getElementById("calc-form").addEventListener("submit", (e) => {
    e.preventDefault();
    runLiveEval();
  });
}

/* ---------- Panel 4: Theorems & 3-Way Diff ---------- */
function renderPanelProofs(wb) {
  document.getElementById("proof-kpi-theorems").textContent = `${wb.theorems.length} / ${wb.theorems.length}`;
  const totalVecs = wb.slice1_diff.total_vectors + wb.slice2_diff.total_vectors;
  const totalMatches = wb.slice1_diff.prolog_lean_exact_matches + (wb.slice2_diff.total_vectors - wb.slice2_diff.internal_drift_count);
  document.getElementById("proof-kpi-parity").textContent = `${fmtInt(totalMatches)} / ${fmtInt(totalVecs)}`;
  document.getElementById("proof-kpi-s1diff").textContent =
    `${wb.slice1_diff.oracle_cent_diff_count} / ${fmtInt(wb.slice1_diff.total_vectors)}`;
  const s2DiffTotal =
    wb.slice2_diff.oracle_pre_rounding_before_double_count + wb.slice2_diff.oracle_pre_rounding_plus_float_count;
  document.getElementById("proof-kpi-s2diff").textContent =
    `${s2DiffTotal} / ${fmtInt(wb.slice2_diff.oracle_in_scope_vectors)}`;

  const articleUrlMap = new Map();
  for (const a of [...wb.slice1_articles, ...wb.slice2_articles]) {
    articleUrlMap.set(a.legi_id, { raw_num: a.raw_num, url: a.url });
  }
  articleUrlMap.set("LEGIARTI000019071120", {
    raw_num: "L1234-9 (2008)",
    url: "https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000019071120",
  });
  articleUrlMap.set("LEGIARTI000019225838", {
    raw_num: "R1234-2 (2008)",
    url: "https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000019225838",
  });

  document.getElementById("theorems-tbody").replaceChildren(
    ...wb.theorems.map((t) => {
      const anchors = t.anchors.map((id, i) => {
        const meta = articleUrlMap.get(id) || { raw_num: id, url: `https://www.legifrance.gouv.fr/codes/article_lc/${id}` };
        return el("span", {}, [
          i > 0 ? ", " : "",
          el("a", { href: meta.url, target: "_blank", rel: "noopener", text: meta.raw_num }),
        ]);
      });
      return el("tr", {}, [
        el("th", { scope: "row", className: "mono", text: t.id }),
        el("td", {}, [
          el("div", { className: "mono", text: t.name }),
          el("div", { className: "hint", text: t.statement }),
        ]),
        el("td", {}, [el("span", { className: "status-chip ok", text: t.axioms })]),
        el("td", {}, anchors),
        el("td", { text: t.summary }),
      ]);
    })
  );

  document.getElementById("oracle-diffs-tbody").replaceChildren(
    ...wb.slice1_diff.sample_diffs.map((d) =>
      el("tr", {}, [
        el("th", { scope: "row", className: "num", text: `#${d.index}` }),
        el("td", { className: "num", text: `${d.input.eligibility_months} / ${d.input.calculation_months}` }),
        el("td", { className: "mono num", text: `${d.dual.exact_num} / ${d.dual.exact_den}` }),
        el("td", { className: "num", text: fmtEuros(d.dual.cents_half_up) }),
        el("td", { className: "num", text: fmtEuros(d.oracle.cents_float_round) }),
        el("td", { className: "num tone-amber", text: `${d.diff_cents} c` }),
      ])
    )
  );
}

async function init() {
  setupTabs();
  setupSortableTable("codes-table", "codes-sort-status");
  setupSortableTable("ci-l3-table", "ci-l3-sort-status");

  const [dataResp, healthResp] = await Promise.all([fetch("/data.json"), fetch("/api/health")]);
  appData = await dataResp.json();
  const health = await healthResp.json();

  const hEl = document.getElementById("engine-health");
  const allReady = health.engines.prolog && health.engines.lean && health.engines.publicodes;
  hEl.textContent = allReady ? "Prolog + Lean 4 + Publicodes ready" : "Partial evaluators";
  hEl.className = `engine-status ${allReady ? "ready" : "warn"}`;

  renderPanelMacro(appData.workspace_a);
  setupPanelCI(appData.workspace_a);
  setupPanelLab();
  renderPanelProofs(appData.workspace_b);
  runLiveEval();
}

init();
