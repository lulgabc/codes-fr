"""Unit tests for F1 plain-text citation parser and F2 external classifier."""

import csv
import hashlib
import json
from pathlib import Path

import pytest

from analyzers.f1_plaintext import extract_citations_from_text
from analyzers.f2_classify_ext import classify_external_row
from analyzers.verify_gate_a3 import verify_gate_a3


def test_f1_range_expansion_prefixed() -> None:
    res = extract_citations_from_text(
        "Conformément aux articles L. 123-1 à L. 123-4 du présent code.",
        src_code_cid="LEGITEXT000006072050",
    )
    assert len(res) == 1
    assert res[0].category == "RANGE_EXPANSION"
    assert "L 123-1; L 123-2; L 123-3; L 123-4 (n=4)" == res[0].normalized_targets
    assert res[0].target_code_hint == "SELF_CODE:LEGITEXT000006072050"


def test_f1_range_expansion_inherited_prefix() -> None:
    res = extract_citations_from_text("Voir les articles R. 1234-1 à 1234-4.")
    assert len(res) == 1
    assert res[0].category == "RANGE_EXPANSION"
    assert "(n=4)" in res[0].normalized_targets
    assert "R 1234-4" in res[0].normalized_targets


def test_f1_range_expansion_rejects_huge_or_descending_span() -> None:
    assert extract_citations_from_text("Voir les articles L. 100-5 à L. 100-2.") == []
    assert extract_citations_from_text("Voir les articles L. 100-1 à L. 100-200.") == []


def test_f1_compound_list() -> None:
    res = extract_citations_from_text(
        "Les dispositions des articles L. 111-1, L. 111-2 et L. 111-4 sont applicables."
    )
    assert len(res) == 1
    assert res[0].category == "COMPOUND_LIST"
    assert res[0].normalized_targets == "L 111-1; L 111-2; L 111-4"


def test_f1_compound_list_inherited_prefix_and_code() -> None:
    res = extract_citations_from_text(
        "En application des articles 1240, 1241 et 1242 du code civil."
    )
    assert len(res) == 1
    assert res[0].category == "COMPOUND_LIST"
    assert res[0].normalized_targets == "1240; 1241; 1242"


def test_f1_anaphora_article_and_code() -> None:
    txt = "Les modalités prévues au présent article et à l'article L. 1234-9 du présent code."
    res = extract_citations_from_text(txt, src_code_cid="LEGITEXT000006072050")
    cats = [(r.category, r.normalized_targets, r.target_code_hint) for r in res]
    assert ("ANAPHORA", "SELF_ARTICLE", "SELF_CODE:LEGITEXT000006072050") in cats
    assert ("ANAPHORA", "L 1234-9", "SELF_CODE:LEGITEXT000006072050") in cats


def test_f1_anaphora_adjacent() -> None:
    res = extract_citations_from_text("Sous réserve de l'article précédent.", src_code_cid="CID1")
    assert len(res) == 1
    assert res[0].category == "ANAPHORA"
    assert res[0].normalized_targets == "ADJACENT_ARTICLE"


def test_f1_single_explicit_variants() -> None:
    txt = (
        "Selon l'article L. 1234-9, l'art. R* 107 A-1, l'article L.O. 111-10 "
        "et l'article 1240 du code civil."
    )
    res = extract_citations_from_text(txt)
    assert [r.category for r in res] == ["SINGLE_EXPLICIT"] * 4
    assert [r.normalized_targets for r in res] == ["L 1234-9", "R* 107 A-1", "LO 111-10", "1240"]


def test_f1_conservative_rejects_ambiguous_bare_article_number() -> None:
    res = extract_citations_from_text("Conformément à l'article 1 du contrat signé entre parties.")
    assert res == []


def test_f1_code_qualifier_exact_boundaries() -> None:
    txt1 = "La référence à l'article L. 132-29 du code des assurances est remplacée par la référence à l'article L. 932-23-3 du présent code."
    res1 = extract_citations_from_text(txt1, src_code_cid="LEGITEXT000006073189")
    assert res1[0].normalized_targets == "L 132-29"
    assert res1[0].target_code_hint == "du code des assurances"
    assert res1[1].category == "ANAPHORA"
    assert res1[1].normalized_targets == "L 932-23-3"

    txt2 = "Dans les conditions mentionnées à l'article L. 313-34 du code de la construction et de l'habitation. Dans ce cas."
    res2 = extract_citations_from_text(txt2)
    assert len(res2) == 1
    assert res2[0].normalized_targets == "L 313-34"
    assert res2[0].target_code_hint == "du code de la construction et de l'habitation"


def test_f1_silver_audit_regression_fixes() -> None:
    # 1. Hyphenated uppercase discriminator (-A)
    r1 = extract_citations_from_text("mentionnée au II de l'article L. 511-41-1-A qui doit s'appliquer.")
    assert len(r1) == 1 and r1[0].normalized_targets == "L 511-41-1-A"

    # 2. Complete statutory date capture for loi n°
    r2 = extract_citations_from_text("résultant du I de l'article 42 de la loi n° 2023-1322 du 29 décembre 2023 de finances.")
    assert len(r2) == 1 and r2[0].target_code_hint == "de la loi n° 2023-1322 du 29 décembre 2023"

    # 3. 'dudit article L. X' parses explicit article instead of bare SELF_ARTICLE
    r3 = extract_citations_from_text("règles mentionnées dudit article L. 2151-9 ;", src_code_cid="CID")
    assert len(r3) == 1 and r3[0].category == "SINGLE_EXPLICIT" and r3[0].normalized_targets == "L 2151-9"

    # 4. Compound list ending with a range ('et R. 5422-5 à R. 5422-8')
    r4 = extract_citations_from_text("des articles L. 5422-14 et R. 5422-5 à R. 5422-8 est puni.")
    assert len(r4) == 1 and r4[0].category == "COMPOUND_LIST"
    assert r4[0].normalized_targets == "L 5422-14; R 5422-5; R 5422-6; R 5422-7; R 5422-8"

    # 5. 'du même code' resolves to preceding external code in same paragraph or earlier in same article
    r5 = extract_citations_from_text(
        "autorisation prévue à l'article L. 181-1 du code de l'environnement et à l'article L. 181-14 du même code.",
        src_code_cid="LEGITEXT000006070933",
    )
    assert len(r5) == 2 and r5[1].target_code_hint == "ANAPHORIC_CODE:du code de l'environnement"

    # 6. Compound list carries stem ('articles R. 2333-105 et 106' -> R 2333-105; R 2333-106)
    r6 = extract_citations_from_text("modalités prévues aux articles R. 2333-105 et 106 du présent code.")
    assert len(r6) == 1 and r6[0].normalized_targets == "R 2333-105; R 2333-106"


@pytest.mark.parametrize(
    ("titre", "expected"),
    [
        ("Ordonnance 1943-08-18", "UNCONSOLIDATED_JORF"),
        ("Décret-loi 1938-06-17 art. 9", "UNCONSOLIDATED_JORF"),
        ("Loi 1901-07-01", "UNCONSOLIDATED_JORF"),
        ("IV de l'article 181 de la loi organique n° 99-209 du 19 mars 1999", "UNCONSOLIDATED_JORF"),
        ("Code forestier (nouveau) - art. L321-1 (VD)", "UNLINKED_KNOWN_CODE"),
        ("Code générale des collectivités territoriales annexe", "UNLINKED_KNOWN_CODE"),
        ("Code civil local 76, 74, 72", "UNCLASSIFIED"),
        ("Accord 1998-05-05 signé à Nouméa", "UNCLASSIFIED"),
    ],
)
def test_f2_hardened_edge_cases(titre: str, expected: str) -> None:
    cat, _ = classify_external_row(
        target_scope="UNKNOWN",
        dst_id="",
        dst_cid="",
        dst_titre=titre,
        active_code_titles={"code forestier (nouveau)", "code général des collectivités territoriales"},
        repealed_code_titles={"code forestier"},
    )
    assert cat == expected


@pytest.mark.parametrize(
    ("scope", "dst_id", "dst_cid", "titre", "expected"),
    [
        ("UNCONSOLIDATED_JORF", "JORFTEXT000000691950", "JORFTEXT000000691950", "Loi n°49-1070 du 2 août 1949", "UNCONSOLIDATED_JORF"),
        ("UNKNOWN", "", "", "Loi n°65-566 du 12 juillet 1965 - art. 6", "UNCONSOLIDATED_JORF"),
        ("UNKNOWN", "", "", "Règlement (CE) 2157/2001 2001-10-08", "EU_LAW"),
        ("UNKNOWN", "", "", "Directive 2006/123/CE du Parlement européen", "EU_LAW"),
        ("UNKNOWN", "", "", "Règlement CEE 2454-93 1993-07-02", "EU_LAW"),
        ("UNKNOWN", "", "", "Accord OMC 1994-04-15, signé à Marrakech", "INTERNATIONAL_TREATY"),
        ("UNKNOWN", "", "", "Convention 1883-03-20, signée à Paris", "INTERNATIONAL_TREATY"),
        ("UNKNOWN", "", "", "Accord EEE 1992-05-02, signé à Porto", "INTERNATIONAL_TREATY"),
        ("UNKNOWN", "", "", "Norme NF EN 12345 AFNOR", "TECHNICAL_STANDARD"),
        ("UNKNOWN", "", "", "Norme ISO 9001", "TECHNICAL_STANDARD"),
        ("UNKNOWN", "", "", "Code des marchés publics - art. 28", "REPEALED_OLD_CODE"),
        ("UNKNOWN", "", "", "Code de la famille et de l'aide sociale art. 12", "REPEALED_OLD_CODE"),
        ("UNKNOWN", "", "", "CGIAN2 171 D", "UNLINKED_KNOWN_CODE"),
        ("UNKNOWN", "", "", "CGI 256 A", "UNLINKED_KNOWN_CODE"),
        ("UNKNOWN", "", "", "Code de commerce annexe, R225-81", "UNLINKED_KNOWN_CODE"),
        ("UNKNOWN", "", "", "Circulaire interne sans référence codifiée", "UNCLASSIFIED"),
    ],
)
def test_f2_classify_all_seven_categories(
    scope: str, dst_id: str, dst_cid: str, titre: str, expected: str
) -> None:
    cat, _ = classify_external_row(
        target_scope=scope,
        dst_id=dst_id,
        dst_cid=dst_cid,
        dst_titre=titre,
        active_code_titles={"code de commerce", "code civil"},
        repealed_code_titles={"code des marchés publics"},
    )
    assert cat == expected


def test_verify_gate_a3_silver_mode_enforces_tier_and_threshold(tmp_path: Path) -> None:
    f1_csv = tmp_path / "f1.csv"
    f2_csv = tmp_path / "f2.csv"
    gold_csv = tmp_path / "gold.csv"
    silver_csv = tmp_path / "silver.csv"
    manifest_json = tmp_path / "manifest.json"
    verifier_md = tmp_path / "verifier.md"
    precision_out = tmp_path / "precision.json"

    f1_csv.write_text("id\n1\n", encoding="utf-8")
    f2_csv.write_text("id\n1\n", encoding="utf-8")
    verifier_md.write_text("- **Verifier Conversation**: `12345678-abcd-4000-8000-000000000000`\n", encoding="utf-8")

    gold_headers = [
        "sample_id", "task", "stratum", "src_id", "src_url",
        "raw_match_or_titre", "predicted_output", "in_xml_links",
        "context_excerpt", "human_verdict", "reviewer_notes",
    ]
    silver_headers = [
        "sample_id", "task", "stratum", "src_id", "src_url",
        "raw_match_or_titre", "predicted_output", "in_xml_links",
        "context_excerpt", "db_verbatim_ok", "db_targets_found",
        "silver_verdict", "silver_rationale",
    ]

    with gold_csv.open("w", encoding="utf-8", newline="") as gfh, silver_csv.open("w", encoding="utf-8", newline="") as sfh:
        gw = csv.writer(gfh)
        sw = csv.writer(sfh)
        gw.writerow(gold_headers)
        sw.writerow(silver_headers)
        for idx in range(1, 81):
            sid = f"F1-{idx:03d}"
            base = [sid, "F1", "SINGLE_EXPLICIT", f"LEGIARTI{idx:012d}", "url", f"art {idx}", f"L {idx}", "false", "ctx"]
            gw.writerow([*base, "", ""])
            sw.writerow([*base, "true", "1/1", "TRUE" if idx <= 78 else "FALSE", "checked"])
        for idx in range(1, 61):
            sid = f"F2-{idx:03d}"
            base = [sid, "F2", "EU_LAW", f"LEGIARTI{idx:012d}", "url", f"Reg {idx}", "EU_LAW", "n/a", "ctx"]
            gw.writerow([*base, "", ""])
            sw.writerow([*base, "n/a", "n/a", "TRUE" if idx <= 45 else "FALSE", "checked"])

    gold_sha = hashlib.sha256(gold_csv.read_bytes()).hexdigest()
    manifest_json.write_text(json.dumps({"seed": 999, "gold_to_review_sha256": gold_sha}), encoding="utf-8")

    rc = verify_gate_a3(
        f1_csv=f1_csv,
        f2_csv=f2_csv,
        gold_csv=gold_csv,
        manifest_json=manifest_json,
        precision_out=precision_out,
        mode="silver",
        silver_csv=silver_csv,
        verifier_report=verifier_md,
    )
    assert rc == 0
    rep = json.loads(precision_out.read_text(encoding="utf-8"))
    assert rep["audit_tier"] == "AUTOMATED_SILVER"
    assert rep["human_expert_verified"] is False
    assert rep["f1"]["precision"] == 0.975
    assert rep["f2"]["weak_classes"] == ["EU_LAW"]
