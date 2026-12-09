"""Exit Gate A4 automated verification script."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re

import duckdb

from bills.schema import ParsedBillPatch

LEGIFRANCE_ART_URL = "https://www.legifrance.gouv.fr/codes/article_lc/{}"
_LEGIARTI_RE = re.compile(r"^LEGIARTI\d{12}$")


def verify_gate_a4() -> None:
    meta_path = Path("bills/raw/bill_meta.json")
    html_path = Path("bills/raw/pjl26-192.html")
    slice_path = Path("bills/raw/pjl26-192_slice.txt")
    parsed_path = Path("results/bills/parsed_patch.json")
    report_path = Path("results/bills/lint_report.json")
    summary_path = Path("results/bills/lint_summary.md")
    duckdb_path = Path("data/snapshot.duckdb")

    for req in (meta_path, html_path, slice_path, parsed_path, report_path, summary_path, duckdb_path):
        assert req.exists() and req.stat().st_size > 0, f"Missing/empty required artifact: {req}"

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    actual_sha = hashlib.sha256(html_path.read_bytes()).hexdigest()
    assert actual_sha == meta["html_sha256"], f"HTML SHA mismatch: {actual_sha} != {meta['html_sha256']}"

    patch = ParsedBillPatch.model_validate_json(parsed_path.read_text(encoding="utf-8"))
    assert patch.bill_id == meta["bill_id"]
    assert patch.html_sha256 == actual_sha

    allowed_ops = {"RepealArticle", "InsertArticle", "ReplaceArticle", "UnparsedClause"}
    assert all(op.op_type in allowed_ops for op in patch.operations)
    assert any(op.op_type == "RepealArticle" for op in patch.operations), "No RepealArticle operations"
    assert any(op.op_type == "UnparsedClause" for op in patch.operations), "No UnparsedClause disclosures"

    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["souffle_ci_runtime_sec"] < 30.0, f"Soufflé exceeded 30s: {report['souffle_ci_runtime_sec']}"
    assert report["unparsed_clause_disclosure"]["count"] > 0

    # Provenance check on L1 and L2 items
    for item in report["l1_target_existence"]["items"]:
        if "legi_id" in item:
            lid = item["legi_id"]
            assert _LEGIARTI_RE.match(lid), f"Invalid L1 LEGIARTI ID: {lid}"
            assert item["url"] == LEGIFRANCE_ART_URL.format(lid)
        if "anchor_legi_id" in item:
            aid = item["anchor_legi_id"]
            assert _LEGIARTI_RE.match(aid), f"Invalid anchor LEGIARTI ID: {aid}"
            assert item["anchor_url"] == LEGIFRANCE_ART_URL.format(aid)

    for item in report["l2_inserted_citation_validity"]["items"]:
        if item.get("resolved_legi_id"):
            lid = item["resolved_legi_id"]
            assert _LEGIARTI_RE.match(lid), f"Invalid L2 LEGIARTI ID: {lid}"
            assert item["resolved_url"] == LEGIFRANCE_ART_URL.format(lid)

    # Full L3 provenance and DuckDB text cross-check
    l3_items = report["l3_repeal_impact_77_texts"]["items"]
    assert len(l3_items) > 0, "Expected non-empty L3 impact list"

    conn = duckdb.connect(str(duckdb_path), read_only=True)
    for item in l3_items:
        rep_id = item["repealed_legi_id"]
        src_id = item["citing_legi_id"]
        assert _LEGIARTI_RE.match(rep_id), f"Invalid repealed_legi_id: {rep_id}"
        assert _LEGIARTI_RE.match(src_id), f"Invalid citing_legi_id: {src_id}"
        assert item["repealed_url"] == LEGIFRANCE_ART_URL.format(rep_id)
        assert item["citing_url"] == LEGIFRANCE_ART_URL.format(src_id)
        assert item["repealed_article_excerpt"].strip(), f"Empty repealed excerpt on {rep_id}"
        assert item["citing_article_excerpt"].strip(), f"Empty citing excerpt on {src_id}"

        rep_row = conn.execute("SELECT contenu_text FROM articles WHERE legi_id = ?", [rep_id]).fetchone()
        src_row = conn.execute("SELECT contenu_text FROM articles WHERE legi_id = ?", [src_id]).fetchone()
        assert rep_row is not None and rep_row[0], f"Missing repealed article in DuckDB: {rep_id}"
        assert src_row is not None and src_row[0], f"Missing citing article in DuckDB: {src_id}"
    conn.close()

    print(
        f"Exit Gate A4 PASSED: {len(patch.operations)} bill clauses "
        f"({patch.summary_counts['parsed_whole_article_operations']} whole-article ops), "
        f"Soufflé CI={report['souffle_ci_runtime_sec']}s, "
        f"L3 impacted={len(l3_items)} articles across {report['l3_repeal_impact_77_texts']['impacted_codes_count']} codes."
    )


if __name__ == "__main__":
    verify_gate_a4()
