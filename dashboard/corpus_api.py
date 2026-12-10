"""Shared read-only corpus query, taxonomy, theorem library, and bill-linter helpers.

Used by both the live HTTP Dashboard API (`dashboard/server.py`) and the stdio MCP
server (`mcp_server.py`). Requires only Python standard library; uses `duckdb`
strictly in read-only mode when `fr-law-linker/data/snapshot.duckdb` is present,
falling back gracefully to prebuilt audited JSON artifacts in CI / minimal clones.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
import re
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
LINKER_DIR = ROOT / "fr-law-linker"
CORPUS_RESULTS_DIR = ROOT / "fr-law-corpus" / "results"
SEMANTICS_DIR = ROOT / "fr-law-semantics"
STATIC_DIR = ROOT / "dashboard" / "static"
DUCKDB_PATH = LINKER_DIR / "data" / "snapshot.duckdb"
SQLITE_PATH = LINKER_DIR / "data" / "legi_raw.sqlite"
DATALOG_DIR = LINKER_DIR / "results" / "datalog"

LEGIARTI_RE = re.compile(r"^LEGIARTI\d{12}$")
VALID_FAMILIES = {"", "reference", "numbering", "wording", "logic", "outdated"}

ENTRENCHED_PROVISIONS: dict[str, str] = {
    "LEGIARTI000019240655": (
        "Constitution du 4 octobre 1958, Art. 89 al. 5: "
        "\"La forme républicaine du Gouvernement ne peut faire l'objet d'une révision.\""
    ),
    "LEGIARTI000019240997": (
        "Constitution du 4 octobre 1958, Art. 1: "
        "\"La France est une République indivisible, laïque, démocratique et sociale.\""
    ),
}

# Verified T0 structural edges for CI/offline fallback when snapshot.duckdb is absent.
FALLBACK_EDGES: list[dict[str, str]] = [
    {
        "src_legi_id": "LEGIARTI000035644687",
        "src_raw_num": "R1234-1",
        "src_code_cid": "LEGITEXT000006072050",
        "src_code_titre": "Code du travail",
        "dst_legi_id": "LEGIARTI000035644154",
        "link_kind": "prose",
    },
    {
        "src_legi_id": "LEGIARTI000006900981",
        "src_raw_num": "L1226-14",
        "src_code_cid": "LEGITEXT000006072050",
        "src_code_titre": "Code du travail",
        "dst_legi_id": "LEGIARTI000035644154",
        "link_kind": "prose",
    },
    {
        "src_legi_id": "LEGIARTI000006527466",
        "src_raw_num": "18",
        "src_code_cid": "JORFTEXT000000571356",
        "src_code_titre": "Constitution du 4 octobre 1958",
        "dst_legi_id": "LEGIARTI000006527528",
        "link_kind": "prose",
    },
    {
        "src_legi_id": "LEGIARTI000006527483",
        "src_raw_num": "24",
        "src_code_cid": "JORFTEXT000000571356",
        "src_code_titre": "Constitution du 4 octobre 1958",
        "dst_legi_id": "LEGIARTI000006527528",
        "link_kind": "prose",
    },
    {
        "src_legi_id": "LEGIARTI000006527532",
        "src_raw_num": "30",
        "src_code_cid": "JORFTEXT000000571356",
        "src_code_titre": "Constitution du 4 octobre 1958",
        "dst_legi_id": "LEGIARTI000006527528",
        "link_kind": "prose",
    },
]

FALLBACK_CONST_ANCHORS: list[dict[str, str]] = [
    {
        "legi_id": "LEGIARTI000019240997",
        "code_cid": "JORFTEXT000000571356",
        "code_titre": "Constitution du 4 octobre 1958",
        "raw_num": "1",
        "etat": "VIGUEUR",
        "date_debut": "2008-07-25",
        "contenu_text": (
            "La France est une République indivisible, laïque, démocratique et sociale. "
            "Elle assure l'égalité devant la loi de tous les citoyens sans distinction d'origine, de race ou de religion."
        ),
    },
    {
        "legi_id": "LEGIARTI000049255019",
        "code_cid": "JORFTEXT000000571356",
        "code_titre": "Constitution du 4 octobre 1958",
        "raw_num": "34",
        "etat": "VIGUEUR",
        "date_debut": "2024-03-10",
        "contenu_text": (
            "La loi fixe les règles concernant : -les droits civiques et les garanties fondamentales "
            "accordées aux citoyens pour l'exercice des libertés publiques..."
        ),
    },
    {
        "legi_id": "LEGIARTI000019240655",
        "code_cid": "JORFTEXT000000571356",
        "code_titre": "Constitution du 4 octobre 1958",
        "raw_num": "89",
        "etat": "VIGUEUR",
        "date_debut": "2008-07-25",
        "contenu_text": (
            "L'initiative de la révision de la Constitution appartient concurremment au Président de la République "
            "sur proposition du Premier ministre et aux membres du Parlement... "
            "La forme républicaine du Gouvernement ne peut faire l'objet d'une révision."
        ),
    },
]


def _try_duckdb_connect() -> Any | None:
    if not DUCKDB_PATH.exists():
        return None
    try:
        import duckdb  # type: ignore

        return duckdb.connect(str(DUCKDB_PATH), read_only=True)
    except ImportError:
        return None


def data_mode() -> str:
    """Return active corpus backing mode (`duckdb` locally or `fallback_json` in CI)."""
    conn = _try_duckdb_connect()
    if conn is not None:
        conn.close()
        return "duckdb"
    return "fallback_json"


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def scope_metadata() -> dict[str, Any]:
    return {
        "t0_date": "2026-11-08",
        "corpus": "77 active French codified texts (165,470 active articles)",
        "not_legal_advice": True,
        "data_mode": data_mode(),
    }


def list_codes(query: str = "", sort_by: str = "internal_dangling", limit: int = 77) -> dict[str, Any]:
    limit = max(1, min(int(limit), 100))
    corpus_sum = _load_json(CORPUS_RESULTS_DIR / "lean_corpus_summary.json")
    data_path = STATIC_DIR / "data.json"
    top_map: dict[str, dict[str, Any]] = {}
    if data_path.exists():
        dash = _load_json(data_path)
        for item in dash.get("workspace_a", {}).get("datalog", {}).get("top_codes", []):
            top_map[item["code_cid"]] = item

    rows = []
    q_low = query.strip().lower()
    for c in corpus_sum.get("codes", []):
        cid = c["code_cid"]
        titre = c["titre"]
        if q_low and q_low not in titre.lower() and q_low not in cid.lower():
            continue
        extra = top_map.get(cid, {})
        active = int(c["active_articles"])
        dangling = int(c["internal_dangling"])
        rows.append(
            {
                "code_cid": cid,
                "titre": titre,
                "lean_module": f"FrLawCorpus.Gen.{c['slug']}",
                "active_articles": active,
                "internal_dangling": dangling,
                "same_code_dangling": int(c["same_code_dangling"]),
                "cross_code_dangling": int(c["cross_code_dangling"]),
                "abrogated_targets": int(c["abrogated_targets"]),
                "external_missing": int(c["external_missing"]),
                "def_faults": int(c.get("def_faults_count", c.get("def_faults", 0))),
                "hierarchy_debt": int(extra.get("hierarchy_debt", 0)),
                "dangling_per_1k": round(1000.0 * dangling / max(1, active), 2),
            }
        )

    allowed_sorts = {
        "internal_dangling",
        "abrogated_targets",
        "external_missing",
        "active_articles",
        "def_faults",
        "dangling_per_1k",
        "titre",
    }
    key = sort_by if sort_by in allowed_sorts else "internal_dangling"
    if key == "titre":
        rows.sort(key=lambda r: r["titre"])
    else:
        rows.sort(key=lambda r: (-float(r[key]), r["titre"]))

    return {
        "total_matching": len(rows),
        "codes": rows[:limit],
        "_meta_scope": scope_metadata(),
    }


def search_articles(query: str, code_cid: str = "", limit: int = 20) -> dict[str, Any]:
    q = query.strip()
    if not q:
        raise ValueError("Search query must be non-empty.")
    limit = max(1, min(int(limit), 50))
    code_cid = code_cid.strip()

    conn = _try_duckdb_connect()
    if conn is not None:
        try:
            like_pat = f"%{q}%"
            norm_pat = f"%{re.sub(r'[.\\s]+', '', q)}%"
            code_clause = "AND a.code_cid = ?" if code_cid else ""
            query_params = [q, like_pat, norm_pat, like_pat] + ([code_cid] if code_cid else []) + [q, limit]
            rows = conn.execute(
                f"""
                SELECT a.legi_id, a.code_cid, COALESCE(c.titre, a.code_cid) AS code_titre,
                       a.raw_num, a.etat, a.date_debut, a.contenu_text
                FROM articles a
                LEFT JOIN codes c ON a.code_cid = c.code_cid
                WHERE (
                    a.raw_num ILIKE ?
                    OR a.raw_num ILIKE ?
                    OR REPLACE(REPLACE(a.raw_num, '.', ''), ' ', '') ILIKE ?
                    OR a.contenu_text ILIKE ?
                )
                {code_clause}
                ORDER BY
                    CASE WHEN LOWER(a.raw_num) = LOWER(?) THEN 0 ELSE 1 END,
                    a.code_cid,
                    a.raw_num
                LIMIT ?
                """,
                query_params,
            ).fetchall()
            results = [
                {
                    "legi_id": r[0],
                    "code_cid": r[1],
                    "code_titre": r[2],
                    "raw_num": r[3] or "",
                    "etat": r[4] or "",
                    "date_debut": r[5] or "",
                    "excerpt": (r[6] or "")[:240] + ("..." if len(r[6] or "") > 240 else ""),
                    "legifrance_url": f"https://www.legifrance.gouv.fr/codes/article_lc/{r[0]}",
                }
                for r in rows
            ]
            return {"query": q, "count": len(results), "results": results, "_meta_scope": scope_metadata()}
        finally:
            conn.close()

    # Fallback mode (CI / minimal repo without DuckDB snapshot)
    pool: list[dict[str, Any]] = list(FALLBACK_CONST_ANCHORS)
    data_path = STATIC_DIR / "data.json"
    if data_path.exists():
        wb = _load_json(data_path).get("workspace_b", {})
        for art in [*wb.get("slice1_articles", []), *wb.get("slice2_articles", [])]:
            pool.append(
                {
                    "legi_id": art["legi_id"],
                    "code_cid": "LEGITEXT000006072050",
                    "code_titre": "Code du travail",
                    "raw_num": art.get("raw_num", ""),
                    "etat": art.get("etat", "VIGUEUR"),
                    "date_debut": art.get("date_debut", ""),
                    "contenu_text": art.get("excerpt", ""),
                }
            )
    q_low = q.lower()
    q_compact = re.sub(r"[.\s-]+", "", q_low)
    results = []
    for item in pool:
        if code_cid and item["code_cid"] != code_cid:
            continue
        hay = f"{item['legi_id']} {item['raw_num']} {item['contenu_text']}".lower()
        num_compact = re.sub(r"[.\s-]+", "", item["raw_num"].lower())
        if q_low in hay or (q_compact and q_compact in num_compact):
            results.append(
                {
                    "legi_id": item["legi_id"],
                    "code_cid": item["code_cid"],
                    "code_titre": item["code_titre"],
                    "raw_num": item["raw_num"],
                    "etat": item["etat"],
                    "date_debut": item["date_debut"],
                    "excerpt": item["contenu_text"][:240],
                    "legifrance_url": f"https://www.legifrance.gouv.fr/codes/article_lc/{item['legi_id']}",
                }
            )
    return {"query": q, "count": len(results[:limit]), "results": results[:limit], "_meta_scope": scope_metadata()}


def get_article_citations(legi_id: str, limit: int = 40) -> dict[str, Any]:
    if not LEGIARTI_RE.fullmatch(legi_id):
        raise ValueError(f"Invalid LEGIARTI identifier: {legi_id!r}")
    limit = max(1, min(int(limit), 100))

    conn = _try_duckdb_connect()
    if conn is not None:
        try:
            outgoing_rows = conn.execute(
                """
                SELECT dst_id, dst_cid, target_scope, typelien, sens, in_table
                FROM xml_links
                WHERE src_id = ?
                LIMIT ?
                """,
                [legi_id, limit],
            ).fetchall()
            incoming_rows = conn.execute(
                """
                SELECT l.src_id, a.raw_num, a.code_cid, COALESCE(c.titre, a.code_cid), l.typelien, l.sens
                FROM xml_links l
                LEFT JOIN articles a ON l.src_id = a.legi_id
                LEFT JOIN codes c ON a.code_cid = c.code_cid
                WHERE l.dst_id = ?
                LIMIT ?
                """,
                [legi_id, limit],
            ).fetchall()
            return {
                "legi_id": legi_id,
                "outgoing_count": len(outgoing_rows),
                "outgoing": [
                    {
                        "dst_id": r[0] or "",
                        "dst_code_cid": r[1] or "",
                        "target_scope": r[2] or "",
                        "link_kind": r[3] or "",
                        "sens": r[4] or "",
                        "via_table": bool(r[5]),
                    }
                    for r in outgoing_rows
                ],
                "incoming_count": len(incoming_rows),
                "incoming": [
                    {
                        "src_legi_id": r[0],
                        "src_raw_num": r[1] or "",
                        "src_code_cid": r[2] or "",
                        "src_code_titre": r[3] or "",
                        "link_kind": r[4] or "",
                        "sens": r[5] or "",
                    }
                    for r in incoming_rows
                ],
                "_meta_scope": scope_metadata(),
            }
        finally:
            conn.close()

    outgoing = [
        {"dst_id": e["dst_legi_id"], "dst_code_cid": e["src_code_cid"], "link_kind": e["link_kind"]}
        for e in FALLBACK_EDGES
        if e["src_legi_id"] == legi_id
    ]
    incoming = [
        {
            "src_legi_id": e["src_legi_id"],
            "src_raw_num": e["src_raw_num"],
            "src_code_cid": e["src_code_cid"],
            "src_code_titre": e["src_code_titre"],
            "link_kind": e["link_kind"],
        }
        for e in FALLBACK_EDGES
        if e["dst_legi_id"] == legi_id
    ]
    return {
        "legi_id": legi_id,
        "outgoing_count": len(outgoing[:limit]),
        "outgoing": outgoing[:limit],
        "incoming_count": len(incoming[:limit]),
        "incoming": incoming[:limit],
        "_meta_scope": scope_metadata(),
    }


def get_fault_taxonomy(family: str = "") -> dict[str, Any]:
    fam = family.strip().lower()
    if fam not in VALID_FAMILIES:
        raise ValueError(f"Unknown fault family {family!r}; expected one of {sorted(f for f in VALID_FAMILIES if f)}")
    payload = _load_json(CORPUS_RESULTS_DIR / "fault_taxonomy.json")
    entries = payload.get("entries", [])
    if fam:
        entries = [e for e in entries if e["family"] == fam]
    return {
        "schema_version": payload.get("schema_version", "1.0"),
        "aligned_with": payload.get("aligned_with"),
        "lean_module": payload.get("lean_module"),
        "grand_total": payload.get("grand_total"),
        "family_totals": payload.get("family_totals"),
        "filtered_family": fam or None,
        "entries": entries,
        "_meta_scope": scope_metadata(),
    }


def list_theorems(workspace: str = "", query: str = "") -> dict[str, Any]:
    ws = workspace.strip()
    q = query.strip().lower()
    payload = _load_json(CORPUS_RESULTS_DIR / "theorems_catalog.json")
    rows = payload.get("theorems", [])
    if ws:
        rows = [t for t in rows if t.get("workspace") == ws]
    if q:
        rows = [
            t
            for t in rows
            if q in t.get("name", "").lower()
            or q in t.get("summary", "").lower()
            or q in t.get("statement", "").lower()
            or q in t.get("slice", "").lower()
        ]
    return {
        "summary": payload.get("summary", {}),
        "count": len(rows),
        "theorems": rows,
        "_meta_scope": scope_metadata(),
    }


def lint_bill_abrogations(abrogate_ids: list[str], label: str = "") -> dict[str, Any]:
    if not isinstance(abrogate_ids, list) or not abrogate_ids:
        raise ValueError("abrogate_ids must be a non-empty list of LEGIARTI identifiers.")
    if len(abrogate_ids) > 50:
        raise ValueError("abrogate_ids accepts at most 50 identifiers per call.")

    clean_ids: list[str] = []
    seen: set[str] = set()
    for raw in abrogate_ids:
        aid = str(raw).strip()
        if not LEGIARTI_RE.fullmatch(aid):
            raise ValueError(f"Invalid LEGIARTI identifier in abrogate_ids: {aid!r}")
        if aid not in seen:
            seen.add(aid)
            clean_ids.append(aid)

    entrenchment_findings = [
        {"legi_id": aid, "reason": ENTRENCHED_PROVISIONS[aid]}
        for aid in clean_ids
        if aid in ENTRENCHED_PROVISIONS
    ]

    conn = _try_duckdb_connect()
    if conn is not None:
        try:
            placeholders = ",".join("?" for _ in clean_ids)
            total_row = conn.execute(
                f"""
                SELECT COUNT(DISTINCT (l.src_id, l.dst_id))
                FROM xml_links l
                JOIN articles src ON l.src_id = src.legi_id
                WHERE l.dst_id IN ({placeholders})
                  AND l.src_id NOT IN ({placeholders})
                  AND l.sens = 'cible'
                  AND l.typelien LIKE 'CITATION%'
                """,
                clean_ids + clean_ids,
            ).fetchone()
            broken_total = int(total_row[0]) if total_row else 0

            sample_rows = conn.execute(
                f"""
                SELECT DISTINCT l.src_id, src.raw_num, src.code_cid,
                       COALESCE(c.titre, src.code_cid) AS code_titre,
                       l.dst_id, l.typelien
                FROM xml_links l
                JOIN articles src ON l.src_id = src.legi_id
                LEFT JOIN codes c ON src.code_cid = c.code_cid
                WHERE l.dst_id IN ({placeholders})
                  AND l.src_id NOT IN ({placeholders})
                  AND l.sens = 'cible'
                  AND l.typelien LIKE 'CITATION%'
                ORDER BY src.code_cid, src.raw_num
                LIMIT 50
                """,
                clean_ids + clean_ids,
            ).fetchall()
            broken_refs = [
                {
                    "citing_legi_id": r[0],
                    "citing_raw_num": r[1] or "",
                    "citing_code_cid": r[2] or "",
                    "citing_code_titre": r[3] or "",
                    "abrogated_target": r[4],
                    "link_kind": r[5] or "",
                }
                for r in sample_rows
            ]

            target_rows = conn.execute(
                f"""
                SELECT a.legi_id, a.raw_num, COALESCE(c.titre, a.code_cid), a.etat
                FROM articles a
                LEFT JOIN codes c ON a.code_cid = c.code_cid
                WHERE a.legi_id IN ({placeholders})
                """,
                clean_ids,
            ).fetchall()
            targets_resolved = [
                {"legi_id": r[0], "raw_num": r[1] or "", "code_titre": r[2] or "", "etat": r[3] or ""}
                for r in target_rows
            ]
        finally:
            conn.close()
    else:
        matched = [
            e
            for e in FALLBACK_EDGES
            if e["dst_legi_id"] in seen and e["src_legi_id"] not in seen
        ]
        broken_total = len(matched)
        broken_refs = [
            {
                "citing_legi_id": e["src_legi_id"],
                "citing_raw_num": e["src_raw_num"],
                "citing_code_cid": e["src_code_cid"],
                "citing_code_titre": e["src_code_titre"],
                "abrogated_target": e["dst_legi_id"],
                "link_kind": e["link_kind"],
            }
            for e in matched
        ]
        targets_resolved = [{"legi_id": aid, "raw_num": "", "code_titre": "", "etat": "UNKNOWN_OFFLINE"} for aid in clean_ids]

    return {
        "label": label.strip() or f"Draft repeal of {len(clean_ids)} provision(s)",
        "abrogate_ids": clean_ids,
        "targets_resolved": targets_resolved,
        "broken_incoming_total": broken_total,
        "broken_incoming_sample": broken_refs,
        "entrenchment_warnings": entrenchment_findings,
        "lean_kernel_reference": "FrLawCorpus.Bill.lintBillOnCode",
        "_meta_scope": scope_metadata(),
    }
