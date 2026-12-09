"""Conservative article-level French legislative bill parser (Phase A4 / F5)."""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re
from typing import Iterable

from lxml import html

from bills.schema import (
    BillOperation,
    InsertArticle,
    ParsedBillPatch,
    RepealArticle,
    ReplaceArticle,
    UnparsedClause,
    UnparsedReason,
)
from etl.normalize import normalize_article_num

DEFAULT_HTML_PATH = Path("bills/raw/pjl26-192.html")
DEFAULT_META_PATH = Path("bills/raw/bill_meta.json")
DEFAULT_SLICE_TXT_PATH = Path("bills/raw/pjl26-192_slice.txt")
DEFAULT_PARSED_PATH = Path("results/bills/parsed_patch.json")

_SPACE_RE = re.compile(r"\s+")

_CONTAINER_HEADER_RE = re.compile(
    r"^(?:(?P<roman>[IVX]+)\.\s*[–-]\s+)?(?P<statute>.+?)\s+est\s+ainsi\s+modifi[ée]e?\s*:\s*$",
    re.IGNORECASE,
)

_ROMAN_PREFIX_RE = re.compile(r"^(?P<roman>[IVX]+)\.\s*[–-]\s+(?P<rest>.+)$")
_NUMITEM_PREFIX_RE = re.compile(r"^(?P<item>\d+°)\s+(?P<rest>.+)$")
_SUBITEM_START_RE = re.compile(r"^(?:[a-z]\)|[ivx]+\.|[–-])\s+")

_SINGLE_REPEAL_RE = re.compile(
    r"^L[’']article\s+(?P<art>(?:L\.?\s*O\.?|R\.?\s*\*|D\.?\s*\*|[LRDA])\.?\s*[0-9A-Za-z-]+(?:\s+(?:bis|ter|quater|quinquies|sexies|septies|octies|nonies|decies))?|\d+(?:-\d+)*)"
    r"(?:\s+(?P<code>du\s+code\s+[^.;]+?))?\s+est\s+abrogé\s*[.;]?\s*$"
)

_COMPOUND_REPEAL_RE = re.compile(
    r"^Les\s+articles\s+(?P<arts>(?:(?:L\.?\s*O\.?|R\.?\s*\*|D\.?\s*\*|[LRDA])\.?\s*[0-9A-Za-z-]+)"
    r"(?:\s*,\s*(?:(?:L\.?\s*O\.?|R\.?\s*\*|D\.?\s*\*|[LRDA])\.?\s*[0-9A-Za-z-]+))+)"
    r"(?:\s+(?P<extra>et\s+(?:le|la|les)\s+.+?))?"
    r"\s+(?P<code>du\s+code\s+[^.;]+?)\s+sont\s+abrogés\s*[.;]?\s*$"
)

_INSERT_RE = re.compile(
    r"^Après\s+l[’']article\s+(?P<after>(?:L\.?\s*O\.?|R\.?\s*\*|D\.?\s*\*|[LRDA])\.?\s*[0-9A-Za-z-]+(?:,[0-9A-Za-z-]+)*(?:\s+(?:bis|ter|quater|quinquies))?)"
    r"(?:\s+(?P<code>du\s+code\s+[^,]+?))?(?:\s*,\s*|\s+)(?:il\s+)?est\s+(?:inséré|ajouté)\s+un\s+article\s+"
    r"(?P<new>(?:L\.?\s*O\.?|R\.?\s*\*|D\.?\s*\*|[LRDA])\.?\s*[0-9A-Za-z-]+(?:\s+(?:bis|ter|quater|quinquies))?)"
    r"\s+ainsi\s+rédigé\s*:\s*$"
)

_REPLACE_RE = re.compile(
    r"^L[’']article\s+(?P<art>(?:L\.?\s*O\.?|R\.?\s*\*|D\.?\s*\*|[LRDA])\.?\s*[0-9A-Za-z-]+(?:\s+(?:bis|ter|quater|quinquies))?)"
    r"(?:\s+(?P<code>du\s+code\s+[^,]+?))?\s+(?:est\s+remplacé\s+par\s+les\s+dispositions\s+suivantes|est\s+ainsi\s+rédigé|est\s+rétabli\s+dans\s+la\s+rédaction\s+suivante)\s*:\s*$"
)


def _norm_ws(text: str) -> str:
    return _SPACE_RE.sub(" ", text).strip()


def _clean_code_phrase(raw: str) -> str:
    s = _norm_ws(raw).rstrip(".:;")
    m = re.search(r"\b(code\s+.+|livre\s+des\s+procédures\s+fiscales)$", s, re.IGNORECASE)
    if m:
        return m.group(1).strip()
    return s


def extract_dispositif_articles(html_path: Path) -> dict[str, list[str]]:
    """Extract verbatim dispositif paragraphs grouped by bill article (`Article N`)."""
    raw_html = html_path.read_text(encoding="utf-8")
    doc = html.fromstring(raw_html)
    articles_dom = doc.xpath("//article")
    root = articles_dom[0] if articles_dom else doc

    by_article: dict[str, list[str]] = {}
    current_article: str | None = None
    for el in root.xpath('.//*[contains(@class, "dispositif")]'):
        cls = el.get("class", "")
        text = _norm_ws(el.text_content())
        if not text:
            continue
        if "TCNumArticle" in cls:
            current_article = text
            by_article.setdefault(current_article, [])
        elif current_article is not None and ("TCTexte" in cls or "Normal" in cls):
            by_article[current_article].append(text)
    return by_article


def _strip_outer_quotes(quoted_lines: list[str]) -> str:
    joined = "\n".join(quoted_lines).strip()
    if joined.startswith("«"):
        joined = joined[1:].lstrip()
    # Strip trailing closing quote and legislative punctuation (e.g. '» ;' or '» .')
    joined = re.sub(r"\s*»\s*[.;]?\s*$", "", joined)
    # Strip leading '« ' on continuation paragraphs inside a multi-paragraph quote
    cleaned_lines = [re.sub(r"^«\s*", "", ln) for ln in joined.splitlines()]
    return "\n".join(cleaned_lines).strip()


def _infer_unparsed_reason(clause_text: str, is_codified: bool) -> UnparsedReason:
    low = clause_text.lower()
    if not is_codified:
        return "NON_CODIFIED_STATUTE"
    if "entre en vigueur" in low or "entrent en vigueur" in low or "s’appliquent" in low or "s'appliquent" in low:
        return "EFFECTIVE_DATE_OR_TRANSITIONAL"
    if re.search(r"l[’']intitulé\s+d", low):
        return "HEADING_REPLACEMENT"
    if re.search(r"devient\s+l[’']article|deviennent\s+respectivement", low):
        return "ARTICLE_RENUMBERING"
    if re.search(r"(?:la\s+section|le\s+chapitre|le\s+titre)\b.*\best\s+abrog", low):
        return "STRUCTURAL_DIVISION_REPEAL"
    if re.search(r"est\s+inséré(?:e)?\s+(?:un|une)\s+(?:chapitre|section|titre)|sont\s+ajoutés\s+deux\s+chapitres", low):
        return "STRUCTURAL_DIVISION_INSERTION"
    return "SUB_ARTICLE_EDIT"


def parse_bill_slice(
    by_article: dict[str, list[str]],
    selected_articles: Iterable[str],
    *,
    bill_id: str,
    source_url: str,
    html_sha256: str,
) -> ParsedBillPatch:
    """Parse selected bill articles into deterministic whole-article ops and honest UnparsedClauses."""
    selected = list(selected_articles)
    operations: list[BillOperation] = []
    op_counter = 0

    def next_op_id(prefix: str) -> str:
        nonlocal op_counter
        op_counter += 1
        return f"{prefix}-{op_counter:03d}"

    for bill_art in selected:
        if bill_art not in by_article:
            raise KeyError(f"Bill article not found in HTML: {bill_art}")
        paragraphs = by_article[bill_art]

        # Group paragraphs into top-level directive units with attached sub-items and quoted text.
        clauses: list[dict[str, object]] = []
        current_roman = ""
        current_code: str | None = None
        current_is_codified = True
        pending_sub_block = False

        for para in paragraphs:
            if para.startswith("«") or para.startswith(". ."):
                if clauses:
                    clauses[-1]["quoted_lines"].append(para)
                continue

            if (
                pending_sub_block
                and not _ROMAN_PREFIX_RE.match(para)
                and _SUBITEM_START_RE.match(para)
                and clauses
            ):
                clauses[-1]["sub_lines"].append(para)
                continue

            pending_sub_block = False

            # Detect Roman-numeral container header ("I. – Le code X est ainsi modifié :")
            m_hdr = _CONTAINER_HEADER_RE.match(para)
            if (
                m_hdr
                and not _NUMITEM_PREFIX_RE.match(para)
                and not re.search(r"\barticles?\b", m_hdr.group("statute"), re.IGNORECASE)
            ):
                if m_hdr.group("roman"):
                    current_roman = m_hdr.group("roman")
                statute_raw = m_hdr.group("statute")
                if re.search(r"\bcode\b", statute_raw, re.IGNORECASE):
                    current_code = _clean_code_phrase(statute_raw)
                    current_is_codified = True
                else:
                    current_code = _norm_ws(statute_raw)
                    current_is_codified = False
                continue

            # Regular clause paragraph
            clause_roman = current_roman
            rest = para
            m_rom = _ROMAN_PREFIX_RE.match(para)
            if m_rom:
                clause_roman = m_rom.group("roman")
                current_roman = clause_roman
                rest = m_rom.group("rest").strip()
                # Inline Roman clause may specify its own law or code ("VI. – Au premier alinéa de l'article 42 de la loi n° ...")
                if re.search(r"\bdu\s+présent\s+article\b", rest, re.IGNORECASE):
                    clause_is_codified = True
                    clause_code = None
                elif re.search(r"\bde\s+la\s+loi\s+n°|\bdu\s+décret\s+n°|\bde\s+l[’']ordonnance\s+n°", rest, re.IGNORECASE):
                    clause_is_codified = False
                    clause_code = None
                elif re.search(r"\bdu\s+code\b", rest, re.IGNORECASE):
                    m_c = re.search(
                        r"du\s+(code\s+(?:de\s+l[’'][\wà-ÿ'’-]+|de\s+la\s+[\wà-ÿ'’-]+(?:\s+[\wà-ÿ'’-]+){0,3}|des\s+[\wà-ÿ'’-]+(?:\s+[\wà-ÿ'’-]+){0,3}|du\s+[\wà-ÿ'’-]+|général\s+des\s+[\wà-ÿ'’-]+(?:\s+[\wà-ÿ'’-]+)?|civil|pénal|monétaire\s+et\s+financier))",
                        rest,
                        re.IGNORECASE,
                    )
                    clause_is_codified = True
                    clause_code = m_c.group(1) if m_c else current_code
                    current_code = clause_code
                    current_is_codified = True
                else:
                    clause_is_codified = current_is_codified
                    clause_code = current_code
            else:
                clause_is_codified = current_is_codified
                clause_code = current_code

            clause_item = ""
            m_item = _NUMITEM_PREFIX_RE.match(rest)
            if m_item:
                clause_item = m_item.group("item")
                rest = m_item.group("rest").strip()

            # Check if this line opens nested sub-items (`a)`, `b)`, ...)
            if rest.endswith(":") and not _INSERT_RE.match(rest) and not _REPLACE_RE.match(rest):
                pending_sub_block = True

            ref_parts = [bill_art]
            if clause_roman:
                ref_parts.append(clause_roman)
            if clause_item:
                ref_parts.append(clause_item)

            clauses.append(
                {
                    "bill_art": bill_art,
                    "clause_ref": " ".join(ref_parts),
                    "body": rest,
                    "full_lead": para,
                    "sub_lines": [],
                    "quoted_lines": [],
                    "code_raw": clause_code,
                    "is_codified": clause_is_codified,
                }
            )

        for cl in clauses:
            bill_art_name = str(cl["bill_art"])
            clause_ref = str(cl["clause_ref"])
            body = str(cl["body"])
            sub_lines: list[str] = cl["sub_lines"]  # type: ignore[assignment]
            quoted_lines: list[str] = cl["quoted_lines"]  # type: ignore[assignment]
            code_raw: str | None = cl["code_raw"]  # type: ignore[assignment]
            is_codified = bool(cl["is_codified"])

            raw_parts = [str(cl["full_lead"]), *sub_lines, *quoted_lines]
            raw_clause = "\n".join(raw_parts)
            quoted_text = _strip_outer_quotes(quoted_lines)

            if not is_codified or sub_lines:
                reason: UnparsedReason = "NON_CODIFIED_STATUTE" if not is_codified else "SUB_ARTICLE_EDIT"
                operations.append(
                    UnparsedClause(
                        op_id=next_op_id("UNP"),
                        bill_article=bill_art_name,
                        clause_ref=clause_ref,
                        target_code_raw=code_raw,
                        reason=reason,
                        raw_clause=raw_clause,
                    )
                )
                continue

            # 1. Compound whole-article repeal (with possible structural division remainder)
            if m := _COMPOUND_REPEAL_RE.match(body):
                target_code = _clean_code_phrase(m.group("code"))
                art_tokens = [a.strip() for a in m.group("arts").split(",") if a.strip()]
                for idx, art_raw in enumerate(art_tokens, start=1):
                    nn = normalize_article_num(art_raw)
                    operations.append(
                        RepealArticle(
                            op_id=next_op_id("REP"),
                            bill_article=bill_art_name,
                            clause_ref=f"{clause_ref} ({idx})",
                            target_code_raw=target_code,
                            target_article_raw=art_raw,
                            norm_level=nn.norm_level.value,
                            canon_num=nn.canon_num,
                            raw_clause=raw_clause,
                        )
                    )
                if m.group("extra"):
                    operations.append(
                        UnparsedClause(
                            op_id=next_op_id("UNP"),
                            bill_article=bill_art_name,
                            clause_ref=f"{clause_ref} (division)",
                            target_code_raw=target_code,
                            reason="STRUCTURAL_DIVISION_REPEAL",
                            raw_clause=f"{m.group('extra').strip()} {m.group('code').strip()} [from: {raw_clause}]",
                        )
                    )
                continue

            # 2. Single whole-article repeal
            if m := _SINGLE_REPEAL_RE.match(body):
                target_code = _clean_code_phrase(m.group("code")) if m.group("code") else (code_raw or "")
                art_raw = m.group("art").strip()
                nn = normalize_article_num(art_raw)
                operations.append(
                    RepealArticle(
                        op_id=next_op_id("REP"),
                        bill_article=bill_art_name,
                        clause_ref=clause_ref,
                        target_code_raw=target_code,
                        target_article_raw=art_raw,
                        norm_level=nn.norm_level.value,
                        canon_num=nn.canon_num,
                        raw_clause=raw_clause,
                    )
                )
                continue

            # 3. Whole-article insertion
            if (m := _INSERT_RE.match(body)) and quoted_text:
                target_code = _clean_code_phrase(m.group("code")) if m.group("code") else (code_raw or "")
                after_raw = m.group("after").strip()
                new_raw = m.group("new").strip()
                after_nn = normalize_article_num(after_raw)
                new_nn = normalize_article_num(new_raw)
                operations.append(
                    InsertArticle(
                        op_id=next_op_id("INS"),
                        bill_article=bill_art_name,
                        clause_ref=clause_ref,
                        target_code_raw=target_code,
                        after_article_raw=after_raw,
                        after_norm_level=after_nn.norm_level.value,
                        after_canon_num=after_nn.canon_num,
                        new_article_raw=new_raw,
                        new_norm_level=new_nn.norm_level.value,
                        new_canon_num=new_nn.canon_num,
                        quoted_text=quoted_text,
                        raw_clause=raw_clause,
                    )
                )
                continue

            # 4. Whole-article replacement
            if (m := _REPLACE_RE.match(body)) and quoted_text:
                target_code = _clean_code_phrase(m.group("code")) if m.group("code") else (code_raw or "")
                art_raw = m.group("art").strip()
                nn = normalize_article_num(art_raw)
                operations.append(
                    ReplaceArticle(
                        op_id=next_op_id("RPL"),
                        bill_article=bill_art_name,
                        clause_ref=clause_ref,
                        target_code_raw=target_code,
                        target_article_raw=art_raw,
                        norm_level=nn.norm_level.value,
                        canon_num=nn.canon_num,
                        quoted_text=quoted_text,
                        raw_clause=raw_clause,
                    )
                )
                continue

            # 5. Honest fallback to UnparsedClause (never guess complex sub-article edits)
            reason = _infer_unparsed_reason(body, is_codified=is_codified)
            operations.append(
                UnparsedClause(
                    op_id=next_op_id("UNP"),
                    bill_article=bill_art_name,
                    clause_ref=clause_ref,
                    target_code_raw=code_raw,
                    reason=reason,
                    raw_clause=raw_clause,
                )
            )

    op_counts = Counter(op.op_type for op in operations)
    unparsed_reasons = Counter(op.reason for op in operations if isinstance(op, UnparsedClause))
    total_ops = len(operations)
    parsed_whole_ops = (
        op_counts.get("RepealArticle", 0)
        + op_counts.get("InsertArticle", 0)
        + op_counts.get("ReplaceArticle", 0)
    )
    summary_counts: dict[str, int | float | dict[str, int]] = {
        "total_operations": total_ops,
        "parsed_whole_article_operations": parsed_whole_ops,
        "RepealArticle": op_counts.get("RepealArticle", 0),
        "InsertArticle": op_counts.get("InsertArticle", 0),
        "ReplaceArticle": op_counts.get("ReplaceArticle", 0),
        "UnparsedClause": op_counts.get("UnparsedClause", 0),
        "whole_article_coverage_pct": round((parsed_whole_ops / total_ops * 100.0) if total_ops else 0.0, 2),
        "unparsed_by_reason": dict(sorted(unparsed_reasons.items())),
    }

    return ParsedBillPatch(
        bill_id=bill_id,
        source_url=source_url,
        html_sha256=html_sha256,
        selected_bill_articles=selected,
        operations=operations,
        summary_counts=summary_counts,
    )


def write_slice_text(
    by_article: dict[str, list[str]],
    selected_articles: Iterable[str],
    out_path: Path,
) -> None:
    """Write verbatim text of selected bill articles to a plain-text reference file."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    chunks: list[str] = []
    for art in selected_articles:
        chunks.append(f"=== {art} ===")
        for line in by_article[art]:
            chunks.append(line)
        chunks.append("")
    out_path.write_text("\n".join(chunks), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Parse Senat bill slice into whole-article operations")
    parser.add_argument("--html", type=Path, default=DEFAULT_HTML_PATH)
    parser.add_argument("--meta", type=Path, default=DEFAULT_META_PATH)
    parser.add_argument("--slice-txt", type=Path, default=DEFAULT_SLICE_TXT_PATH)
    parser.add_argument("--out", type=Path, default=DEFAULT_PARSED_PATH)
    parser.add_argument("--all-articles", action="store_true", help="Parse all bill articles present in HTML")
    args = parser.parse_args()

    meta = json.loads(args.meta.read_text(encoding="utf-8"))
    by_article = extract_dispositif_articles(args.html)
    selected = list(by_article.keys()) if args.all_articles else meta["selected_bill_articles"]
    write_slice_text(by_article, selected, args.slice_txt)

    patch = parse_bill_slice(
        by_article,
        selected,
        bill_id=meta["bill_id"],
        source_url=meta["source_url"],
        html_sha256=meta["html_sha256"],
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(patch.model_dump_json(indent=2), encoding="utf-8")
    print(f"Parsed {args.meta} -> {args.out}")
    print("Summary:", json.dumps(patch.summary_counts, ensure_ascii=False))


if __name__ == "__main__":
    main()
