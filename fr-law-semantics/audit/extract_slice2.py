"""Extract Code du travail L.1226-14, L.1234-1 & L.1234-5 slice and build audit/slice2_mapping.json."""

from __future__ import annotations

import json
from pathlib import Path

import duckdb

LEGIFRANCE_ART_URL = "https://www.legifrance.gouv.fr/codes/article_lc/{}"
CODE_CID = "LEGITEXT000006072050"
SLICE2_IDS = (
    "LEGIARTI000006900981",  # L1226-14
    "LEGIARTI000006901112",  # L1234-1
    "LEGIARTI000006901118",  # L1234-5
)


def _locate_span(full_text: str, quote: str) -> tuple[int, int]:
    idx = full_text.find(quote)
    assert idx != -1, f"Span not found: {quote!r}"
    end = idx + len(quote)
    assert full_text[idx:end] == quote
    return idx, end


def build_slice2_mapping(
    duckdb_path: Path = Path("data/snapshot.duckdb"),
    out_path: Path = Path("audit/slice2_mapping.json"),
) -> dict[str, object]:
    dconn = duckdb.connect(str(duckdb_path), read_only=True)
    meta_map = dict(dconn.execute("SELECT key, value FROM snapshot_meta").fetchall())
    rows = dconn.execute(
        """
        SELECT legi_id, raw_num, norm_level, canon_num, etat, date_debut, date_fin, contenu_text
        FROM articles
        WHERE legi_id = ANY(?)
        ORDER BY norm_level, canon_num
        """,
        [list(SLICE2_IDS)],
    ).fetchall()
    dconn.close()

    assert len(rows) == 3, f"Expected 3 active slice-2 articles, got {len(rows)}"
    articles_out: list[dict[str, object]] = []
    text_by_id: dict[str, str] = {}
    for lid, raw_num, lvl, num, etat, d_deb, d_fin, text in rows:
        text_by_id[lid] = text
        articles_out.append({
            "legi_id": lid,
            "url": LEGIFRANCE_ART_URL.format(lid),
            "raw_num": raw_num,
            "norm_level": lvl,
            "canon_num": num,
            "etat": etat,
            "date_debut": d_deb,
            "date_fin": d_fin,
            "contenu_text": text,
        })

    l1226 = text_by_id["LEGIARTI000006900981"]
    l1234_1 = text_by_id["LEGIARTI000006901112"]
    l1234_5 = text_by_id["LEGIARTI000006901118"]

    raw_rules = [
        (
            "INAPT_CDI_DOUBLE",
            "LEGIARTI000006900981",
            "L. 1226-14 al. 1",
            "à une indemnité spéciale de licenciement qui, sauf dispositions conventionnelles plus favorables, est égale au double de l'indemnité prévue par l'article L. 1234-9.",
            "Special occupational-inaptitude severance equals 2x L.1234-9 calculation without the 8-month eligibility cliff.",
        ),
        (
            "EXEMPT_ABUSIVE_REFUSAL",
            "LEGIARTI000006900981",
            "L. 1226-14 al. 1",
            "Toutefois, ces indemnités ne sont pas dues par l'employeur qui établit que le refus par le salarié du reclassement qui lui est proposé est abusif.",
            "Defeasible override: abusive refusal of redeployment bars both special double severance and notice indemnity.",
        ),
        (
            "INAPT_NOTICE_EQUIV",
            "LEGIARTI000006900981",
            "L. 1226-14 al. 1",
            "à une indemnité compensatrice d'un montant égal à celui de l'indemnité compensatrice de préavis prévue à l'article L. 1234-5",
            "Non-abusive occupational-inaptitude dismissal entitles CDI employee to notice-equivalent indemnity matching L.1234-5.",
        ),
        (
            "NOTICE_EXEMPT_FAUTE_GRAVE",
            "LEGIARTI000006901112",
            "L. 1234-1 al. 1",
            "Lorsque le licenciement n'est pas motivé par une faute grave, le salarié a droit :",
            "Faute grave (and faute lourde a fortiori) overrides ordinary statutory notice under L.1234-1.",
        ),
        (
            "NOTICE_LT_6M",
            "LEGIARTI000006901112",
            "L. 1234-1 1°",
            "1° S'il justifie chez le même employeur d'une ancienneté de services continus inférieure à six mois, à un préavis dont la durée est déterminée par la loi, la convention ou l'accord collectif de travail ou, à défaut, par les usages pratiqués dans la localité et la profession ;",
            "Under 6 months seniority: 0 months uniform statutory minimum (falls back to convention/usage).",
        ),
        (
            "NOTICE_6M_TO_23M",
            "LEGIARTI000006901112",
            "L. 1234-1 2°",
            "2° S'il justifie chez le même employeur d'une ancienneté de services continus comprise entre six mois et moins de deux ans, à un préavis d'un mois ;",
            "Between 6 months (inclusive) and 24 months (exclusive): 1 month statutory notice.",
        ),
        (
            "NOTICE_GE_24M",
            "LEGIARTI000006901112",
            "L. 1234-1 3°",
            "3° S'il justifie chez le même employeur d'une ancienneté de services continus d'au moins deux ans, à un préavis de deux mois.",
            "24 months or more continuous seniority: 2 months statutory notice.",
        ),
        (
            "NOTICE_COMPENSATION_RULE",
            "LEGIARTI000006901118",
            "L. 1234-5 al. 1 & 3",
            "L'indemnité compensatrice de préavis se cumule avec l'indemnité de licenciement",
            "Unworked notice indemnity stacks cumulatively with severance pay unless faute grave.",
        ),
    ]

    rules_out = []
    for rid, lid, ref, quote, summary in raw_rules:
        start, end = _locate_span(text_by_id[lid], quote)
        rules_out.append({
            "rule_id": rid,
            "legi_id": lid,
            "url": LEGIFRANCE_ART_URL.format(lid),
            "article_ref": ref,
            "char_start": start,
            "char_end": end,
            "quote": quote,
            "formal_interpretation": summary,
        })

    payload: dict[str, object] = {
        "slice_id": "CODE_DU_TRAVAIL_L1226_14_L1234_1_L1234_5",
        "code_cid": CODE_CID,
        "code_titre": "Code du travail",
        "t0_date": meta_map.get("t0_date", "2026-11-08"),
        "scope_exclusions": [
            {
                "article_ref": "L. 5213-9",
                "reason": "Disabled-worker notice doubling excluded (orthogonal statutory status; reflected by setting travailleur handicapé = non in Publicodes).",
            },
            {
                "article_ref": "Convention collective / usages",
                "reason": "Collective bargaining notice schedules excluded; formalization targets statutory Code du travail floor only.",
            },
            {
                "article_ref": "L. 1226-15",
                "reason": "Sanction damages for unlawful dismissal without genuine redeployment attempt excluded.",
            },
        ],
        "articles": articles_out,
        "rules": rules_out,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return payload


if __name__ == "__main__":
    p = build_slice2_mapping()
    print(f"Wrote audit/slice2_mapping.json with {len(p['articles'])} articles and {len(p['rules'])} verified spans.")
