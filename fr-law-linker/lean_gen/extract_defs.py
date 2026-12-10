"""Extract French statutory defined terms and cross-references across all 77 texts."""

from __future__ import annotations

from collections import defaultdict
import re

import duckdb

_DEF_HEADER_RE = re.compile(
    r"(?:au sens (?:du présent|de la présente|des présents|de l'article)"
    r"|on entend par"
    r"|est entendue? comme"
    r"|est considérée? comme"
    r"|sont considérées? comme)",
    re.IGNORECASE,
)

_QUOTED_TERM_RE = re.compile(
    r"[«\"“]\s*([A-Za-zÀ-ÖØ-öø-ÿ][A-Za-zÀ-ÖØ-öø-ÿ0-9 '\-’]{2,46})\s*[»\"”]"
)

_DEF_AFTER_RE = re.compile(
    r"^\s*(?::|,|;|\b(?:désigne|s'entend|est|sont|constitue|correspond|représente)\b)",
    re.IGNORECASE,
)

_STOP_TERMS = {
    "quinze jours",
    "un mois",
    "deux mois",
    "trois mois",
    "six mois",
    "un an",
    "le cas échéant",
    "le président",
    "le ministre",
    "l'autorité",
    "la commission",
    "l'état",
    "les parties",
    "en france",
}


def _clean_term(raw: str) -> str:
    return re.sub(r"\s+", " ", raw.strip()).lower()


def _is_valid_term(term: str) -> bool:
    if len(term) < 4 or len(term) > 48:
        return False
    if term in _STOP_TERMS:
        return False
    if ":" in term or ";" in term or "«" in term or "»" in term:
        return False
    words = term.split()
    if len(words) > 6:
        return False
    return True


def extract_definitions(conn: duckdb.DuckDBPyConnection) -> dict:
    """Extract per-code statutory `defs` and local/cross-code `defRefs` from `snapshot.duckdb`."""
    rows = conn.execute(
        """
        SELECT legi_id, code_cid, raw_num, contenu_text
        FROM articles
        WHERE contenu_text IS NOT NULL AND contenu_text != ''
        ORDER BY code_cid, legi_id
        """
    ).fetchall()

    code_terms: dict[str, set[str]] = defaultdict(set)
    term_to_codes: dict[str, set[str]] = defaultdict(set)

    # Pass 1: discover explicit definitions in statutory/regulatory text.
    for _lid, cid, _num, txt in rows:
        if not _DEF_HEADER_RE.search(txt):
            continue
        for hm in _DEF_HEADER_RE.finditer(txt):
            window = txt[hm.end() : hm.end() + 650]
            for tm in _QUOTED_TERM_RE.finditer(window):
                after = window[tm.end() : tm.end() + 45]
                if not _DEF_AFTER_RE.match(after):
                    continue
                term = _clean_term(tm.group(1))
                if _is_valid_term(term):
                    code_terms[cid].add(term)
                    term_to_codes[term].add(cid)

    # Sort each code's defined terms deterministically to build Lean `defs : List String`
    code_defs: dict[str, list[str]] = {
        cid: sorted(terms) for cid, terms in code_terms.items()
    }
    code_def_index: dict[str, dict[str, int]] = {
        cid: {t: idx for idx, t in enumerate(terms)}
        for cid, terms in code_defs.items()
    }

    # Filter out overly generic single words that only occur inside non-definitional quotes
    known_vocab = {t for t, cids in term_to_codes.items() if cids and len(t) >= 5}

    # Pass 2: collect quoted term usages and classify local-scope vs external-scope definition refs
    per_code_refs: dict[str, list[dict]] = defaultdict(list)
    seen_pairs: set[tuple[str, str, str]] = set()
    audit_rows: list[dict] = []

    for lid, cid, num, txt in rows:
        if "«" not in txt and '"' not in txt and "“" not in txt:
            continue
        local_map = code_def_index.get(cid, {})
        local_len = len(local_map)
        for tm in _QUOTED_TERM_RE.finditer(txt):
            term = _clean_term(tm.group(1))
            if term not in known_vocab:
                continue
            key = (cid, lid, term)
            if key in seen_pairs:
                continue
            seen_pairs.add(key)

            if term in local_map:
                def_idx = local_map[term]
                in_local = True
            else:
                def_idx = local_len  # Out-of-bounds sentinel => fault in Lean `defRefFaults`
                in_local = False

            per_code_refs[cid].append(
                {
                    "src_id": lid,
                    "raw_num": num,
                    "term": term,
                    "def_idx": def_idx,
                    "in_local": in_local,
                }
            )
            audit_rows.append(
                {
                    "code_cid": cid,
                    "src_legi_id": lid,
                    "src_raw_num": num,
                    "term": term,
                    "in_local_defs": in_local,
                    "defined_in_codes": ";".join(sorted(term_to_codes[term])),
                }
            )

    return {
        "code_defs": code_defs,
        "per_code_refs": per_code_refs,
        "audit_rows": audit_rows,
        "vocab_size": len(known_vocab),
    }
