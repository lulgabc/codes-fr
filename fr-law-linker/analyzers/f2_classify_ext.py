"""F2 deterministic external-missing citation classifier."""

from __future__ import annotations

import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import re
import sqlite3

import duckdb

_EU_RE = re.compile(
    r"\b(?:R[èe]glement\s*\(?(?:CE|CEE|UE|EURATOM)\)?|"
    r"Directive\s*\(?(?:CE|CEE|UE|EURATOM)?|"
    r"D[ée]cision\s*\(?(?:CE|CEE|UE|PESC)|"
    r"Trait[ée]\s+(?:CE|CEE|UE|TFUE|TUE|de\s+Rome|de\s+Maastricht|d'Amsterdam|de\s+Lisbonne)|"
    r"Commission\s+europ[ée]enne|Parlement\s+europ[ée]en|Union\s+europ[ée]enne)\b",
    re.IGNORECASE,
)

_TREATY_RE = re.compile(
    r"\b(?:Accord\s+(?:OMC|EEE|de\s+|du\s+|international|franco-)|"
    r"Convention\s+(?:europ[ée]enne|internationale|de\s+|du\s+|\d{4}-\d{2}-\d{2})|"
    r"Trait[ée]\s+(?:de\s+|du\s+|\d{4}-\d{2}-\d{2})|"
    r"Protocole|Charte\s+(?:des\s+Nations|sociale|europ[ée]enne)|"
    r"sign[ée]e?\s+[àa]\b|OIT|ONU|OCDE|UNESCO)\b",
    re.IGNORECASE,
)

_TECH_RE = re.compile(
    r"\b(?:normes?|NF\s+[A-Z0-9]|ISO\s*\d*|CEI\b|IEC\b|CEN\b|CENELEC\b|AFNOR\b|"
    r"DTU\b|EN\s+\d{3,}|pharmacop[ée]e|codex\s+alimentarius)\b",
    re.IGNORECASE,
)

_JORF_TITLE_RE = re.compile(
    r"(?:^|\b(?:de\s+la|du|d'|de\s+l')\s*)"
    r"(?:Lois?(?:\s+organiques?|\s+constitutionnelles?)?\s+(?:n°\s*[\w-]+|du\s+\d|\d{2,4}-\d+)|"
    r"D[ée]crets?(?:-loi)?\s+(?:n°\s*[\w-]+|du\s+\d|\d{2,4}-\d+)|"
    r"Ordonnances?\s+(?:n°\s*[\w-]+|du\s+\d|\d{2,4}-\d+)|"
    r"D[ée]cisions?\s+n°\s*\d{4}-\d+\s*DC)",
    re.IGNORECASE,
)

_DOMESTIC_ACCORD_EXCLUSION_RE = re.compile(r"\bnoum[ée]a\b", re.IGNORECASE)
_LOCAL_LAW_EXCLUSION_RE = re.compile(r"^code\s+civil\s+local\b", re.IGNORECASE)

_OLD_CODE_MARKERS = (
    "ancien code",
    "code des marchés publics",
    "code de la famille et de l'aide sociale",
    "code des tribunaux administratifs",
    "code du domaine de l'etat",
    "code du domaine de l'état",
    "code des débits de boissons",
    "code des p. et t.",
    "code de l'industrie cinématographique",
    "code de l'urbanisme et de l'habitation",
    "code des postes et télécommunications",
    "code rural ancien",
    "code de procédure civile (ancien)",
)

_KNOWN_CODE_RE = re.compile(
    r"^(?:CGI\b|CGIAN[1-4I]+\b|LPF\b|CGCT\b|CESEDA\b|CMF\b|CSP\b|CSS\b|"
    r"Nouveau\s+code\s+de\s+proc[ée]dure\s+civile|"
    r"Code\s+(?:civil(?!\s+local\b)|p[ée]nal|de\s+commerce|du\s+travail|g[ée]n[ée]rale?\s+des\s+(?:imp[ôo]ts|collectivit[ée]s)|"
    r"de\s+la\s+|des\s+|de\s+proc[ée]dure|rural|forestier|minier|mon[ée]taire|"
    r"[ée]lectoral|de\s+l'|de\s+justice))",
    re.IGNORECASE,
)


def classify_external_row(
    target_scope: str,
    dst_id: str,
    dst_cid: str,
    dst_titre: str,
    active_code_titles: set[str],
    repealed_code_titles: set[str],
) -> tuple[str, str]:
    """Classify one external_missing row into one of 7 deterministic categories."""
    titre = (dst_titre or "").strip()
    titre_low = titre.lower()

    # 0. Alsace-Moselle local law / domestic constitutional accords are excluded from French codified codes & international treaties
    if _LOCAL_LAW_EXCLUSION_RE.match(titre) or _DOMESTIC_ACCORD_EXCLUSION_RE.search(titre):
        if _DOMESTIC_ACCORD_EXCLUSION_RE.search(titre) and _JORF_TITLE_RE.search(titre):
            return "UNCONSOLIDATED_JORF", "jorf_id_or_domestic_act_title"
        return "UNCLASSIFIED", "local_or_domestic_exclusion"

    # 1. UNCONSOLIDATED_JORF
    if (
        target_scope == "UNCONSOLIDATED_JORF"
        or dst_id.startswith("JORFTEXT")
        or dst_cid.startswith("JORFTEXT")
        or (
            _JORF_TITLE_RE.search(titre)
            and not _EU_RE.search(titre)
            and not _TREATY_RE.search(titre)
            and not _KNOWN_CODE_RE.match(titre)
        )
    ):
        return "UNCONSOLIDATED_JORF", "jorf_id_or_domestic_act_title"

    # 2. EU_LAW
    if _EU_RE.search(titre):
        return "EU_LAW", "eu_law_regex"

    # 3. INTERNATIONAL_TREATY
    if _TREATY_RE.search(titre):
        return "INTERNATIONAL_TREATY", "international_treaty_regex"

    # 4. TECHNICAL_STANDARD
    if _TECH_RE.search(titre):
        return "TECHNICAL_STANDARD", "technical_standard_regex"

    # 5 & 6. Active `(nouveau)` / explicit active code check precedes substring repealed code matching
    is_repealed_marker = any(m in titre_low for m in _OLD_CODE_MARKERS)
    is_explicit_active = "(nouveau)" in titre_low or any(
        ac in titre_low for ac in active_code_titles if ac in ("code forestier (nouveau)", "code minier (nouveau)")
    )
    if not is_repealed_marker and not is_explicit_active:
        if any(rc in titre_low for rc in repealed_code_titles):
            return "REPEALED_OLD_CODE", "repealed_code_match"
    elif is_repealed_marker:
        return "REPEALED_OLD_CODE", "repealed_code_match"

    # 6. UNLINKED_KNOWN_CODE
    if _KNOWN_CODE_RE.match(titre) or any(ac in titre_low for ac in active_code_titles):
        return "UNLINKED_KNOWN_CODE", "known_active_code_match"

    # 7. UNCLASSIFIED
    return "UNCLASSIFIED", "fallback"


def run_f2(
    in_csv: Path = Path("results/datalog/external_missing.csv"),
    duckdb_path: Path = Path("data/snapshot.duckdb"),
    sqlite_path: Path = Path("data/legi_raw.sqlite"),
    out_csv: Path = Path("results/heuristics/f2_classified.csv"),
    out_summary: Path = Path("results/heuristics/f2_summary.json"),
) -> dict[str, object]:
    dconn = duckdb.connect(str(duckdb_path), read_only=True)
    active_code_titles = {
        r[0].strip().lower()
        for r in dconn.execute("SELECT titre FROM codes WHERE titre != ''").fetchall()
    }
    dconn.close()

    sconn = sqlite3.connect(f"file:{sqlite_path}?mode=ro", uri=True)
    repealed_raw = {
        r[0].strip().lower()
        for r in sconn.execute(
            "SELECT DISTINCT titre FROM textes_versions WHERE dossier = 'code_non_vigueur' AND nature = 'CODE' AND titre IS NOT NULL"
        ).fetchall()
    }
    sconn.close()
    # Avoid matching a repealed code title that is identical to an active code title
    repealed_code_titles = {t for t in repealed_raw if len(t) >= 10 and t not in active_code_titles}

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    counts: Counter[str] = Counter()
    total = 0

    with (
        in_csv.open("r", encoding="utf-8", newline="") as fin,
        out_csv.open("w", encoding="utf-8", newline="") as fout,
    ):
        reader = csv.DictReader(fin)
        writer = csv.writer(fout)
        writer.writerow([
            "src_id",
            "src_url",
            "src_code_cid",
            "dst_id",
            "dst_cid",
            "target_scope",
            "in_table",
            "dst_titre",
            "f2_category",
            "matched_rule",
        ])

        for row in reader:
            total += 1
            cat, rule = classify_external_row(
                target_scope=row["target_scope"],
                dst_id=row["dst_id"],
                dst_cid=row["dst_cid"],
                dst_titre=row["dst_titre"],
                active_code_titles=active_code_titles,
                repealed_code_titles=repealed_code_titles,
            )
            counts[cat] += 1
            writer.writerow([
                row["src_id"],
                row["src_url"],
                row["src_code_cid"],
                row["dst_id"],
                row["dst_cid"],
                row["target_scope"],
                row["in_table"],
                row["dst_titre"],
                cat,
                rule,
            ])

    summary = {
        "total_external_missing": total,
        "by_category": dict(sorted(counts.items())),
    }
    out_summary.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Run F2 external missing citation classifier")
    parser.add_argument("--in-csv", type=Path, default=Path("results/datalog/external_missing.csv"))
    parser.add_argument("--duckdb", type=Path, default=Path("data/snapshot.duckdb"))
    parser.add_argument("--sqlite", type=Path, default=Path("data/legi_raw.sqlite"))
    parser.add_argument("--out-csv", type=Path, default=Path("results/heuristics/f2_classified.csv"))
    parser.add_argument("--out-summary", type=Path, default=Path("results/heuristics/f2_summary.json"))
    args = parser.parse_args()
    summary = run_f2(args.in_csv, args.duckdb, args.sqlite, args.out_csv, args.out_summary)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
