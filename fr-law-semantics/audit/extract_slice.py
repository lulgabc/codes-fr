"""Extract Code du travail L.1234-9 & R.1234-1..4 slice and build audit/slice_mapping.json."""

from __future__ import annotations

from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sqlite3

import duckdb

LEGIFRANCE_ART_URL = "https://www.legifrance.gouv.fr/codes/article_lc/{}"
CODE_CID = "LEGITEXT000006072050"
ACTIVE_SLICE_IDS = (
    "LEGIARTI000035644154",  # L1234-9
    "LEGIARTI000035644687",  # R1234-1
    "LEGIARTI000035644692",  # R1234-2
    "LEGIARTI000035644695",  # R1234-4
)
HIST_IDS = (
    "LEGIARTI000018537566",  # R1234-3 (ABROGE 2008-07-20)
    "LEGIARTI000019071120",  # L1234-9 pre-2017 (1 year threshold)
    "LEGIARTI000019225838",  # R1234-2 pre-2017 (1/5 + 2/15)
    "LEGIARTI000018537564",  # R1234-4 pre-2017
)
_WS_RE = re.compile(r"[\s\u00a0\u202f\u2009]+")


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.chunks: list[str] = []

    def handle_data(self, data: str) -> None:
        self.chunks.append(data)


def _clean_html_text(bloc_html: str | None) -> str:
    if not bloc_html:
        return ""
    parser = _TextExtractor()
    parser.feed(bloc_html)
    parser.close()
    return _WS_RE.sub(" ", " ".join(parser.chunks)).strip()


def _locate_span(full_text: str, quote: str) -> tuple[int, int]:
    idx = full_text.find(quote)
    assert idx != -1, f"Span not found: {quote!r} in {full_text!r}"
    end = idx + len(quote)
    assert full_text[idx:end] == quote
    return idx, end


def build_slice_mapping(
    duckdb_path: Path = Path("data/snapshot.duckdb"),
    sqlite_path: Path = Path("../fr-law-linker/data/legi_raw.sqlite"),
    out_path: Path = Path("audit/slice_mapping.json"),
) -> dict[str, object]:
    dconn = duckdb.connect(str(duckdb_path), read_only=True)
    meta_map = dict(dconn.execute("SELECT key, value FROM snapshot_meta").fetchall())
    code_row = dconn.execute(
        "SELECT code_cid, titre FROM codes WHERE code_cid = ?", [CODE_CID]
    ).fetchone()
    assert code_row is not None

    rows = dconn.execute(
        """
        SELECT legi_id, raw_num, norm_level, canon_num, etat, date_debut, date_fin, contenu_text
        FROM articles
        WHERE legi_id = ANY(?)
        ORDER BY norm_level, canon_num
        """,
        [list(ACTIVE_SLICE_IDS)],
    ).fetchall()
    dconn.close()

    assert len(rows) == 4, f"Expected 4 active articles, got {len(rows)}"
    articles_out: list[dict[str, object]] = []
    text_by_id: dict[str, str] = {}
    for legi_id, raw_num, norm_level, canon_num, etat, d_deb, d_fin, text in rows:
        text_by_id[legi_id] = text
        articles_out.append({
            "legi_id": legi_id,
            "url": LEGIFRANCE_ART_URL.format(legi_id),
            "raw_num": raw_num,
            "norm_level": norm_level,
            "canon_num": canon_num,
            "etat": etat,
            "date_debut": d_deb,
            "date_fin": d_fin,
            "contenu_text": text,
        })

    sconn = sqlite3.connect(f"file:{sqlite_path}?mode=ro", uri=True)
    hist_rows = sconn.execute(
        """
        SELECT id, num, etat, date_debut, date_fin, bloc_textuel
        FROM articles
        WHERE id IN (?, ?, ?, ?)
        ORDER BY num, date_debut
        """,
        HIST_IDS,
    ).fetchall()
    sconn.close()

    repealed_in_range: list[dict[str, object]] = []
    historical_pre2017: list[dict[str, object]] = []
    for aid, num, etat, d_deb, d_fin, html in hist_rows:
        entry = {
            "legi_id": aid,
            "url": LEGIFRANCE_ART_URL.format(aid),
            "raw_num": num,
            "etat": etat,
            "date_debut": d_deb,
            "date_fin": d_fin,
            "contenu_text": _clean_html_text(html),
        }
        if aid == "LEGIARTI000018537566":
            entry["note"] = "R. 1234-3 was repealed on 2008-07-20 (Décret n° 2008-715) and is not in force at T0."
            repealed_in_range.append(entry)
        else:
            historical_pre2017.append(entry)

    rule_specs = [
        {
            "rule_id": "ELIG_CDI",
            "legi_id": "LEGIARTI000035644154",
            "article_ref": "L. 1234-9",
            "quote": "titulaire d'un contrat de travail à durée indéterminée",
            "rule_kind": "ELIGIBILITY_PRECONDITION",
            "formal_spec": "contract_type == ContractType.CDI",
        },
        {
            "rule_id": "ELIG_SENIORITY_8M",
            "legi_id": "LEGIARTI000035644154",
            "article_ref": "L. 1234-9",
            "quote": "compte 8 mois d'ancienneté ininterrompus au service du même employeur",
            "rule_kind": "ELIGIBILITY_PRECONDITION",
            "formal_spec": "eligibility_months >= 8 (measured at dismissal letter dispatch date)",
        },
        {
            "rule_id": "EXEMPT_FAUTE_GRAVE",
            "legi_id": "LEGIARTI000035644154",
            "article_ref": "L. 1234-9",
            "quote": "sauf en cas de faute grave",
            "rule_kind": "DEFEASIBLE_EXEMPTION",
            "formal_spec": "fault_level == FaultLevel.FAUTE_GRAVE -> ineligible (overrides positive entitlement)",
        },
        {
            "rule_id": "EXEMPT_FAUTE_LOURDE",
            "legi_id": "LEGIARTI000035644154",
            "article_ref": "L. 1234-9",
            "quote": "sauf en cas de faute grave",
            "rule_kind": "DEFEASIBLE_EXEMPTION",
            "jurisprudential_a_fortiori_of": "EXEMPT_FAUTE_GRAVE",
            "formal_spec": "fault_level == FaultLevel.FAUTE_LOURDE -> ineligible (settled Cour de cassation a fortiori subsumption under faute grave)",
        },
        {
            "rule_id": "CALC_PROPORTIONAL_MONTHS",
            "legi_id": "LEGIARTI000035644687",
            "article_ref": "R. 1234-1",
            "quote": "En cas d'année incomplète, l'indemnité est calculée proportionnellement au nombre de mois complets.",
            "rule_kind": "FORMULA_RULE",
            "formal_spec": "Each complete month contributes 1/12 of the applicable annual bracket rate (measured on calculation_months at end of notice period).",
        },
        {
            "rule_id": "RATE_UP_TO_10Y",
            "legi_id": "LEGIARTI000035644692",
            "article_ref": "R. 1234-2 1°",
            "quote": "1° Un quart de mois de salaire par année d'ancienneté pour les années jusqu'à dix ans",
            "rule_kind": "FORMULA_RULE",
            "formal_spec": "For m1 = min(calculation_months, 120): multiplier_1 = m1 * (1/4) / 12 = m1 / 48.",
        },
        {
            "rule_id": "RATE_ABOVE_10Y",
            "legi_id": "LEGIARTI000035644692",
            "article_ref": "R. 1234-2 2°",
            "quote": "2° Un tiers de mois de salaire par année d'ancienneté pour les années à partir de dix ans.",
            "rule_kind": "FORMULA_RULE",
            "formal_spec": "For m2 = max(calculation_months - 120, 0): multiplier_2 = m2 * (1/3) / 12 = m2 / 36.",
        },
        {
            "rule_id": "REF_SAL_MAX_ADVANTAGEOUS",
            "legi_id": "LEGIARTI000035644695",
            "article_ref": "R. 1234-4",
            "quote": "selon la formule la plus avantageuse pour le salarié",
            "rule_kind": "FORMULA_RULE",
            "formal_spec": "ref_salary = max(formula_12m, formula_3m) in exact rationals.",
        },
        {
            "rule_id": "REF_SAL_12M_OR_ALL_WORKED",
            "legi_id": "LEGIARTI000035644695",
            "article_ref": "R. 1234-4 1°",
            "quote": "1° Soit la moyenne mensuelle des douze derniers mois précédant le licenciement, ou lorsque la durée de service du salarié est inférieure à douze mois, la moyenne mensuelle de la rémunération de l'ensemble des mois précédant le licenciement",
            "rule_kind": "FORMULA_RULE",
            "formal_spec": "If service_months_12m_window < 12 (8..11 months), divide total remuneration over those N worked months by N (NOT by 12); otherwise divide last-12-month total by 12.",
        },
        {
            "rule_id": "REF_SAL_3M_WITH_BONUS_PRORATA",
            "legi_id": "LEGIARTI000035644695",
            "article_ref": "R. 1234-4 2°",
            "quote": "2° Soit le tiers des trois derniers mois. Dans ce cas, toute prime ou gratification de caractère annuel ou exceptionnel, versée au salarié pendant cette période, n'est prise en compte que dans la limite d'un montant calculé à due proportion.",
            "rule_kind": "FORMULA_RULE",
            "formal_spec": "formula_3m = (last_3m_regular_salary_cents + (3/12) * last_3m_annual_bonus_cents) / 3.",
        },
    ]

    mapped_rules: list[dict[str, object]] = []
    for spec in rule_specs:
        lid = spec["legi_id"]
        text = text_by_id[lid]
        start, end = _locate_span(text, spec["quote"])
        entry: dict[str, object] = {
            "rule_id": spec["rule_id"],
            "article_ref": spec["article_ref"],
            "legi_id": lid,
            "url": LEGIFRANCE_ART_URL.format(lid),
            "char_start": start,
            "char_end": end,
            "quoted_text": spec["quote"],
            "rule_kind": spec["rule_kind"],
            "formal_spec": spec["formal_spec"],
        }
        if "jurisprudential_a_fortiori_of" in spec:
            entry["jurisprudential_a_fortiori_of"] = spec["jurisprudential_a_fortiori_of"]
        mapped_rules.append(entry)

    payload = {
        "slice_name": "indemnite_legale_licenciement",
        "t0_date": meta_map["t0_date"],
        "code_cid": CODE_CID,
        "code_title": code_row[1],
        "articles": articles_out,
        "repealed_in_range": repealed_in_range,
        "historical_pre2017_reference": {
            "reform_authority": "Ordonnance n° 2017-1387 du 22 septembre 2017 & Décret n° 2017-1398 du 25 septembre 2017",
            "articles": historical_pre2017,
        },
        "rules": mapped_rules,
        "domain_boundary_model": {
            "dual_seniority_dates": {
                "eligibility_months": "Uninterrupted complete months of seniority at dismissal letter dispatch date (used strictly for >= 8 months gate under L. 1234-9).",
                "calculation_months": "Complete months of seniority at end of notice period (used for R. 1234-1 / R. 1234-2 piecewise calculation; invariant calculation_months >= eligibility_months).",
            },
            "reference_salary_inputs": {
                "service_months_count": "Number of worked months in the 12-month lookback window (between 1 and 12; when eligibility_months < 12, equals worked months prior to dismissal per R. 1234-4 1°).",
                "last_n_months_total_cents": "Total gross remuneration (integer euro-cents) over the min(12, service_months_count) months preceding dismissal.",
                "last_3m_regular_cents": "Gross regular monthly salaries (excluding annual/exceptional bonuses) over the last 3 months (integer euro-cents).",
                "last_3m_annual_bonus_cents": "Gross annual or exceptional bonuses paid during the last 3 months (integer euro-cents), prorated by 3/12 per R. 1234-4 2°.",
            },
            "numeric_representation": {
                "internal": "Exact rational numbers (no Float anywhere in Prolog or Lean 4).",
                "cli_output": "Outputs exact rational (exact_num, exact_den) AND exact round-half-up integer euro-cents: (2 * num + den) // (2 * den).",
            },
        },
        "scope_exclusions": [
            "L. 1226-14 / L. 1226-15: Doubled severance for occupational accident/disease inaptitude.",
            "L. 3123-5: Pro-rata adjustment for alternating full-time / part-time work periods.",
            "Convention collective / contrat de travail: More favorable contractual or branch severance overrides (left outside statutory floor slice).",
            "L. 1234-9 unenumerated suspension periods (e.g. parental leave half-crediting rules under L. 1225-54) are assumed already reflected in the integer seniority month inputs.",
        ],
        "external_oracle": {
            "package": "@socialgouv/modeles-social",
            "engine": "publicodes",
            "rationale": "Official Ministry of Labour Code du travail numérique calculation model.",
        },
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return payload


def main() -> None:
    payload = build_slice_mapping()
    print(f"Wrote audit/slice_mapping.json with {len(payload['rules'])} verified rules.")


if __name__ == "__main__":
    main()
