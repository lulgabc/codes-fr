"""F1 conservative French plain-text citation parser with range expansion, compound lists, and anaphora."""

from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
import re
from typing import NamedTuple

import duckdb

from etl.normalize import NormLevel, normalize_article_num

LEGIFRANCE_ART_URL = "https://www.legifrance.gouv.fr/codes/article_lc/{}"

_PREFIX = r"(?:L\.?\s*O\.?|R\.?\s*\*|D\.?\s*\*|[LRDA])\.?\s*"
_LATIN = r"(?:bis|ter|quater|quinquies|sexies|septies|octies|nonies|decies|undecies|duodecies)"
_DISC = r"(?:\s*(?:-\s*)?(?-i:[A-Z])(?![A-Za-z]))"
_NUM_CORE = rf"(?:1\s*er|\d+(?:(?:\s*-\s*\d+)|{_DISC})*(?:\s+{_LATIN})?)"
_NUM_TOKEN = rf"(?:{_PREFIX}{_NUM_CORE}|\d+(?:\s*-\s*\d+)+(?:{_DISC})*(?:\s+{_LATIN})?|\d+(?:(?:\s*-\s*\d+)|{_DISC})*(?:\s+{_LATIN})?|1\s*er)"

_BUILTIN_CODE_TITLES = (
    "code de l'entrée et du séjour des étrangers et du droit d'asile",
    "code des postes et des communications électroniques",
    "code de la construction et de l'habitation",
    "code de l'action sociale et des familles",
    "code des relations entre le public et l'administration",
    "code général des collectivités territoriales",
    "code général de la propriété des personnes publiques",
    "code général de la fonction publique",
    "code de la propriété intellectuelle",
    "code des procédures civiles d'exécution",
    "code de la sécurité sociale",
    "code de la sécurité intérieure",
    "code de la justice pénale des mineurs",
    "code de justice administrative",
    "code de la commande publique",
    "code de l'expropriation pour cause d'utilité publique",
    "code rural et de la pêche maritime",
    "code de la santé publique",
    "code monétaire et financier",
    "code de la consommation",
    "code de procédure pénale",
    "code de procédure civile",
    "code général des impôts",
    "code des assurances",
    "code de l'environnement",
    "code de l'éducation",
    "code de l'urbanisme",
    "code de l'énergie",
    "code des transports",
    "code des douanes",
    "code du travail",
    "code du patrimoine",
    "code de commerce",
    "code de la route",
    "code de la mutualité",
    "code de la défense",
    "code électoral",
    "code forestier",
    "code minier",
    "code pénal",
    "code civil",
    "livre des procédures fiscales",
    "code des marchés publics",
)


def _expand_code_title_variants(raw_title: str) -> list[str]:
    """Produce normalized French code-title forms from a DuckDB `codes.titre` row."""
    t = raw_title.strip().rstrip(".").strip()
    variants: list[str] = []
    if not t.lower().startswith(("code ", "livre des ")):
        return variants
    variants.append(t)
    # Strip trailing ", CGI" / ", annexe I, CGIANI" / "(nouveau)" / "ancien" aliases
    if "," in t:
        head = t.split(",", 1)[0].strip()
        if head:
            variants.append(head)
        no_cgian = re.sub(r",\s*CGIAN[IV]+\s*$", "", t, flags=re.IGNORECASE).strip()
        if no_cgian:
            variants.append(no_cgian)
    no_paren = re.sub(r"\s*\(nouveau\)\s*$|\s+ancien\s*$", "", t, flags=re.IGNORECASE).strip()
    if no_paren and no_paren not in variants:
        variants.append(no_paren)
    no_cgian_inline = re.sub(r"\s+annexe\s+[IV]+,\s*CGIAN[IV]+\s*$", "", t, flags=re.IGNORECASE).strip()
    if no_cgian_inline and no_cgian_inline not in variants:
        variants.append(no_cgian_inline)
    return variants


def _title_to_regex(title: str) -> str:
    tokens = re.split(r"\s+", title.strip())
    parts: list[str] = []
    for tok in tokens:
        esc = re.escape(tok)
        esc = esc.replace(r"\'", "['’]").replace("’", "['’]")
        esc = re.sub(r"\bEtat\b", "[EÉ]tat", esc, flags=re.IGNORECASE)
        parts.append(esc)
    return r"\s+".join(parts)


def build_code_qualifier_regex(code_titles: list[str] | tuple[str, ...] = _BUILTIN_CODE_TITLES) -> re.Pattern[str]:
    """Compile a strict boundary-aware regex matching known trailing statutory qualifiers."""
    expanded: set[str] = set()
    for title in _BUILTIN_CODE_TITLES:
        expanded.update(_expand_code_title_variants(title))
    for title in code_titles:
        expanded.update(_expand_code_title_variants(title))
    ordered = sorted(expanded, key=len, reverse=True)
    titles_alt = "|".join(_title_to_regex(t) for t in ordered)
    return re.compile(
        rf"\s+(?:"
        rf"du\s+(?:présent|même|dudit)\s+code|"
        rf"(?:du|de\s+l['’]?|de)\s*(?:{titles_alt})(?![A-Za-zÀ-ÿ-])|"
        rf"de\s+la\s+loi\s+n°\s*\d{{2,4}}-\d+(?:\s+du\s+\d{{1,2}}(?:er)?\s+[a-zà-ÿ]+\s+\d{{4}})?|"
        rf"du\s+décret\s+n°\s*\d{{2,4}}-\d+(?:\s+du\s+\d{{1,2}}(?:er)?\s+[a-zà-ÿ]+\s+\d{{4}})?"
        rf")",
        re.IGNORECASE,
    )


def build_code_title_search_regex(code_titles: list[str] | tuple[str, ...] = _BUILTIN_CODE_TITLES) -> re.Pattern[str]:
    """Compile a search regex matching explicit French code titles (`du/le code ...`)."""
    expanded: set[str] = set()
    for title in _BUILTIN_CODE_TITLES:
        expanded.update(_expand_code_title_variants(title))
    for title in code_titles:
        expanded.update(_expand_code_title_variants(title))
    ordered = sorted(expanded, key=len, reverse=True)
    titles_alt = "|".join(_title_to_regex(t) for t in ordered)
    return re.compile(
        rf"\b(?:du|au|le|de\s+l['’]?|de)?\s*(?P<title>{titles_alt})(?![A-Za-zÀ-ÿ-])",
        re.IGNORECASE,
    )


def load_code_qualifier_regex(duckdb_path: Path | None) -> tuple[re.Pattern[str], re.Pattern[str]]:
    """Load distinct code titles from `snapshot.duckdb` and compile qualifier + search regexes."""
    if duckdb_path is None or not duckdb_path.exists():
        return _DEFAULT_CODE_QUAL_RE, _DEFAULT_CODE_SEARCH_RE
    conn = duckdb.connect(str(duckdb_path), read_only=True)
    titles = [r[0] for r in conn.execute("SELECT DISTINCT titre FROM codes").fetchall()]
    conn.close()
    return build_code_qualifier_regex(titles), build_code_title_search_regex(titles)


_DEFAULT_CODE_QUAL_RE = build_code_qualifier_regex(_BUILTIN_CODE_TITLES)
_DEFAULT_CODE_SEARCH_RE = build_code_title_search_regex(_BUILTIN_CODE_TITLES)

_RANGE_RE = re.compile(
    rf"\barticles?\s+(?P<start>{_NUM_TOKEN})\s+(?:à|au)\s+(?P<end>{_NUM_TOKEN})",
    re.IGNORECASE,
)

_COMPOUND_RE = re.compile(
    rf"\barticles\s+(?P<items>{_NUM_TOKEN}(?:\s*,\s*{_NUM_TOKEN})*\s*(?:,|et)\s*{_NUM_TOKEN})"
    rf"(?:\s+(?:à|au)\s+(?P<range_end>{_NUM_TOKEN}))?",
    re.IGNORECASE,
)

_ANAPHORA_CODE_RE = re.compile(
    rf"\barticles?\s+(?P<num>{_NUM_TOKEN})\s+(?P<qual>du\s+(?:présent|même)\s+code|dudit\s+code)\b",
    re.IGNORECASE,
)

_ANAPHORA_ART_RE = re.compile(
    rf"\b(?P<phrase>dudit\s+article(?!\s+(?:{_NUM_TOKEN}))|"
    rf"desdits\s+articles(?!\s+(?:{_NUM_TOKEN}))|"
    rf"[da]u\s+présent\s+article|"
    rf"à\s+l'article\s+précédent|de\s+l'article\s+précédent|"
    rf"de\s+l'article\s+suivant|aux\s+articles\s+précédents)\b",
    re.IGNORECASE,
)

_SINGLE_RE = re.compile(
    rf"\b(?:article|art\.?)\s+(?P<num>{_NUM_TOKEN})",
    re.IGNORECASE,
)

_SPLIT_ITEMS_RE = re.compile(r"\s*(?:,|\bet\b)\s*", re.IGNORECASE)
_STEM_TAIL_RE = re.compile(r"^(?P<stem>(?:\d+-)*)(?P<tail>\d+)$")


class F1Match(NamedTuple):
    category: str
    start: int
    end: int
    raw_match: str
    normalized_targets: str
    target_code_hint: str


def _overlaps(span: tuple[int, int], used: list[tuple[int, int]]) -> bool:
    s0, e0 = span
    return any(not (e0 <= s1 or s0 >= e1) for s1, e1 in used)


def _excerpt(text: str, start: int, end: int, radius: int = 65) -> str:
    lo = max(0, start - radius)
    hi = min(len(text), end + radius)
    snippet = text[lo:hi].replace("\n", " ").replace("\r", " ")
    if lo > 0:
        snippet = "..." + snippet
    if hi < len(text):
        snippet = snippet + "..."
    return snippet


def _format_target(lvl: NormLevel, canon: str) -> str:
    if lvl in (NormLevel.ANNEXE, NormLevel.UNPREFIXED):
        return canon
    return f"{lvl.value} {canon}"


def _expand_range(start_raw: str, end_raw: str) -> list[tuple[NormLevel, str]] | None:
    n1 = normalize_article_num(start_raw)
    n2 = normalize_article_num(end_raw)
    # If end omitted prefix (e.g. "L. 123-1 à 123-5"), inherit start's prefix
    if n1.norm_level != NormLevel.UNPREFIXED and n2.norm_level == NormLevel.UNPREFIXED:
        n2 = normalize_article_num(f"{n1.norm_level.value} {n2.canon_num}")
    if n1.norm_level != n2.norm_level:
        return None
    m1 = _STEM_TAIL_RE.match(n1.canon_num)
    m2 = _STEM_TAIL_RE.match(n2.canon_num)
    if not m1 or not m2:
        return None
    if m1.group("stem") != m2.group("stem"):
        return None
    v1 = int(m1.group("tail"))
    v2 = int(m2.group("tail"))
    if not (0 < v2 - v1 <= 50):
        return None
    stem = m1.group("stem")
    return [(n1.norm_level, f"{stem}{k}") for k in range(v1, v2 + 1)]


def _match_trailing_qualifier(
    text: str,
    end_pos: int,
    code_qual_re: re.Pattern[str],
) -> tuple[str, int]:
    """Match an optional validated statutory qualifier immediately following an article number."""
    m = code_qual_re.match(text, pos=end_pos)
    if not m:
        return "", end_pos
    return m.group(0).strip(), m.end()


def _resolve_code_hint(
    qual: str,
    text: str,
    span_start: int,
    src_code_cid: str,
    code_search_re: re.Pattern[str],
) -> str:
    """Resolve explicit qualifier or anaphoric code reference cleanly."""
    qlow = qual.lower()
    if "présent code" in qlow or "dudit code" in qlow:
        return f"SELF_CODE:{src_code_cid}"
    if "même code" in qlow:
        win_start = max(0, span_start - 1500)
        window = text[win_start:span_start]
        preceding = list(code_search_re.finditer(window))
        if preceding:
            title = re.sub(r"\s+", " ", preceding[-1].group("title")).strip()
            return f"ANAPHORIC_CODE:du {title}"
        return f"SELF_CODE:{src_code_cid}"
    return qual


def extract_citations_from_text(
    text: str,
    src_code_cid: str = "",
    *,
    code_qual_re: re.Pattern[str] = _DEFAULT_CODE_QUAL_RE,
    code_search_re: re.Pattern[str] = _DEFAULT_CODE_SEARCH_RE,
) -> list[F1Match]:
    """Conservatively extract F1 citations from plain French statutory text."""
    if not text:
        return []

    matches: list[F1Match] = []
    used_spans: list[tuple[int, int]] = []

    # 1. RANGE_EXPANSION
    for m in _RANGE_RE.finditer(text):
        qual, q_end = _match_trailing_qualifier(text, m.end(), code_qual_re)
        span = (m.start(), q_end)
        if _overlaps(span, used_spans):
            continue
        expanded = _expand_range(m.group("start"), m.group("end"))
        if not expanded:
            continue
        used_spans.append(span)
        hint = _resolve_code_hint(qual, text, span[0], src_code_cid, code_search_re)
        targets = "; ".join(_format_target(lvl, c) for lvl, c in expanded)
        matches.append(
            F1Match(
                category="RANGE_EXPANSION",
                start=span[0],
                end=span[1],
                raw_match=text[span[0] : span[1]],
                normalized_targets=f"{targets} (n={len(expanded)})",
                target_code_hint=hint,
            )
        )

    # 2. COMPOUND_LIST
    for m in _COMPOUND_RE.finditer(text):
        qual, q_end = _match_trailing_qualifier(text, m.end(), code_qual_re)
        span = (m.start(), q_end)
        if _overlaps(span, used_spans):
            continue
        raw_items = [p.strip() for p in _SPLIT_ITEMS_RE.split(m.group("items")) if p.strip()]
        if len(raw_items) < 2:
            continue
        parsed: list[tuple[NormLevel, str]] = []
        inherited_level: NormLevel | None = None
        inherited_stem = ""
        prev_tail: int | None = None
        valid = True
        range_end_raw = m.group("range_end")
        if range_end_raw:
            tail_expanded = _expand_range(raw_items[-1], range_end_raw)
            if not tail_expanded:
                continue
            head_items = raw_items[:-1]
        else:
            tail_expanded = []
            head_items = raw_items

        for item in head_items:
            n = normalize_article_num(item)
            if not n.canon_num:
                valid = False
                break
            if n.norm_level != NormLevel.UNPREFIXED:
                inherited_level = n.norm_level
            elif inherited_level is not None and re.match(r"^\d", n.canon_num):
                if (
                    inherited_stem
                    and prev_tail is not None
                    and n.canon_num.isdigit()
                    and 0 < int(n.canon_num) - prev_tail <= 50
                ):
                    n = normalize_article_num(f"{inherited_level.value} {inherited_stem}{n.canon_num}")
                else:
                    n = normalize_article_num(f"{inherited_level.value} {n.canon_num}")
            if m_st := _STEM_TAIL_RE.match(n.canon_num):
                inherited_stem = m_st.group("stem")
                prev_tail = int(m_st.group("tail"))
            else:
                inherited_stem = ""
                prev_tail = None
            parsed.append((n.norm_level, n.canon_num))
        if not valid:
            continue
        parsed.extend(tail_expanded)
        # Guard: if all items are unprefixed short integers (e.g. "articles 1 et 2") without code qual, require qualifier or hyphenated num
        if not qual and all(
            lvl == NormLevel.UNPREFIXED and "-" not in c for lvl, c in parsed
        ):
            continue
        # Deduplicate preserving order
        seen: set[tuple[NormLevel, str]] = set()
        uniq = [x for x in parsed if not (x in seen or seen.add(x))]
        if len(uniq) < 2:
            continue
        used_spans.append(span)
        hint = _resolve_code_hint(qual, text, span[0], src_code_cid, code_search_re)
        matches.append(
            F1Match(
                category="COMPOUND_LIST",
                start=span[0],
                end=span[1],
                raw_match=text[span[0] : span[1]],
                normalized_targets="; ".join(_format_target(lvl, c) for lvl, c in uniq),
                target_code_hint=hint,
            )
        )

    # 3. ANAPHORA (code-level and article-level)
    for m in _ANAPHORA_CODE_RE.finditer(text):
        span = (m.start(), m.end())
        if _overlaps(span, used_spans):
            continue
        n = normalize_article_num(m.group("num"))
        if not n.canon_num:
            continue
        used_spans.append(span)
        hint = _resolve_code_hint(m.group("qual"), text, span[0], src_code_cid, code_search_re)
        matches.append(
            F1Match(
                category="ANAPHORA",
                start=span[0],
                end=span[1],
                raw_match=m.group(0),
                normalized_targets=_format_target(n.norm_level, n.canon_num),
                target_code_hint=hint,
            )
        )

    for m in _ANAPHORA_ART_RE.finditer(text):
        span = (m.start(), m.end())
        if _overlaps(span, used_spans):
            continue
        used_spans.append(span)
        phrase = m.group("phrase").lower()
        if "présent article" in phrase or "dudit article" in phrase or "desdits articles" in phrase:
            target = "SELF_ARTICLE"
        elif "précédent" in phrase or "suivant" in phrase:
            target = "ADJACENT_ARTICLE"
        else:
            target = "ANAPHORIC_ARTICLE"
        matches.append(
            F1Match(
                category="ANAPHORA",
                start=span[0],
                end=span[1],
                raw_match=m.group(0),
                normalized_targets=target,
                target_code_hint=f"SELF_CODE:{src_code_cid}",
            )
        )

    # 4. SINGLE_EXPLICIT
    for m in _SINGLE_RE.finditer(text):
        qual, q_end = _match_trailing_qualifier(text, m.end(), code_qual_re)
        span = (m.start(), q_end)
        if _overlaps(span, used_spans):
            continue
        n = normalize_article_num(m.group("num"))
        if not n.canon_num:
            continue
        # High-precision guard: unprefixed bare integer without hyphen and without qualifier is ambiguous
        if n.norm_level == NormLevel.UNPREFIXED and "-" not in n.canon_num and not qual:
            continue
        used_spans.append(span)
        hint = _resolve_code_hint(qual, text, span[0], src_code_cid, code_search_re)
        matches.append(
            F1Match(
                category="SINGLE_EXPLICIT",
                start=span[0],
                end=span[1],
                raw_match=text[span[0] : span[1]],
                normalized_targets=_format_target(n.norm_level, n.canon_num),
                target_code_hint=hint,
            )
        )

    matches.sort(key=lambda x: x.start)
    return matches


def run_f1(
    duckdb_path: Path = Path("data/snapshot.duckdb"),
    out_csv: Path = Path("results/heuristics/f1_plaintext.csv"),
    out_summary: Path = Path("results/heuristics/f1_summary.json"),
) -> dict[str, object]:
    code_qual_re, code_search_re = load_code_qualifier_regex(duckdb_path)
    conn = duckdb.connect(str(duckdb_path), read_only=True)

    # Map XML-covered targets per source article
    xml_covered: dict[str, set[tuple[str, str]]] = defaultdict(set)
    for src_id, norm_level, canon_num in conn.execute(
        """
        WITH known AS (
            SELECT legi_id, norm_level, canon_num FROM articles
            UNION
            SELECT legi_id, norm_level, canon_num FROM target_article_meta
        )
        SELECT l.src_id, k.norm_level, k.canon_num
        FROM xml_links l
        JOIN known k ON l.dst_id = k.legi_id
        WHERE l.sens = 'source' AND l.typelien = 'CITATION'
        """
    ).fetchall():
        xml_covered[src_id].add((norm_level, canon_num))

    articles = conn.execute(
        """
        SELECT legi_id, code_cid, contenu_text
        FROM articles
        ORDER BY legi_id
        """
    ).fetchall()
    conn.close()

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    cat_counts: dict[str, int] = defaultdict(int)
    uncovered_counts: dict[str, int] = defaultdict(int)
    total = 0

    with out_csv.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow([
            "extraction_id",
            "src_id",
            "src_url",
            "src_code_cid",
            "category",
            "raw_match",
            "normalized_targets",
            "target_code_hint",
            "in_xml_links",
            "context_excerpt",
        ])

        for src_id, code_cid, text in articles:
            if not text:
                continue
            cov = xml_covered.get(src_id, set())
            for idx, m in enumerate(
                extract_citations_from_text(
                    text,
                    code_cid,
                    code_qual_re=code_qual_re,
                    code_search_re=code_search_re,
                )
            ):
                total += 1
                cat_counts[m.category] += 1
                # Determine XML link coverage for concrete article targets
                in_xml = False
                if m.category in ("SINGLE_EXPLICIT", "ANAPHORA") and m.normalized_targets not in ("SELF_ARTICLE", "ADJACENT_ARTICLE", "ANAPHORIC_ARTICLE"):
                    n = normalize_article_num(m.normalized_targets)
                    in_xml = (n.norm_level.value, n.canon_num) in cov
                elif m.category in ("RANGE_EXPANSION", "COMPOUND_LIST"):
                    raw_list = m.normalized_targets.split(" (n=")[0].split("; ")
                    parsed_list = [normalize_article_num(x) for x in raw_list]
                    in_xml = bool(parsed_list) and all((n.norm_level.value, n.canon_num) in cov for n in parsed_list)
                if not in_xml:
                    uncovered_counts[m.category] += 1

                writer.writerow([
                    f"{src_id}:{m.start}:{m.end}",
                    src_id,
                    LEGIFRANCE_ART_URL.format(src_id),
                    code_cid,
                    m.category,
                    m.raw_match,
                    m.normalized_targets,
                    m.target_code_hint,
                    "true" if in_xml else "false",
                    _excerpt(text, m.start, m.end),
                ])

    summary = {
        "total_extractions": total,
        "by_category": dict(sorted(cat_counts.items())),
        "uncovered_by_xml_links": dict(sorted(uncovered_counts.items())),
    }
    out_summary.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Run F1 conservative French plain-text citation extractor")
    parser.add_argument("--duckdb", type=Path, default=Path("data/snapshot.duckdb"))
    parser.add_argument("--out-csv", type=Path, default=Path("results/heuristics/f1_plaintext.csv"))
    parser.add_argument("--out-summary", type=Path, default=Path("results/heuristics/f1_summary.json"))
    args = parser.parse_args()
    summary = run_f1(args.duckdb, args.out_csv, args.out_summary)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
