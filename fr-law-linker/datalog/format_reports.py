"""Convert raw Soufflé TSV outputs into full-provenance RFC-4180 CSVs and run_meta.json."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import re

import duckdb

LEGIFRANCE_ART_URL = "https://www.legifrance.gouv.fr/codes/article_lc/{}"
_ARTI_RE = re.compile(r"^(?:LEGI|JORF)ARTI\d{12}$")


def _art_url(legi_id: str) -> str:
    return LEGIFRANCE_ART_URL.format(legi_id) if _ARTI_RE.match(legi_id) else ""


def _read_tsv(path: Path) -> list[list[str]]:
    if not path.exists():
        return []
    rows: list[list[str]] = []
    with path.open("r", encoding="utf-8", newline="") as fh:
        for line in fh:
            rows.append(line.rstrip("\r\n").split("\t"))
    return rows


def _write_csv(path: Path, headers: list[str], rows: list[list[str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(headers)
        writer.writerows(rows)


def format_reports(
    out_dir: Path = Path("datalog/out"),
    results_dir: Path = Path("results/datalog"),
    duckdb_path: Path = Path("data/snapshot.duckdb"),
    souffle_seconds: float = 0.0,
) -> dict[str, object]:
    results_dir.mkdir(parents=True, exist_ok=True)
    conn = duckdb.connect(str(duckdb_path), read_only=True)
    meta_map = dict(conn.execute("SELECT key, value FROM snapshot_meta").fetchall())
    conn.close()

    # 1. internal_dangling.csv
    id_raw = sorted(_read_tsv(out_dir / "internal_dangling.csv"))
    id_rows = [
        [r[0], _art_url(r[0]), r[1], r[2], _art_url(r[2]), r[3], r[4], r[5], r[6]]
        for r in id_raw
    ]
    _write_csv(
        results_dir / "internal_dangling.csv",
        ["src_id", "src_url", "src_code_cid", "dst_id", "dst_url", "dst_cid", "in_table", "is_overseas_table", "dst_titre"],
        id_rows,
    )

    # 2. abrogated_targets.csv
    at_raw = sorted(_read_tsv(out_dir / "abrogated_targets.csv"))
    at_rows = [
        [r[0], _art_url(r[0]), r[1], r[2], _art_url(r[2]), r[3], r[4], r[5], r[6], r[7]]
        for r in at_raw
    ]
    _write_csv(
        results_dir / "abrogated_targets.csv",
        ["src_id", "src_url", "src_code_cid", "dst_id", "dst_url", "dst_code_cid", "dst_etat", "in_table", "is_overseas_table", "dst_titre"],
        at_rows,
    )

    # 3. hierarchy_debt.csv
    hd_raw = sorted(_read_tsv(out_dir / "hierarchy_debt.csv"))
    hd_rows = [
        [r[0], r[1], _art_url(r[1]), r[2], r[3], r[4], _art_url(r[4]), r[5], r[6], r[7], r[8]]
        for r in hd_raw
    ]
    _write_csv(
        results_dir / "hierarchy_debt.csv",
        ["debt_kind", "src_id", "src_url", "src_code_cid", "src_level", "dst_id", "dst_url", "dst_code_cid", "dst_level", "dst_etat", "in_table"],
        hd_rows,
    )

    # 4. external_missing.csv
    em_raw = sorted(_read_tsv(out_dir / "external_missing.csv"))
    em_rows = [
        [r[0], _art_url(r[0]), r[1], r[2], r[3], r[4], r[5], r[6]]
        for r in em_raw
    ]
    _write_csv(
        results_dir / "external_missing.csv",
        ["src_id", "src_url", "src_code_cid", "dst_id", "dst_cid", "target_scope", "in_table", "dst_titre"],
        em_rows,
    )

    # 5. citation_cycles.csv
    cc_raw = sorted(_read_tsv(out_dir / "citation_cycles.csv"))
    cc_rows = [
        [r[0], r[1], _art_url(r[1]), r[2], r[3], r[4]]
        for r in cc_raw
    ]
    _write_csv(
        results_dir / "citation_cycles.csv",
        ["scc_id", "legi_id", "legi_url", "code_cid", "norm_level", "canon_num"],
        cc_rows,
    )

    # 6. fault_blame.csv
    fb_raw = sorted(_read_tsv(out_dir / "fault_blame.csv"))
    fb_rows = [
        [r[0], r[1], _art_url(r[1]), r[2], r[3], _art_url(r[3]), r[4], r[5], r[6], r[7]]
        for r in fb_raw
    ]
    _write_csv(
        results_dir / "fault_blame.csv",
        ["fault_kind", "src_id", "src_url", "src_code_cid", "dst_id", "dst_url", "modifier_id", "rel_type", "modifier_scope", "modifier_titre"],
        fb_rows,
    )

    em_scope_counts: dict[str, int] = {}
    for r in em_rows:
        em_scope_counts[r[5]] = em_scope_counts.get(r[5], 0) + 1

    hd_kind_counts: dict[str, int] = {}
    for r in hd_rows:
        hd_kind_counts[r[0]] = hd_kind_counts.get(r[0], 0) + 1

    fb_kind_counts: dict[str, int] = {}
    for r in fb_rows:
        fb_kind_counts[r[0]] = fb_kind_counts.get(r[0], 0) + 1

    summary = {
        "t0_date": meta_map.get("t0_date", ""),
        "mode": meta_map.get("mode", ""),
        "souffle_seconds": round(souffle_seconds, 3),
        "counts": {
            "internal_dangling": len(id_rows),
            "abrogated_targets": len(at_rows),
            "hierarchy_debt": len(hd_rows),
            "external_missing": len(em_rows),
            "citation_cycles": len(cc_rows),
            "fault_blame": len(fb_rows),
        },
        "splits": {
            "internal_dangling": {
                "prose": sum(1 for r in id_rows if r[6] == "false"),
                "table": sum(1 for r in id_rows if r[6] == "true"),
            },
            "abrogated_targets": {
                "prose": sum(1 for r in at_rows if r[7] == "false"),
                "table": sum(1 for r in at_rows if r[7] == "true"),
            },
            "hierarchy_debt_by_kind": hd_kind_counts,
            "external_missing_by_scope": em_scope_counts,
            "citation_cycles_sccs": len({r[0] for r in cc_rows}),
            "fault_blame_by_kind": fb_kind_counts,
        },
    }
    (results_dir / "run_meta.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Format Soufflé reports to results/datalog/")
    parser.add_argument("--out-dir", type=Path, default=Path("datalog/out"))
    parser.add_argument("--results-dir", type=Path, default=Path("results/datalog"))
    parser.add_argument("--duckdb", type=Path, default=Path("data/snapshot.duckdb"))
    parser.add_argument("--souffle-seconds", type=float, default=0.0)
    args = parser.parse_args()
    summary = format_reports(
        out_dir=args.out_dir,
        results_dir=args.results_dir,
        duckdb_path=args.duckdb,
        souffle_seconds=args.souffle_seconds,
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
