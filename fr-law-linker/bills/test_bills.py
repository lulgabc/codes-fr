"""Unit and end-to-end Soufflé CI tests for Phase A4 (bills package)."""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import ValidationError
import pytest

from bills.check_patch import run_patch_ci
from bills.cli import run_bill_ci_cli
from bills.parse_bill import extract_dispositif_articles, parse_bill_slice
from bills.schema import InsertArticle, ParsedBillPatch, RepealArticle, ReplaceArticle, UnparsedClause

HTML_PATH = Path("bills/raw/pjl26-192.html")
META_PATH = Path("bills/raw/bill_meta.json")
DUCKDB_PATH = Path("data/snapshot.duckdb")


def test_schema_forbids_unknown_op_type() -> None:
    with pytest.raises(ValidationError):
        ParsedBillPatch.model_validate(
            {
                "bill_id": "TEST",
                "source_url": "https://example.org",
                "html_sha256": "0" * 64,
                "selected_bill_articles": ["Article 1"],
                "operations": [{"op_type": "ModifySubParagraph", "op_id": "X"}],
                "summary_counts": {},
            }
        )


def test_parse_real_pjl26_192_slice() -> None:
    meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    by_art = extract_dispositif_articles(HTML_PATH)
    patch = parse_bill_slice(
        by_art,
        meta["selected_bill_articles"],
        bill_id=meta["bill_id"],
        source_url=meta["source_url"],
        html_sha256=meta["html_sha256"],
    )

    # Article 10: compound repeal -> L. 614-2, L. 616-2 + structural division UnparsedClause
    art10_ops = [op for op in patch.operations if op.bill_article == "Article 10"]
    art10_reps = [op for op in art10_ops if isinstance(op, RepealArticle)]
    assert [op.canon_num for op in art10_reps] == ["614-2", "616-2"]
    assert any(isinstance(op, UnparsedClause) and op.reason == "STRUCTURAL_DIVISION_REPEAL" for op in art10_ops)

    # Article 26: Code de la consommation ops vs Loi 2005-102 non-codified unparsed clauses
    art26_ops = [op for op in patch.operations if op.bill_article == "Article 26"]
    assert any(isinstance(op, RepealArticle) and op.canon_num == "511-25-1" for op in art26_ops)
    assert any(
        isinstance(op, InsertArticle) and op.new_canon_num == "512-21-1" and op.after_canon_num == "512-21"
        for op in art26_ops
    )
    art26_non_codified = [
        op for op in art26_ops if isinstance(op, UnparsedClause) and op.reason == "NON_CODIFIED_STATUTE"
    ]
    assert len(art26_non_codified) == 2

    # Article 34: L. 5242-9-1 ReplaceArticle, 1° Le 3° -> SUB_ARTICLE_EDIT, L. 624-,6 preserved verbatim
    art34_ops = [op for op in patch.operations if op.bill_article == "Article 34"]
    assert any(isinstance(op, ReplaceArticle) and op.canon_num == "5242-9-1" for op in art34_ops)
    assert not any(
        isinstance(op, ReplaceArticle) and op.canon_num == "5241-4-6" for op in art34_ops
    )
    typo_ins = [
        op for op in art34_ops if isinstance(op, InsertArticle) and op.new_canon_num == "624-7"
    ]
    assert len(typo_ins) == 1
    assert typo_ins[0].after_article_raw == "L. 624-,6"
    assert typo_ins[0].after_canon_num == "624-,6"

    # Article 51: 6° nested sub-items collapsed to single SUB_ARTICLE_EDIT, IV -> EFFECTIVE_DATE_OR_TRANSITIONAL
    art51_ops = [op for op in patch.operations if op.bill_article == "Article 51"]
    assert sum(isinstance(op, ReplaceArticle) for op in art51_ops) == 4
    assert sum(isinstance(op, InsertArticle) for op in art51_ops) == 1
    assert sum(isinstance(op, RepealArticle) for op in art51_ops) == 1
    assert any(isinstance(op, UnparsedClause) and op.clause_ref == "Article 51 I 6°" and op.reason == "SUB_ARTICLE_EDIT" for op in art51_ops)
    assert any(isinstance(op, UnparsedClause) and op.clause_ref == "Article 51 IV" and op.reason == "EFFECTIVE_DATE_OR_TRANSITIONAL" for op in art51_ops)


def test_end_to_end_l3_direct_and_logical_alias_and_l2_faults() -> None:
    """Verify DIRECT_LEGI_ID, LOGICAL_ARTICLE_ALIAS, and L2 fault detection through Soufflé."""
    patch = ParsedBillPatch(
        bill_id="SYNTH-TEST-CI",
        source_url="https://www.legifrance.gouv.fr/",
        html_sha256="0" * 64,
        selected_bill_articles=["Article test"],
        operations=[
            # Direct LEGIARTI L3 hit: Code des douanes L. 222-2 (LEGIARTI000053805373) cited by L. 542-1
            RepealArticle(
                op_id="REP-DOUANE",
                bill_article="Article test",
                clause_ref="Article test I 1°",
                target_code_raw="code des douanes",
                target_article_raw="L. 222-2",
                norm_level="L",
                canon_num="222-2",
                raw_clause="1° L'article L. 222-2 du code des douanes est abrogé.",
            ),
            # Logical alias L3 hit: Code de la santé publique L. 1111-24 (>= 30 citations across 4 codes)
            RepealArticle(
                op_id="REP-CSP",
                bill_article="Article test",
                clause_ref="Article test I 2°",
                target_code_raw="code de la santé publique",
                target_article_raw="L. 1111-24",
                norm_level="L",
                canon_num="1111-24",
                raw_clause="2° L'article L. 1111-24 du code de la santé publique est abrogé.",
            ),
            # Synthetic inserted article citing both a bill-repealed article and a missing article
            InsertArticle(
                op_id="INS-TEST",
                bill_article="Article test",
                clause_ref="Article test II",
                target_code_raw="code de la santé publique",
                after_article_raw="L. 1111-24",
                after_norm_level="L",
                after_canon_num="1111-24",
                new_article_raw="L. 9999-1",
                new_norm_level="L",
                new_canon_num="9999-1",
                quoted_text=(
                    "Art. L. 9999-1. – Sans préjudice de l’article L. 1111-24 et de "
                    "l’article L. 9999-888 du code de la santé publique."
                ),
                raw_clause="II. – Après l'article L. 1111-24, est inséré un article L. 9999-1...",
            ),
        ],
        summary_counts={"total_operations": 3, "parsed_whole_article_operations": 3, "UnparsedClause": 0},
    )

    report = run_patch_ci(patch, DUCKDB_PATH)
    assert report["souffle_ci_runtime_sec"] < 30.0

    l3_items = report["l3_repeal_impact_77_texts"]["items"]
    direct_douane = [
        i
        for i in l3_items
        if i["op_id"] == "REP-DOUANE"
        and i["citing_legi_id"] == "LEGIARTI000053807079"
        and i["match_mode"] == "DIRECT_LEGI_ID"
    ]
    assert len(direct_douane) == 1

    csp_hits = [i for i in l3_items if i["op_id"] == "REP-CSP"]
    assert len(csp_hits) >= 30
    assert len({i["citing_code"] for i in csp_hits}) >= 4
    assert any(i["creates_hierarchy_debt"] is True for i in csp_hits)
    assert all(i["match_mode"] == "LOGICAL_ARTICLE_ALIAS" for i in csp_hits)

    l2_statuses = {i["target_article"]: i["status"] for i in report["l2_inserted_citation_validity"]["items"]}
    assert l2_statuses["L 1111-24"] == "CITES_REPEALED_IN_BILL"
    assert l2_statuses["L 9999-888"] == "TARGET_NOT_FOUND"


def test_generic_bill_cli_all_articles_on_local_html(tmp_path: Path) -> None:
    sample_html = tmp_path / "mini_bill.html"
    sample_html.write_text(
        """
        <html><body><article>
          <p class="TCNumArticle as-text toc-article dispositif">Article 1er</p>
          <p class="TCTexte as-text dispositif">I. – Le code de la consommation est ainsi modifié :</p>
          <p class="TCTexte as-text dispositif">1° L’article L. 511-25-1 est abrogé.</p>
          <p class="TCNumArticle as-text toc-article dispositif">Article 2</p>
          <p class="TCTexte as-text dispositif">I. – Le code de la santé publique est ainsi modifié :</p>
          <p class="TCTexte as-text dispositif">1° L’article L. 1111-24 est abrogé.</p>
        </article></body></html>
        """,
        encoding="utf-8",
    )
    out_dir = tmp_path / "cli_out"
    report = run_bill_ci_cli(
        html_path=sample_html,
        bill_id="MINI-BILL-TEST",
        all_articles=True,
        duckdb_path=DUCKDB_PATH,
        out_dir=out_dir,
    )
    assert report["bill_id"] == "MINI-BILL-TEST"
    assert report["patch_summary"]["RepealArticle"] == 2
    assert report["l3_repeal_impact_77_texts"]["total_impacted_articles"] >= 30
    assert (out_dir / "parsed_patch.json").exists()
    assert (out_dir / "lint_report.json").exists()
    assert (out_dir / "lint_summary.md").exists()
