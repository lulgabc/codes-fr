"""NormLevel and canonical article number normalization for French LEGI data."""

from __future__ import annotations

from enum import StrEnum
import re
from typing import NamedTuple


class NormLevel(StrEnum):
    """Statutory hierarchy level encoded in French article numbering."""

    LO = "LO"
    L = "L"
    R_STAR = "R*"
    R = "R"
    D = "D"
    A = "A"
    ANNEXE = "ANNEXE"
    UNPREFIXED = "UNPREFIXED"


class NormalizedNum(NamedTuple):
    """Normalized article number representation."""

    norm_level: NormLevel
    canon_num: str
    raw_num: str


_UNICODE_DASHES_RE = re.compile(r"[\u2010-\u2015\u2212]")
_WHITESPACE_RE = re.compile(r"[\s\u00a0\u202f\u2009]+")
_LEADING_ARTICLE_RE = re.compile(r"^(?:Articles?|Art\.?)\s+", re.IGNORECASE)

_ANNEXE_RE = re.compile(r"^(?:Annexes?|Tableau|Rubrique|Bar[eè]me)\b", re.IGNORECASE)
_LO_RE = re.compile(r"^L\.?\s*O\.?\s*(?=\d)", re.IGNORECASE)
_R_STAR_RE = re.compile(r"^R\.?\s*\*\s*(?=\d)", re.IGNORECASE)
_D_STAR_RE = re.compile(r"^D\.?\s*\*\s*(?=\d)", re.IGNORECASE)
_SINGLE_PREFIX_RE = re.compile(
    r"^([LRDA])(?:\.\s*|\s+|\s*(?=\d))(?=\d|1\s*er\b|premier\b)",
    re.IGNORECASE,
)

_LATIN_SUFFIXES = (
    "duotricies|untricies|tricies|"
    "novovicies|octovicies|septvicies|sexvicies|quinvicies|quatervicies|"
    "tervicies|duovicies|unvicies|vicies|"
    "novodecies|octodecies|septdecies|sexdecies|quindecies|quaterdecies|"
    "terdecies|duodecies|undecies|decies|"
    "nonies|octies|septies|sexies|quinquies|quater|ter|bis"
)
_ATTACHED_SUFFIX_RE = re.compile(rf"(?:(?<=\d)|(?<=\b[A-Z]))(?i:{_LATIN_SUFFIXES})\b")
_STANDALONE_SUFFIX_RE = re.compile(rf"\b({_LATIN_SUFFIXES})\b", re.IGNORECASE)
_DASH_SPACE_RE = re.compile(r"\s*-\s*")
_ONE_ER_RE = re.compile(r"\b1\s*er\b", re.IGNORECASE)
_PREMIER_RE = re.compile(r"^premier\b", re.IGNORECASE)


def _preclean(text: str) -> str:
    s = _UNICODE_DASHES_RE.sub("-", text)
    s = _WHITESPACE_RE.sub(" ", s).strip()
    s = _LEADING_ARTICLE_RE.sub("", s)
    return s.strip()


def _normalize_body(body: str) -> str:
    s = body.lstrip(". ").strip()
    s = _DASH_SPACE_RE.sub("-", s)
    s = _PREMIER_RE.sub("1er", s)
    s = _ONE_ER_RE.sub("1er", s)
    s = _ATTACHED_SUFFIX_RE.sub(lambda m: " " + m.group(0), s)
    s = _STANDALONE_SUFFIX_RE.sub(lambda m: m.group(1).lower(), s)
    s = _WHITESPACE_RE.sub(" ", s).strip()
    return s


def normalize_article_num(raw_num: str | None) -> NormalizedNum:
    """Normalize a raw French article number into `(norm_level, canon_num, raw_num)`."""
    raw = "" if raw_num is None else raw_num
    cleaned = _preclean(raw)
    if not cleaned:
        return NormalizedNum(NormLevel.UNPREFIXED, "", raw)

    if _ANNEXE_RE.match(cleaned):
        return NormalizedNum(NormLevel.ANNEXE, _normalize_body(cleaned), raw)

    if m := _LO_RE.match(cleaned):
        body = cleaned[m.end() :]
        return NormalizedNum(NormLevel.LO, _normalize_body(body), raw)

    if m := _R_STAR_RE.match(cleaned):
        body = cleaned[m.end() :]
        return NormalizedNum(NormLevel.R_STAR, _normalize_body(body), raw)

    if m := _D_STAR_RE.match(cleaned):
        body = cleaned[m.end() :]
        return NormalizedNum(NormLevel.D, "*" + _normalize_body(body), raw)

    if m := _SINGLE_PREFIX_RE.match(cleaned):
        prefix = m.group(1).upper()
        body = cleaned[m.end() :]
        return NormalizedNum(NormLevel(prefix), _normalize_body(body), raw)

    return NormalizedNum(NormLevel.UNPREFIXED, _normalize_body(cleaned), raw)
