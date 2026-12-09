"""Snapshot integrity and temporal uniqueness invariants for data/snapshot.duckdb."""

from __future__ import annotations

import json
from pathlib import Path
import re
import sqlite3
import sys

import duckdb

from etl.normalize import NormLevel

CGI_CID = "LEGITEXT000006069577"
CGI_ANNEX_CIDS = (
    "LEGITEXT000006069568",
    "LEGITEXT000006069569",
    "LEGITEXT000006069574",
    "LEGITEXT000006069576",
)
LEGI_ID_RE = re.compile(r"^(?:LEGI|JORF)ARTI\d{12}$")


def _load_accounted_ids(
    anomalies_path: Path,
    known_dups_path: Path,
    sqlite_path: Path,
) -> set[str]:
    accounted: set[str] = set()
    if anomalies_path.exists():
        text = anomalies_path.read_text(encoding="utf-8", errors="replace")
        accounted.update(re.findall(r"LEGIARTI\d{12}", text))

    if known_dups_path.exists():
        data = json.loads(known_dups_path.read_text(encoding="utf-8"))
        for entry in data.get("entries", []):
            accounted.update(entry.get("legi_ids", []))

    if sqlite_path.exists():
        sconn = sqlite3.connect(f"file:{sqlite_path}?mode=ro", uri=True)
        for (aid,) in sconn.execute(
            "SELECT DISTINCT id FROM duplicate_files WHERE sous_dossier = 'article'"
        ):
            accounted.add(aid)
        sconn.close()

    return accounted


def check_invariants(
    duckdb_path: Path = Path("data/snapshot.duckdb"),
    meta_path: Path = Path("data/raw/snapshot_meta.json"),
    anomalies_path: Path = Path("audit/upstream_dila_anomalies.txt"),
    known_dups_path: Path = Path("audit/known_dila_duplicates.json"),
    sqlite_path: Path = Path("data/legi_raw.sqlite"),
) -> dict[str, object]:
    raw_meta = json.loads(meta_path.read_text(encoding="utf-8"))
    t0_date = raw_meta["t0_date"]

    conn = duckdb.connect(str(duckdb_path), read_only=True)

    # 1. Required tables non-empty
    counts: dict[str, int] = {}
    for tbl in ("codes", "articles", "xml_links", "external_index", "snapshot_meta"):
        cnt = conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
        assert cnt > 0, f"Table {tbl} is empty"
        counts[tbl] = cnt

    # 2. snapshot_meta matches data/raw/snapshot_meta.json
    db_meta = dict(conn.execute("SELECT key, value FROM snapshot_meta").fetchall())
    assert db_meta.get("t0_date") == t0_date, f"t0_date mismatch: {db_meta}"
    assert db_meta.get("tarball_sha256") == raw_meta["sha256"], "tarball_sha256 mismatch"

    # 3. Temporal validity & status discipline
    bad_etat = conn.execute(
        "SELECT COUNT(*) FROM articles WHERE etat NOT IN ('VIGUEUR', 'ABROGE_DIFF')"
    ).fetchone()[0]
    assert bad_etat == 0, f"Found {bad_etat} invalid etat rows"

    bad_dates = conn.execute(
        """
        SELECT COUNT(*) FROM articles
        WHERE date_debut > ?
           OR (date_fin != '' AND date_fin <= ?)
           OR (date_fin != '' AND date_debut = date_fin)
        """,
        [t0_date, t0_date],
    ).fetchone()[0]
    assert bad_dates == 0, f"Found {bad_dates} out-of-window articles for T0={t0_date}"

    # 4. Enum & ID format validity on 100% of articles
    valid_levels = {lvl.value for lvl in NormLevel}
    bad_levels = conn.execute(
        "SELECT DISTINCT norm_level FROM articles"
    ).fetchall()
    bad_level_vals = {r[0] for r in bad_levels} - valid_levels
    assert not bad_level_vals, f"Invalid norm_level values: {bad_level_vals}"

    bad_tbl_status = conn.execute(
        "SELECT COUNT(*) FROM articles WHERE table_status NOT IN ('NONE', 'MIXED', 'TABLE_ONLY')"
    ).fetchone()[0]
    assert bad_tbl_status == 0, f"Invalid table_status count: {bad_tbl_status}"

    bad_ids = [
        r[0]
        for r in conn.execute("SELECT legi_id FROM articles").fetchall()
        if not LEGI_ID_RE.match(r[0])
    ]
    assert not bad_ids, f"Malformed legi_ids: {bad_ids[:5]}"

    # 5. All 4 CGI Annexes map to CGI parent_code_cid
    annex_parents = conn.execute(
        "SELECT code_cid, parent_code_cid FROM codes WHERE code_cid = ANY(?)",
        [list(CGI_ANNEX_CIDS)],
    ).fetchall()
    assert len(annex_parents) == 4, f"Expected 4 CGI annexes, got {annex_parents}"
    for cid, parent in annex_parents:
        assert parent == CGI_CID, f"CGI annex {cid} has parent {parent} != {CGI_CID}"

    # 6. 1958 Constitution present under both JORFTEXT and LEGITEXT
    const_cnt = conn.execute(
        """
        SELECT COUNT(*) FROM external_index
        WHERE entity_id IN ('JORFTEXT000000571356', 'LEGITEXT000006071194')
        """
    ).fetchone()[0]
    assert const_cnt == 2, f"Missing 1958 Constitution entries in external_index ({const_cnt}/2)"

    # 7. Workspace B pilot slice present and VIGUEUR
    wsb_rows = conn.execute(
        """
        SELECT norm_level, canon_num, etat, legi_id
        FROM articles
        WHERE code_cid = 'LEGITEXT000006072050'
          AND ((norm_level = 'L' AND canon_num = '1234-9')
            OR (norm_level = 'R' AND canon_num IN ('1234-1', '1234-2', '1234-4')))
        ORDER BY norm_level, canon_num
        """
    ).fetchall()
    assert len(wsb_rows) == 4, f"Workspace B slice incomplete: {wsb_rows}"
    assert all(r[2] == "VIGUEUR" for r in wsb_rows), f"Non-VIGUEUR in Workspace B slice: {wsb_rows}"

    # 8. Temporal uniqueness on (code_cid, section_id, norm_level, canon_num)
    accounted_ids = _load_accounted_ids(anomalies_path, known_dups_path, sqlite_path)
    dups = conn.execute(
        """
        SELECT code_cid, section_id, norm_level, canon_num,
               COUNT(*) AS n, LIST(legi_id) AS ids, LIST(etat) AS etats
        FROM articles
        WHERE etat IN ('VIGUEUR', 'ABROGE_DIFF')
        GROUP BY code_cid, section_id, norm_level, canon_num
        HAVING COUNT(*) > 1
        """
    ).fetchall()

    unaccounted: list[tuple] = []
    for code_cid, section_id, norm_level, canon_num, n, ids, etats in dups:
        if not any(lid in accounted_ids for lid in ids):
            unaccounted.append((code_cid, section_id, norm_level, canon_num, ids, etats))

    assert not unaccounted, f"Unaccounted duplicate active articles: {unaccounted[:10]}"

    table_stats = dict(
        conn.execute(
            "SELECT table_status, COUNT(*) FROM articles GROUP BY table_status"
        ).fetchall()
    )
    overseas_cnt = conn.execute(
        "SELECT COUNT(*) FROM articles WHERE is_overseas_table"
    ).fetchone()[0]
    in_table_links = conn.execute(
        "SELECT COUNT(*) FROM xml_links WHERE sens = 'source' AND in_table"
    ).fetchone()[0]

    conn.close()
    return {
        "mode": db_meta["mode"],
        "t0_date": t0_date,
        "counts": counts,
        "table_status": table_stats,
        "overseas_tables": overseas_cnt,
        "in_table_source_links": in_table_links,
        "duplicate_groups": len(dups),
        "unaccounted_duplicates": len(unaccounted),
    }


def main() -> None:
    try:
        summary = check_invariants()
    except AssertionError as exc:
        print(f"INVARIANT FAILED: {exc}", file=sys.stderr)
        sys.exit(1)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
