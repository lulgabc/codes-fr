"""Export DuckDB T0 snapshot relations into sanitized TSV .facts files for Soufflé."""

from __future__ import annotations

import argparse
from pathlib import Path
import re

import duckdb

_CTRL_RE = re.compile(r"[\t\r\n]+")


def _clean(val: object) -> str:
    if val is None:
        return ""
    return _CTRL_RE.sub(" ", str(val)).strip()


def _write_tsv(path: Path, rows: list[tuple[str, ...]]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write("\t".join(row) + "\n")


def export_facts(
    duckdb_path: Path = Path("data/snapshot.duckdb"),
    facts_dir: Path = Path("datalog/facts"),
) -> dict[str, int]:
    facts_dir.mkdir(parents=True, exist_ok=True)
    conn = duckdb.connect(str(duckdb_path), read_only=True)

    counts: dict[str, int] = {}

    # 1. active_article.facts: (legi_id, code_cid, parent_code_cid, norm_level, canon_num, etat, is_overseas_table)
    active_rows = [
        (
            _clean(r[0]),
            _clean(r[1]),
            _clean(r[2]),
            _clean(r[3]),
            _clean(r[4]),
            _clean(r[5]),
            "true" if r[6] else "false",
        )
        for r in conn.execute(
            """
            SELECT legi_id, code_cid, parent_code_cid, norm_level, canon_num, etat, is_overseas_table
            FROM articles
            """
        ).fetchall()
    ]
    _write_tsv(facts_dir / "active_article.facts", active_rows)
    counts["active_article"] = len(active_rows)

    # 2. known_article.facts: union of articles + target_article_meta (dedup by legi_id, preferring articles)
    known_map: dict[str, tuple[str, str, str, str, str, str]] = {}
    for r in active_rows:
        known_map[r[0]] = (r[0], r[1], r[2], r[3], r[4], r[5])
    for r in conn.execute(
        """
        SELECT legi_id, code_cid, parent_code_cid, norm_level, canon_num, etat
        FROM target_article_meta
        """
    ).fetchall():
        lid = _clean(r[0])
        if lid not in known_map:
            known_map[lid] = (
                lid,
                _clean(r[1]),
                _clean(r[2]),
                _clean(r[3]),
                _clean(r[4]),
                _clean(r[5]),
            )
    known_rows = list(known_map.values())
    _write_tsv(facts_dir / "known_article.facts", known_rows)
    counts["known_article"] = len(known_rows)

    # 3. code_family.facts: (code_cid, parent_code_cid, titre)
    code_rows = [
        (_clean(r[0]), _clean(r[1]), _clean(r[2]))
        for r in conn.execute(
            "SELECT code_cid, parent_code_cid, titre FROM codes"
        ).fetchall()
    ]
    _write_tsv(facts_dir / "code_family.facts", code_rows)
    counts["code_family"] = len(code_rows)

    # 4. external_entity.facts: (entity_id, source_scope)
    ext_rows_raw = conn.execute(
        "SELECT entity_id, cid, titre, source_scope FROM external_index"
    ).fetchall()
    ext_title_map: dict[str, str] = {}
    ext_scope_map: dict[str, str] = {}
    ext_rows: list[tuple[str, str]] = []
    for eid, cid, titre, scope in ext_rows_raw:
        ceid = _clean(eid)
        ccid = _clean(cid)
        ctitre = _clean(titre)
        cscope = _clean(scope)
        ext_rows.append((ceid, cscope))
        ext_scope_map[ceid] = cscope
        if ceid not in ext_title_map and ctitre:
            ext_title_map[ceid] = ctitre
        if ccid and ccid not in ext_title_map and ctitre:
            ext_title_map[ccid] = ctitre
    _write_tsv(facts_dir / "external_entity.facts", ext_rows)
    counts["external_entity"] = len(ext_rows)

    # 5. citation_link.facts: (src_id, dst_id, dst_cid, in_table, target_scope, dst_titre)
    citation_rows = [
        (
            _clean(r[0]),
            _clean(r[1]),
            _clean(r[2]),
            "true" if r[3] else "false",
            _clean(r[4]),
            _clean(r[5]),
        )
        for r in conn.execute(
            """
            SELECT src_id, dst_id, dst_cid, in_table, target_scope, dst_titre
            FROM xml_links
            WHERE sens = 'source' AND typelien = 'CITATION'
            """
        ).fetchall()
    ]
    _write_tsv(facts_dir / "citation_link.facts", citation_rows)
    counts["citation_link"] = len(citation_rows)

    # 6. blame_edge.facts: (article_id, modifier_id, rel_type, modifier_scope, modifier_titre)
    target_to_cid: dict[str, str] = {
        lid: val[1] for lid, val in known_map.items() if val[1]
    }

    blame_set: set[tuple[str, str, str, str, str]] = set()
    blame_query = conn.execute(
        """
        SELECT src_id, dst_id, dst_cid, dst_titre, typelien, sens
        FROM xml_links
        WHERE typelien IN ('MODIFICATION', 'CREATION', 'MODIFIE', 'CREE')
        """
    ).fetchall()
    for src_id, dst_id, dst_cid, dst_titre, typelien, sens in blame_query:
        csrc = _clean(src_id)
        cdst = _clean(dst_id)
        cdst_cid = _clean(dst_cid)
        cdst_titre = _clean(dst_titre)
        crel = _clean(typelien)

        if sens == "source":
            article_id = csrc
            modifier_id = cdst_cid or target_to_cid.get(cdst, "") or cdst
            modifier_titre = cdst_titre or ext_title_map.get(modifier_id, "")
        else:
            article_id = cdst
            modifier_id = cdst_cid or target_to_cid.get(csrc, "") or csrc
            modifier_titre = ext_title_map.get(modifier_id, "") or ext_title_map.get(csrc, "")

        if not article_id or not modifier_id:
            continue

        if modifier_id in ext_scope_map:
            modifier_scope = "EXTERNAL_IN_LEGI"
        elif modifier_id.startswith("JORFTEXT"):
            modifier_scope = "UNCONSOLIDATED_JORF"
        else:
            modifier_scope = "OTHER"

        blame_set.add((article_id, modifier_id, crel, modifier_scope, modifier_titre))

    blame_rows = sorted(blame_set)
    _write_tsv(facts_dir / "blame_edge.facts", blame_rows)
    counts["blame_edge"] = len(blame_rows)

    conn.close()
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Export DuckDB snapshot to Soufflé .facts")
    parser.add_argument("--duckdb", type=Path, default=Path("data/snapshot.duckdb"))
    parser.add_argument("--out-dir", type=Path, default=Path("datalog/facts"))
    args = parser.parse_args()
    counts = export_facts(args.duckdb, args.out_dir)
    for k, v in counts.items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    main()
