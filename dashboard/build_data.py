"""Aggregate read-only audit, CI, and formal-verification outputs for the local dashboard."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import json
import math
from pathlib import Path
import re
import sys

import duckdb

_ROOT_FOR_IMPORT = Path(__file__).resolve().parent.parent
if str(_ROOT_FOR_IMPORT) not in sys.path:
    sys.path.insert(0, str(_ROOT_FOR_IMPORT))

from dashboard import corpus_api  # noqa: E402


THEOREM_CATALOG = [
    {
        "id": "T1",
        "slice": "Slice 1 (L. 1234-9 / R. 1234-1..4)",
        "name": "FrLaw.severance_conflict_free",
        "statement": "evalSeverance e != DefaultRes.conflict",
        "anchors": ["LEGIARTI000035644154", "LEGIARTI000035644692"],
        "summary": "Under Catala-style explicit default logic with fault exemptions, no employee case ever triggers an unprioritized rule conflict.",
    },
    {
        "id": "T2",
        "slice": "Slice 1 (L. 1234-9 / R. 1234-1..4)",
        "name": "FrLaw.severance_exhaustive",
        "statement": "evalSeverance e != DefaultRes.empty",
        "anchors": ["LEGIARTI000035644154"],
        "summary": "Every employee record in the closed statutory domain resolves deterministically to eligible or ineligible with zero unhandled gaps.",
    },
    {
        "id": "T3a",
        "slice": "Slice 1 (L. 1234-9 / R. 1234-1..4)",
        "name": "FrLaw.severance_monotone_exact",
        "statement": "m1 <= m2 -> QRat.le (severanceAmountCurrent m1 refSal) (severanceAmountCurrent m2 refSal)",
        "anchors": ["LEGIARTI000035644687", "LEGIARTI000035644692"],
        "summary": "Holding reference salary fixed, exact rational severance pay is monotonically non-decreasing in complete months of service.",
    },
    {
        "id": "T3b",
        "slice": "Slice 1 (L. 1234-9 / R. 1234-1..4)",
        "name": "FrLaw.severance_monotone_cents",
        "statement": "m1 <= m2 -> roundHalfUp (m1) <= roundHalfUp (m2)",
        "anchors": ["LEGIARTI000035644692"],
        "summary": "Monotonicity is preserved after deterministic round-half-up conversion to integer euro-cents.",
    },
    {
        "id": "T3c",
        "slice": "Slice 1 (L. 1234-9 / R. 1234-1..4)",
        "name": "FrLaw.ten_year_boundary_continuous",
        "statement": "119m <= 120m <= 121m and factor(120) = 5/2",
        "anchors": ["LEGIARTI000035644692"],
        "summary": "At the 10-year (120-month) threshold, the multiplier equals exactly 2.5 months with smooth upward transition from 1/48 to 1/36 per month.",
    },
    {
        "id": "T3d",
        "slice": "Slice 1 (L. 1234-9 / R. 1234-1..4)",
        "name": "FrLaw.cliff_7_to_8_witness",
        "statement": "roundHalfUp(7m) = 0 and roundHalfUp(8m) = 50000",
        "anchors": ["LEGIARTI000035644154"],
        "summary": "Constructive statutory witness showing the 0 EUR to 500.00 EUR cliff between 7 and 8 months seniority at 3,000 EUR/mo.",
    },
    {
        "id": "T4",
        "slice": "Slice 1 (L. 1234-9 / R. 1234-1..4)",
        "name": "FrLaw.macron_2017_reform_non_regressive",
        "statement": "forall e, QRat.le (severancePre2017Amount e) (severancePost2017Amount e)",
        "anchors": ["LEGIARTI000035644154", "LEGIARTI000019071120", "LEGIARTI000019225838"],
        "summary": "Across the entire input space, the September 2017 Macron Ordonnance leaves no employee worse off than the 2008 pre-reform regime.",
    },
    {
        "id": "T4w1",
        "slice": "Slice 1 (L. 1234-9 / R. 1234-1..4)",
        "name": "FrLaw.macron_2017_strict_gain_9m",
        "statement": "pre2017(9m) = 0 and post2017(9m) = 56250",
        "anchors": ["LEGIARTI000035644154", "LEGIARTI000019071120"],
        "summary": "At 9 months (3,000 EUR/mo), pre-2017 severance was 0 EUR whereas post-2017 law yields 562.50 EUR.",
    },
    {
        "id": "T4w2",
        "slice": "Slice 1 (L. 1234-9 / R. 1234-1..4)",
        "name": "FrLaw.macron_2017_strict_gain_60m",
        "statement": "pre2017(60m) = 300000 and post2017(60m) = 375000",
        "anchors": ["LEGIARTI000035644692", "LEGIARTI000019225838"],
        "summary": "At 5 years (3,000 EUR/mo), pre-2017 severance was 3,000.00 EUR whereas post-2017 law yields 3,750.00 EUR (+25%).",
    },
    {
        "id": "T5",
        "slice": "Slice 2 (L. 1226-14 / L. 1234-1..5)",
        "name": "FrLaw.inaptitude_conflict_free",
        "statement": "evalInaptitudePro c != DefaultRes.conflict",
        "anchors": ["LEGIARTI000006900981"],
        "summary": "Occupational inaptitude evaluation with abusive-refusal exemption never triggers an unprioritized rule conflict.",
    },
    {
        "id": "T6",
        "slice": "Slice 2 (L. 1226-14 / L. 1234-1..5)",
        "name": "FrLaw.inaptitude_exhaustive",
        "statement": "evalInaptitudePro c != DefaultRes.empty",
        "anchors": ["LEGIARTI000006900981"],
        "summary": "Every employee record under L. 1226-14 evaluates cleanly without falling into an undefined case.",
    },
    {
        "id": "T7",
        "slice": "Slice 2 (L. 1226-14 / L. 1234-1..5)",
        "name": "FrLaw.inaptitude_dominates_double_standard",
        "statement": "2 * standardAmount c.base <= inaptitudeAmount c",
        "anchors": ["LEGIARTI000006900981", "LEGIARTI000035644154"],
        "summary": "For any non-abusive CDI dismissal without serious fault, L. 1226-14 special indemnity is universally at least double ordinary L. 1234-9 severance.",
    },
    {
        "id": "T8",
        "slice": "Slice 2 (L. 1226-14 / L. 1234-1..5)",
        "name": "FrLaw.inaptitude_waives_8m_cliff_witness",
        "statement": "standard(5m) = 0 and inaptitude(5m) = 62500",
        "anchors": ["LEGIARTI000006900981", "LEGIARTI000035644154"],
        "summary": "Because L. 1226-14 waives the 8-month L. 1234-9 bar, a 5-month employee (3,000 EUR/mo) receives 625.00 EUR instead of 0 EUR.",
    },
    {
        "id": "T9",
        "slice": "Slice 2 (L. 1226-14 / L. 1234-1..5)",
        "name": "FrLaw.notice_monotone_in_seniority",
        "statement": "m1 <= m2 -> notice(m1) <= notice(m2)",
        "anchors": ["LEGIARTI000006901112", "LEGIARTI000006901118"],
        "summary": "Statutory L. 1234-1 notice duration (0 / 1 / 2 months) is monotonically non-decreasing in continuous seniority.",
    },
]


def _load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def _count_csv_by_code(csv_path: Path, code_col: str) -> tuple[Counter[str], list[dict]]:
    counts: Counter[str] = Counter()
    samples: list[dict] = []
    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for idx, row in enumerate(reader):
            counts[row[code_col]] += 1
            if idx < 20:
                samples.append(row)
    return counts, samples


def _build_workspace_a(root: Path) -> dict:
    ws_a = root / "fr-law-linker"
    conn = duckdb.connect(str(ws_a / "data" / "snapshot.duckdb"), read_only=True)

    code_rows = conn.execute(
        "SELECT code_cid, titre, titrefull, parent_code_cid, etat FROM codes"
    ).fetchall()
    xml_links_total = int(conn.execute("SELECT COUNT(*) FROM xml_links").fetchone()[0])

    article_counts_raw = conn.execute(
        """
        SELECT code_cid, COUNT(*) AS cnt
        FROM articles
        GROUP BY 1
        """
    ).fetchall()
    active_by_cid = {cid: int(cnt) for cid, cnt in article_counts_raw}

    datalog_dir = ws_a / "results" / "datalog"
    run_meta = _load_json(datalog_dir / "run_meta.json")

    dangling_by_code, dangling_samples = _count_csv_by_code(
        datalog_dir / "internal_dangling.csv", "src_code_cid"
    )
    abrogated_by_code, abrogated_samples = _count_csv_by_code(
        datalog_dir / "abrogated_targets.csv", "src_code_cid"
    )
    hierarchy_by_code, _ = _count_csv_by_code(
        datalog_dir / "hierarchy_debt.csv", "src_code_cid"
    )
    external_by_code, _ = _count_csv_by_code(
        datalog_dir / "external_missing.csv", "src_code_cid"
    )
    blame_by_code, _ = _count_csv_by_code(
        datalog_dir / "fault_blame.csv", "src_code_cid"
    )

    # Sample both hierarchy debt kinds so UI shows concrete examples of each.
    hierarchy_samples: list[dict] = []
    seen_kinds: Counter[str] = Counter()
    with (datalog_dir / "hierarchy_debt.csv").open("r", encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            kind = row["debt_kind"]
            if seen_kinds[kind] < 12:
                hierarchy_samples.append(row)
                seen_kinds[kind] += 1

    # Extract all 75 SCCs from citation_cycles.csv.
    code_title_map = {r[0]: r[1] for r in code_rows}
    scc_map: dict[str, list[dict]] = defaultdict(list)
    with (datalog_dir / "citation_cycles.csv").open("r", encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            scc_map[row["scc_id"]].append(
                {
                    "legi_id": row["legi_id"],
                    "legi_url": row["legi_url"],
                    "code_cid": row["code_cid"],
                    "code_titre": code_title_map.get(row["code_cid"], row["code_cid"]),
                    "norm_level": row["norm_level"],
                    "canon_num": row["canon_num"],
                }
            )
    sccs = []
    for scc_id, nodes in scc_map.items():
        codes = sorted({n["code_titre"] for n in nodes})
        sccs.append(
            {
                "scc_id": scc_id,
                "size": len(nodes),
                "codes": codes,
                "cross_code": len(codes) > 1,
                "nodes": nodes,
            }
        )
    sccs.sort(key=lambda s: (-s["size"], s["scc_id"]))

    codes_summary = []
    for code_cid, titre, titrefull, parent_cid, etat in code_rows:
        active_n = active_by_cid.get(code_cid, 0)
        dang_n = dangling_by_code.get(code_cid, 0)
        abrog_n = abrogated_by_code.get(code_cid, 0)
        hier_n = hierarchy_by_code.get(code_cid, 0)
        ext_n = external_by_code.get(code_cid, 0)
        blame_n = blame_by_code.get(code_cid, 0)
        rate = round((dang_n * 1000.0 / active_n), 2) if active_n > 0 else 0.0
        codes_summary.append(
            {
                "code_cid": code_cid,
                "titre": titre,
                "titrefull": titrefull,
                "etat": etat,
                "active_articles": active_n,
                "internal_dangling": dang_n,
                "abrogated_targets": abrog_n,
                "hierarchy_debt": hier_n,
                "external_missing": ext_n,
                "fault_blame": blame_n,
                "dangling_per_1k": rate,
            }
        )
    codes_summary.sort(key=lambda c: (-c["internal_dangling"], c["titre"]))

    heur_dir = ws_a / "results" / "heuristics"
    f1_summary = _load_json(heur_dir / "f1_summary.json")
    f2_summary = _load_json(heur_dir / "f2_summary.json")
    precision_report = _load_json(heur_dir / "precision_report.json")

    bill_slice5 = _load_json(ws_a / "results" / "bills" / "lint_report.json")
    bill_full52 = _load_json(ws_a / "results" / "bills" / "full52" / "lint_report.json")

    return {
        "corpus": {
            "t0_date": run_meta["t0_date"],
            "texts_count": len(codes_summary),
            "active_articles": sum(c["active_articles"] for c in codes_summary),
            "xml_links_total": xml_links_total,
        },
        "datalog": {
            "epistemic_tier": "DETERMINISTIC_DATALOG",
            "run_meta": run_meta,
            "codes": codes_summary,
            "sccs": sccs,
            "samples": {
                "abrogated_targets": abrogated_samples[:12],
                "hierarchy_debt": hierarchy_samples,
            },
        },
        "heuristics": {
            "epistemic_tier": precision_report["audit_tier"],
            "human_expert_verified": precision_report["human_expert_verified"],
            "f1_summary": f1_summary,
            "f2_summary": f2_summary,
            "precision_report": precision_report,
        },
        "bills": {
            "epistemic_tier": "DETERMINISTIC_DATALOG_CI",
            "slice5": bill_slice5,
            "full52": bill_full52,
        },
    }


def _build_workspace_b(root: Path) -> dict:
    ws_b = root / "fr-law-semantics"
    sem_dir = ws_b / "results" / "semantics"

    diff10k = _load_json(sem_dir / "three_way_diff_report.json")
    diff5k = _load_json(sem_dir / "inaptitude_diff_report.json")
    slice1_map = _load_json(ws_b / "audit" / "slice_mapping.json")
    slice2_map = _load_json(ws_b / "audit" / "slice2_mapping.json")
    axioms_txt = (sem_dir / "lean_axioms_report.txt").read_text(encoding="utf-8")

    axiom_map: dict[str, str] = {}
    for line in axioms_txt.splitlines():
        m = re.match(r"^'([^']+)'\s+depends on axioms:\s+\[([^\]]+)\]", line.strip())
        if m:
            axiom_map[m.group(1)] = f"[{m.group(2)}]"

    theorems = []
    for t in THEOREM_CATALOG:
        theorems.append(
            {
                **t,
                "axioms": axiom_map.get(t["name"], "UNVERIFIED"),
            }
        )

    return {
        "epistemic_tier": "KERNEL_VERIFIED_LEAN4",
        "slice1_articles": [
            {
                "legi_id": a["legi_id"],
                "url": a["url"],
                "raw_num": a["raw_num"],
                "etat": a["etat"],
                "date_debut": a["date_debut"],
                "excerpt": a["contenu_text"][:220] + ("..." if len(a["contenu_text"]) > 220 else ""),
            }
            for a in slice1_map["articles"]
        ],
        "slice2_articles": [
            {
                "legi_id": a["legi_id"],
                "url": a["url"],
                "raw_num": a["raw_num"],
                "etat": a["etat"],
                "date_debut": a["date_debut"],
                "excerpt": a["contenu_text"][:220] + ("..." if len(a["contenu_text"]) > 220 else ""),
            }
            for a in slice2_map["articles"]
        ],
        "slice1_diff": {
            "seed": diff10k["seed"],
            "total_vectors": diff10k["total_vectors"],
            "prolog_lean_exact_matches": diff10k["prolog_lean_exact_matches"],
            "internal_drift_count": diff10k["internal_drift_count"],
            "oracle_status_diff_count": diff10k["oracle_status_diff_count"],
            "oracle_cent_diff_count": diff10k["oracle_cent_diff_count"],
            "oracle_cent_diff_histogram": diff10k["oracle_cent_diff_histogram"],
            "sample_diffs": diff10k["oracle_cent_diffs_sample"][:15],
        },
        "slice2_diff": diff5k,
        "theorems": theorems,
    }


def _classify_code_domain(code_cid: str, titre: str) -> str:
    if code_cid == "JORFTEXT000000571356":
        return "constitution"
    t = titre.lower()
    if any(k in t for k in ("travail", "sécurité sociale", "santé", "action sociale", "famille", "mutualité", "pensions")):
        return "social_health"
    if any(k in t for k in ("impôt", "fisc", "monétaire", "douane", "assurance", "juridictions financières")):
        return "tax_finance"
    if any(k in t for k in ("pénal", "organisation judiciaire", "justice", "procédures civiles", "entrée et séjour", "disciplinaire")):
        return "penal_justice"
    if any(k in t for k in ("civil", "commerce", "consommation", "propriété intellectuelle")):
        return "civil_commerce"
    if any(k in t for k in ("environnement", "rural", "forestier", "minier", "énergie", "urbanisme", "construction", "patrimoine")):
        return "environment_rural"
    if any(k in t for k in ("collectivités", "communes", "fonction publique", "commande publique", "domaine", "propriété des personnes", "électoral", "postes", "voirie", "ports", "aviation", "transport", "tourisme", "expropriation", "relations entre")):
        return "admin_public"
    return "education_defense_other"


def _build_atlas_3d(root: Path, codes_summary: list[dict]) -> dict:
    """Build compact 3D Galaxy topology (77 codes + Top 350 cross-code pairs) & Labor Law witness pins."""
    ws_a = root / "fr-law-linker"
    ws_b = root / "fr-law-semantics"
    conn = duckdb.connect(str(ws_a / "data" / "snapshot.duckdb"), read_only=True)
    try:
        agg_row = conn.execute(
            """
            SELECT COUNT(*) AS total_edges, COUNT(DISTINCT (a1.code_cid, a2.code_cid)) AS pair_count
            FROM xml_links l
            JOIN articles a1 ON l.src_id = a1.legi_id
            JOIN articles a2 ON l.dst_id = a2.legi_id
            WHERE a1.code_cid != a2.code_cid AND l.sens = 'cible'
            """
        ).fetchone()
        total_cross_edges = int(agg_row[0])
        total_cross_pairs = int(agg_row[1])

        top_pairs_raw = conn.execute(
            """
            SELECT a1.code_cid, a2.code_cid, COUNT(*) AS cnt
            FROM xml_links l
            JOIN articles a1 ON l.src_id = a1.legi_id
            JOIN articles a2 ON l.dst_id = a2.legi_id
            WHERE a1.code_cid != a2.code_cid AND l.sens = 'cible'
            GROUP BY 1, 2
            ORDER BY 3 DESC
            LIMIT 350
            """
        ).fetchall()

        out_cross_rows = conn.execute(
            """
            SELECT a1.code_cid, COUNT(*) AS cnt
            FROM xml_links l
            JOIN articles a1 ON l.src_id = a1.legi_id
            JOIN articles a2 ON l.dst_id = a2.legi_id
            WHERE a1.code_cid != a2.code_cid AND l.sens = 'cible'
            GROUP BY 1
            """
        ).fetchall()
        in_cross_rows = conn.execute(
            """
            SELECT a2.code_cid, COUNT(*) AS cnt
            FROM xml_links l
            JOIN articles a1 ON l.src_id = a1.legi_id
            JOIN articles a2 ON l.dst_id = a2.legi_id
            WHERE a1.code_cid != a2.code_cid AND l.sens = 'cible'
            GROUP BY 1
            """
        ).fetchall()

        top_hub_rows = conn.execute(
            """
            SELECT legi_id, code_cid, raw_num, indeg
            FROM (
                SELECT a.legi_id, a.code_cid, a.raw_num, COUNT(DISTINCT l.src_id) AS indeg,
                       ROW_NUMBER() OVER (PARTITION BY a.code_cid ORDER BY COUNT(DISTINCT l.src_id) DESC, a.legi_id) AS rn
                FROM xml_links l
                JOIN articles a ON l.dst_id = a.legi_id
                WHERE l.sens = 'cible' AND l.typelien LIKE 'CITATION%'
                GROUP BY 1, 2, 3
            )
            WHERE rn = 1
            """
        ).fetchall()
    finally:
        conn.close()

    out_cross_map = {r[0]: int(r[1]) for r in out_cross_rows}
    in_cross_map = {r[0]: int(r[1]) for r in in_cross_rows}
    top_hub_map = {r[1]: {"legi_id": r[0], "raw_num": r[2] or "", "in_degree": int(r[3])} for r in top_hub_rows}

    sector_order = [
        "social_health",
        "tax_finance",
        "civil_commerce",
        "penal_justice",
        "environment_rural",
        "admin_public",
        "education_defense_other",
    ]
    by_domain: dict[str, list[dict]] = defaultdict(list)
    for c in codes_summary:
        dom = _classify_code_domain(c["code_cid"], c["titre"])
        by_domain[dom].append(c)

    nodes_unsorted: list[dict] = []
    # Constitution at Kelsenian apex
    for c in by_domain.get("constitution", []):
        cid = c["code_cid"]
        nodes_unsorted.append(
            {
                "code_cid": cid,
                "titre": c["titre"],
                "domain": "constitution",
                "active_articles": c["active_articles"],
                "internal_dangling": c["internal_dangling"],
                "abrogated_targets": c["abrogated_targets"],
                "hierarchy_debt": c["hierarchy_debt"],
                "dangling_per_1k": c["dangling_per_1k"],
                "cross_out": out_cross_map.get(cid, 0),
                "cross_in": in_cross_map.get(cid, 0),
                "top_hub": top_hub_map.get(cid),
                "pos": [0.0, 11.5, 0.0],
            }
        )

    sector_span = (2.0 * math.pi) / len(sector_order)
    for s_idx, dom in enumerate(sector_order):
        group = sorted(
            by_domain.get(dom, []),
            key=lambda x: (-(in_cross_map.get(x["code_cid"], 0) + out_cross_map.get(x["code_cid"], 0)), -x["active_articles"]),
        )
        base_angle = s_idx * sector_span
        n_grp = max(1, len(group))
        for j, c in enumerate(group):
            cid = c["code_cid"]
            ring_pos = j / max(1, n_grp - 1) if n_grp > 1 else 0.25
            radius = 8.5 + 14.0 * math.sqrt(ring_pos)
            # Gentle harmonic angular spread within the sector so neighbors never overlap
            angle_offset = ((j % 5) - 2) * (sector_span * 0.14) + ((j // 5) * 0.09)
            angle = base_angle + angle_offset
            y_val = 4.2 - 7.8 * ring_pos + 1.4 * math.sin((j + s_idx) * 1.3)
            x_val = round(radius * math.cos(angle), 3)
            z_val = round(radius * math.sin(angle), 3)
            nodes_unsorted.append(
                {
                    "code_cid": cid,
                    "titre": c["titre"],
                    "domain": dom,
                    "active_articles": c["active_articles"],
                    "internal_dangling": c["internal_dangling"],
                    "abrogated_targets": c["abrogated_targets"],
                    "hierarchy_debt": c["hierarchy_debt"],
                    "dangling_per_1k": c["dangling_per_1k"],
                    "cross_out": out_cross_map.get(cid, 0),
                    "cross_in": in_cross_map.get(cid, 0),
                    "top_hub": top_hub_map.get(cid),
                    "pos": [x_val, round(y_val, 3), z_val],
                }
            )

    nodes_sorted = sorted(nodes_unsorted, key=lambda n: (-n["active_articles"], n["titre"]))
    idx_by_cid = {n["code_cid"]: idx for idx, n in enumerate(nodes_sorted)}
    for idx, node in enumerate(nodes_sorted):
        node["idx"] = idx

    edges = [
        [idx_by_cid[src], idx_by_cid[dst], int(cnt)]
        for src, dst, cnt in top_pairs_raw
        if src in idx_by_cid and dst in idx_by_cid
    ]

    diff10k = _load_json(ws_b / "results" / "semantics" / "three_way_diff_report.json")
    canonical_witnesses = [
        {
            "id": "CLIFF_7M",
            "label": "7m ineligible cliff (0 EUR)",
            "theorem": "FrLaw.cliff_7_to_8_witness",
            "months": 7,
            "salary_eur": 3000.0,
            "regime": "2017",
            "amount_eur": 0.0,
            "diff_cents": 0,
            "lab_input": {
                "mode": "slice1",
                "contract_type": "CDI",
                "fault_level": "NONE",
                "abusive_refusal": False,
                "eligibility_months": 7,
                "calculation_months": 7,
                "service_months_count": 7,
                "last_n_months_total_cents": 2100000,
                "last_3m_regular_cents": 900000,
                "last_3m_annual_bonus_cents": 0,
            },
        },
        {
            "id": "CLIFF_8M",
            "label": "8m eligible jump (500.00 EUR)",
            "theorem": "FrLaw.cliff_7_to_8_witness",
            "months": 8,
            "salary_eur": 3000.0,
            "regime": "2017",
            "amount_eur": 500.0,
            "diff_cents": 0,
            "lab_input": {
                "mode": "slice1",
                "contract_type": "CDI",
                "fault_level": "NONE",
                "abusive_refusal": False,
                "eligibility_months": 8,
                "calculation_months": 8,
                "service_months_count": 8,
                "last_n_months_total_cents": 2400000,
                "last_3m_regular_cents": 900000,
                "last_3m_annual_bonus_cents": 0,
            },
        },
        {
            "id": "MACRON_9M",
            "label": "9m Macron strict gain (0 -> 562.50 EUR)",
            "theorem": "FrLaw.macron_2017_strict_gain_9m",
            "months": 9,
            "salary_eur": 3000.0,
            "regime": "2017",
            "amount_eur": 562.5,
            "diff_cents": 0,
            "lab_input": {
                "mode": "slice1",
                "contract_type": "CDI",
                "fault_level": "NONE",
                "abusive_refusal": False,
                "eligibility_months": 9,
                "calculation_months": 9,
                "service_months_count": 9,
                "last_n_months_total_cents": 2700000,
                "last_3m_regular_cents": 900000,
                "last_3m_annual_bonus_cents": 0,
            },
        },
        {
            "id": "TEN_YEAR_KINK",
            "label": "120m 10-year continuity kink (7,500 EUR = 2.5x)",
            "theorem": "FrLaw.ten_year_boundary_continuous",
            "months": 120,
            "salary_eur": 3000.0,
            "regime": "2017",
            "amount_eur": 7500.0,
            "diff_cents": 0,
            "lab_input": {
                "mode": "slice1",
                "contract_type": "CDI",
                "fault_level": "NONE",
                "abusive_refusal": False,
                "eligibility_months": 120,
                "calculation_months": 120,
                "service_months_count": 12,
                "last_n_months_total_cents": 3600000,
                "last_3m_regular_cents": 900000,
                "last_3m_annual_bonus_cents": 0,
            },
        },
        {
            "id": "INAPT_5M",
            "label": "5m L. 1226-14 waives 8m cliff (625.00 EUR)",
            "theorem": "FrLaw.inaptitude_waives_8m_cliff_witness",
            "months": 5,
            "salary_eur": 3000.0,
            "regime": "inaptitude",
            "amount_eur": 625.0,
            "diff_cents": 0,
            "lab_input": {
                "mode": "slice2",
                "contract_type": "CDI",
                "fault_level": "NONE",
                "abusive_refusal": False,
                "eligibility_months": 5,
                "calculation_months": 5,
                "service_months_count": 5,
                "last_n_months_total_cents": 1500000,
                "last_3m_regular_cents": 900000,
                "last_3m_annual_bonus_cents": 0,
            },
        },
        {
            "id": "INAPT_121M_PREROUND",
            "label": "121m Inaptitude pre-rounding diff (-1 cent)",
            "theorem": "FrLaw.inaptitude_dominates_double_standard",
            "months": 121,
            "salary_eur": 3000.0,
            "regime": "inaptitude",
            "amount_eur": 15166.67,
            "diff_cents": -1,
            "lab_input": {
                "mode": "slice2",
                "contract_type": "CDI",
                "fault_level": "NONE",
                "abusive_refusal": False,
                "eligibility_months": 121,
                "calculation_months": 121,
                "service_months_count": 12,
                "last_n_months_total_cents": 3600000,
                "last_3m_regular_cents": 900000,
                "last_3m_annual_bonus_cents": 0,
            },
        },
    ]

    for sample in diff10k.get("oracle_cent_diffs_sample", [])[:15]:
        inp = sample["input"]
        sal_cents = max(
            inp["last_n_months_total_cents"] / max(1, inp["service_months_count"]),
            (inp["last_3m_regular_cents"] + (inp["last_3m_annual_bonus_cents"] / 4.0)) / 3.0,
        )
        canonical_witnesses.append(
            {
                "id": f"VEC_{sample['index']}",
                "label": f"Vector #{sample['index']}: IEEE-754 .5c midpoint ({inp['calculation_months']}m)",
                "theorem": "FrLaw.severance_monotone_cents",
                "months": int(inp["calculation_months"]),
                "salary_eur": round(sal_cents / 100.0, 2),
                "regime": "ieee754",
                "amount_eur": round(sample["dual"]["cents_half_up"] / 100.0, 2),
                "diff_cents": int(sample["diff_cents"]),
                "lab_input": {"mode": "slice1", **inp},
            }
        )

    return {
        "galaxy": {
            "total_cross_edges": total_cross_edges,
            "total_cross_pairs": total_cross_pairs,
            "included_edges": len(edges),
            "nodes": nodes_sorted,
            "edges": edges,
        },
        "witnesses": canonical_witnesses,
        "const_anchors": corpus_api.FALLBACK_CONST_ANCHORS,
        "fallback_edges": corpus_api.FALLBACK_EDGES,
        "entrenched_provisions": corpus_api.ENTRENCHED_PROVISIONS,
    }


def _build_corpus_alignment(root: Path) -> dict:
    res_dir = root / "fr-law-corpus" / "results"
    taxonomy_path = res_dir / "fault_taxonomy.json"
    catalog_path = res_dir / "theorems_catalog.json"
    summary_path = res_dir / "lean_corpus_summary.json"
    return {
        "fault_taxonomy": _load_json(taxonomy_path) if taxonomy_path.exists() else {},
        "theorems_catalog": _load_json(catalog_path) if catalog_path.exists() else {},
        "corpus_summary": _load_json(summary_path) if summary_path.exists() else {},
    }


def build_dashboard_data(root: Path, out_path: Path) -> dict:
    wa = _build_workspace_a(root)
    alignment = _build_corpus_alignment(root)
    atlas_3d = _build_atlas_3d(root, wa["datalog"]["codes"])
    payload = {
        "project": "codes-fr",
        "workspace_a": wa,
        "workspace_b": _build_workspace_b(root),
        "fault_taxonomy": alignment["fault_taxonomy"],
        "theorems_catalog": alignment["theorems_catalog"],
        "corpus_summary": {
            k: v
            for k, v in alignment["corpus_summary"].items()
            if k != "codes"
        },
        "atlas_3d": atlas_3d,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return payload


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="Build dashboard/static/data.json from audited workspace results.")
    parser.add_argument(
        "--out",
        type=Path,
        default=root / "dashboard" / "static" / "data.json",
        help="Output JSON path",
    )
    args = parser.parse_args()
    data = build_dashboard_data(root, args.out)
    wa = data["workspace_a"]
    wb = data["workspace_b"]
    print(
        json.dumps(
            {
                "out": str(args.out),
                "size_kb": round(args.out.stat().st_size / 1024.0, 1),
                "texts": wa["corpus"]["texts_count"],
                "active_articles": wa["corpus"]["active_articles"],
                "sccs": len(wa["datalog"]["sccs"]),
                "bill_full52_clauses": wa["bills"]["full52"]["patch_summary"]["total_operations"],
                "lean_theorems": len(wb["theorems"]),
                "slice1_vectors": wb["slice1_diff"]["total_vectors"],
                "slice2_vectors": wb["slice2_diff"]["total_vectors"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
