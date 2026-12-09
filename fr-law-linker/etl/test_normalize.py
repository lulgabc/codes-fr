"""Boundary tests for French article number normalization."""

import pytest

from etl.normalize import NormLevel, NormalizedNum, normalize_article_num


@pytest.mark.parametrize(
    ("raw", "expected_level", "expected_canon"),
    [
        # Empty / None / whitespace
        (None, NormLevel.UNPREFIXED, ""),
        ("", NormLevel.UNPREFIXED, ""),
        ("   ", NormLevel.UNPREFIXED, ""),
        ("\u00a0\u202f", NormLevel.UNPREFIXED, ""),
        # LO (Loi organique)
        ("LO111-10", NormLevel.LO, "111-10"),
        ("LO 111-10", NormLevel.LO, "111-10"),
        ("L.O. 111-10", NormLevel.LO, "111-10"),
        ("L. O. 771-2", NormLevel.LO, "771-2"),
        ("lo.111-1", NormLevel.LO, "111-1"),
        ("Article L.O. 111-10 bis", NormLevel.LO, "111-10 bis"),
        # L (Législatif)
        ("L1234-9", NormLevel.L, "1234-9"),
        ("L. 1234-9", NormLevel.L, "1234-9"),
        ("L.1234-9", NormLevel.L, "1234-9"),
        ("L 1234-9", NormLevel.L, "1234-9"),
        ("l. 123-1", NormLevel.L, "123-1"),
        ("L1", NormLevel.L, "1"),
        ("L. 1er", NormLevel.L, "1er"),
        ("L 1 er", NormLevel.L, "1er"),
        ("L. premier", NormLevel.L, "1er"),
        ("Article L. 1234-9", NormLevel.L, "1234-9"),
        ("Art. L. 211-1 BIS", NormLevel.L, "211-1 bis"),
        ("L. 123\u20131", NormLevel.L, "123-1"),
        ("L.\u00a0123\u20144", NormLevel.L, "123-4"),
        ("L. 123 - 4", NormLevel.L, "123-4"),
        # R* (Décret en Conseil d'État et délibéré en conseil des ministres / R*)
        ("R* 107 A-1", NormLevel.R_STAR, "107 A-1"),
        ("R*99", NormLevel.R_STAR, "99"),
        ("R.* 12-1", NormLevel.R_STAR, "12-1"),
        ("r* 41-2 bis", NormLevel.R_STAR, "41-2 bis"),
        # R (Décret en Conseil d'État)
        ("R1234-1", NormLevel.R, "1234-1"),
        ("R. 1234-1", NormLevel.R, "1234-1"),
        ("R.1234-4", NormLevel.R, "1234-4"),
        ("R 1424-59", NormLevel.R, "1424-59"),
        # D and D* (Décret simple)
        ("D99-9", NormLevel.D, "99-9"),
        ("D. 123-4", NormLevel.D, "123-4"),
        ("D*1131-1", NormLevel.D, "*1131-1"),
        ("D* 1131-1", NormLevel.D, "*1131-1"),
        ("D.* 1131-1", NormLevel.D, "*1131-1"),
        # A (Arrêté)
        ("A 1er", NormLevel.A, "1er"),
        ("A. 123-1", NormLevel.A, "123-1"),
        ("A123-1 quater", NormLevel.A, "123-1 quater"),
        # ANNEXE (checked before A/R/L)
        ("Annexe 9-2", NormLevel.ANNEXE, "Annexe 9-2"),
        ("Annexes à l'article D912-15", NormLevel.ANNEXE, "Annexes à l'article D912-15"),
        ("Tableau n° 57 bis", NormLevel.ANNEXE, "Tableau n° 57 bis"),
        ("Tableau n° 47 TER", NormLevel.ANNEXE, "Tableau n° 47 ter"),
        ("Rubrique 7", NormLevel.ANNEXE, "Rubrique 7"),
        ("Barème 1", NormLevel.ANNEXE, "Barème 1"),
        # UNPREFIXED (Code civil, CGI, liminaire)
        ("1", NormLevel.UNPREFIXED, "1"),
        ("1er", NormLevel.UNPREFIXED, "1er"),
        ("1 ER", NormLevel.UNPREFIXED, "1er"),
        ("premier", NormLevel.UNPREFIXED, "1er"),
        ("1240", NormLevel.UNPREFIXED, "1240"),
        ("382-0 C bis", NormLevel.UNPREFIXED, "382-0 C bis"),
        ("382-0 C  Bis", NormLevel.UNPREFIXED, "382-0 C bis"),
        ("1609 quinvicies", NormLevel.UNPREFIXED, "1609 quinvicies"),
        ("1609 QUINVICIES", NormLevel.UNPREFIXED, "1609 quinvicies"),
        ("200 A", NormLevel.UNPREFIXED, "200 A"),
        ("310-0 H", NormLevel.UNPREFIXED, "310-0 H"),
        ("1384 A", NormLevel.UNPREFIXED, "1384 A"),
        ("123-1BIS", NormLevel.UNPREFIXED, "123-1 bis"),
        ("123-1TER", NormLevel.UNPREFIXED, "123-1 ter"),
        ("123-1QUATER", NormLevel.UNPREFIXED, "123-1 quater"),
        ("123-1 bis ter", NormLevel.UNPREFIXED, "123-1 bis ter"),
        ("liminaire", NormLevel.UNPREFIXED, "liminaire"),
        ("Article 1240", NormLevel.UNPREFIXED, "1240"),
    ],
)
def test_normalize_article_num_cases(
    raw: str | None, expected_level: NormLevel, expected_canon: str
) -> None:
    res = normalize_article_num(raw)
    assert isinstance(res, NormalizedNum)
    assert res.norm_level == expected_level
    assert res.canon_num == expected_canon
    assert res.raw_num == ("" if raw is None else raw)


def test_equivalences_across_formatting() -> None:
    variants = ["L. 1234-9", "L1234-9", "L.1234-9", "Article L. 1234\u20139", "l.\u00a01234-9"]
    normalized = {(r.norm_level, r.canon_num) for r in map(normalize_article_num, variants)}
    assert normalized == {(NormLevel.L, "1234-9")}


def test_d_star_does_not_collide_with_d() -> None:
    d_star = normalize_article_num("D*1131-1")
    d_plain = normalize_article_num("D1131-1")
    assert d_star.norm_level == NormLevel.D
    assert d_plain.norm_level == NormLevel.D
    assert d_star.canon_num != d_plain.canon_num


def test_normalization_is_idempotent_on_prefixed_and_unprefixed() -> None:
    samples = ["L. 1234-9", "LO 111-10", "R* 107 A-1", "D*1131-1", "A 1er", "382-0 C bis", "Tableau n° 57 bis"]
    for s in samples:
        first = normalize_article_num(s)
        re_input = (
            first.canon_num
            if first.norm_level in (NormLevel.ANNEXE, NormLevel.UNPREFIXED)
            else f"{first.norm_level} {first.canon_num}"
        )
        second = normalize_article_num(re_input)
        assert (second.norm_level, second.canon_num) == (first.norm_level, first.canon_num)
