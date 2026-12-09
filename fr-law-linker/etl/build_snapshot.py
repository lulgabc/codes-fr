"""Build immutable T0 DuckDB snapshot from legi_raw.sqlite."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sqlite3
from typing import Iterable

import duckdb
from lxml import etree, html as lxml_html

from etl.normalize import normalize_article_num

CGI_CID = "LEGITEXT000006069577"
CGI_ANNEX_CIDS = frozenset({
    "LEGITEXT000006069568",
    "LEGITEXT000006069569",
    "LEGITEXT000006069574",
    "LEGITEXT000006069576",
})
PILOT_CIDS = frozenset({
    "LEGITEXT000006070721",  # Code civil
    "LEGITEXT000006072050",  # Code du travail
    CGI_CID,
    *CGI_ANNEX_CIDS,
})
CONSTITUTION_CID = "JORFTEXT000000571356"
CONSTITUTION_ID = "LEGITEXT000006071194"

_WS_RE = re.compile(r"[\s\u00a0\u202f\u2009]+")
_OVERSEAS_TERRITORY_RE = re.compile(
    r"nouvelle-calédonie|polynésie française|wallis[\s-]+et[\s-]+futuna|"
    r"terres australes|saint-barthélemy|saint-martin|"
    r"saint-pierre-et-miquelon|mayotte|collectivités d'outre-mer|outre-mer",
    re.IGNORECASE,
)
_OVERSEAS_MARKER_RE = re.compile(
    r"dispositions applicables|dans sa rédaction résultant|"
    r"dans leur rédaction résultant|applicables?\s+(?:en|à)\b|tableau",
    re.IGNORECASE,
)
_ART_REF_IN_TABLE_RE = re.compile(
    r"\b(?:articles?|art\.?)\s+(?:L\.?\s*O\.?|R\.?\s*\*|D\.?\s*\*|[LRDA]\.?)?\s*\d+",
    re.IGNORECASE,
)
_TITLE_ART_RE = re.compile(
    r"(?:-\s*art\.?\s*|articles?\s+)([^\(\n,]+?)(?:\s*\([A-Z]+\))?$",
    re.IGNORECASE,
)
_TEXT_NUM_RE = re.compile(r"\bn[°o]?\s*(\d{2,4}-\d+)", re.IGNORECASE)


def _clean_space(text: str) -> str:
    return _WS_RE.sub(" ", text).strip()


def _norm_match_text(text: str) -> str:
    s = text.replace("\u2013", "-").replace("\u2014", "-").replace("\u2212", "-")
    return _clean_space(s).lower()


def _parent_code_cid(code_cid: str) -> str:
    return CGI_CID if code_cid in CGI_ANNEX_CIDS else code_cid


def parse_bloc_textuel(bloc_html: str | None) -> tuple[str, str, str, str, bool]:
    """Return `(contenu_text, table_text, prose_text, table_status, is_overseas_table)`."""
    if not bloc_html or not bloc_html.strip():
        return "", "", "", "NONE", False

    try:
        root = lxml_html.fromstring(f"<div>{bloc_html}</div>")
    except (etree.XMLSyntaxError, etree.ParserError):
        plain = _clean_space(bloc_html)
        return plain, "", plain, "NONE", False

    contenu_text = _clean_space(" ".join(root.itertext()))
    tables = root.xpath(".//table")
    if not tables:
        return contenu_text, "", contenu_text, "NONE", False

    table_chunks = [_clean_space(" ".join(t.itertext())) for t in tables]
    table_text = _clean_space(" ".join(c for c in table_chunks if c))

    # Clone root and strip <table> nodes to measure non-table prose accurately.
    prose_root = lxml_html.fromstring(f"<div>{bloc_html}</div>")
    for tbl in prose_root.xpath(".//table"):
        parent = tbl.getparent()
        if parent is not None:
            tail = tbl.tail
            if tail:
                prev = tbl.getprevious()
                if prev is not None:
                    prev.tail = (prev.tail or "") + tail
                else:
                    parent.text = (parent.text or "") + tail
            parent.remove(tbl)
    prose_text = _clean_space(" ".join(prose_root.itertext()))

    table_status = "MIXED" if len(prose_text) >= 30 else "TABLE_ONLY"

    full_lower = contenu_text.lower()
    has_territory = bool(_OVERSEAS_TERRITORY_RE.search(full_lower))
    has_marker = bool(_OVERSEAS_MARKER_RE.search(full_lower))
    table_art_refs = len(_ART_REF_IN_TABLE_RE.findall(table_text))
    is_overseas = bool(
        has_territory and (has_marker or table_art_refs >= 5)
    ) or (table_art_refs >= 12 and has_marker)

    return contenu_text, table_text, prose_text, table_status, is_overseas


def _candidate_tokens_for_link(
    dst_titre: str | None,
    target_raw_num: str | None,
) -> list[str]:
    """Build normalized match tokens for a citation link inside MIXED articles."""
    tokens: list[str] = []

    def add_num_variants(raw: str) -> None:
        norm = normalize_article_num(raw)
        if not norm.canon_num:
            return
        if norm.norm_level.value in ("ANNEXE", "UNPREFIXED"):
            tokens.append(_norm_match_text(norm.canon_num))
        else:
            lvl = norm.norm_level.value.lower()
            canon = norm.canon_num.lower()
            tokens.append(f"{lvl} {canon}")
            tokens.append(f"{lvl}. {canon}")
            tokens.append(f"{lvl}.{canon}")
            tokens.append(f"{lvl}{canon}")

    if target_raw_num:
        add_num_variants(target_raw_num)

    if dst_titre:
        if m := _TITLE_ART_RE.search(dst_titre):
            add_num_variants(m.group(1))
        if m := _TEXT_NUM_RE.search(dst_titre):
            tokens.append(m.group(1).lower())

    # Deduplicate preserving order, drop ultra-short numeric tokens like "1" unless unique
    seen: set[str] = set()
    out: list[str] = []
    for tok in tokens:
        if tok and tok not in seen:
            seen.add(tok)
            out.append(tok)
    return out


def _token_in_text(token: str, haystack_norm: str) -> bool:
    if not token or not haystack_norm:
        return False
    if len(token) <= 2 and token.isdigit():
        return bool(re.search(rf"\b{re.escape(token)}\b", haystack_norm))
    return token in haystack_norm


def derive_link_in_table(
    table_status: str,
    table_text_norm: str,
    prose_text_norm: str,
    dst_titre: str | None,
    target_raw_num: str | None,
) -> bool:
    """Deterministically derive `in_table` for a `sens='source'` XML link."""
    if table_status == "NONE":
        return False
    if table_status == "TABLE_ONLY":
        return True
    tokens = _candidate_tokens_for_link(dst_titre, target_raw_num)
    if not tokens:
        return False
    in_tbl = any(_token_in_text(tok, table_text_norm) for tok in tokens)
    in_prose = any(_token_in_text(tok, prose_text_norm) for tok in tokens)
    return in_tbl and not in_prose


def _chunks(items: list[str], size: int = 900) -> Iterable[list[str]]:
    for i in range(0, len(items), size):
        yield items[i : i + size]


def build_snapshot(
    sqlite_path: Path,
    meta_path: Path,
    out_path: Path,
    pilot: bool,
) -> dict[str, int | str]:
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    t0_date: str = meta["t0_date"]

    sconn = sqlite3.connect(f"file:{sqlite_path}?mode=ro", uri=True)
    sconn.row_factory = sqlite3.Row

    # 1. Load all code_en_vigueur codes + 1958 Constitution (deduplicated per cid)
    code_rows_raw = sconn.execute(
        """
        SELECT cid, id, titre, titrefull, etat, dossier, date_debut, mtime
        FROM textes_versions
        WHERE (dossier = 'code_en_vigueur' AND nature = 'CODE')
           OR cid = ?
        ORDER BY cid,
                 CASE WHEN etat = 'VIGUEUR' THEN 0 ELSE 1 END,
                 date_debut DESC,
                 mtime DESC
        """,
        (CONSTITUTION_CID,),
    ).fetchall()

    all_codes: dict[str, dict[str, object]] = {}
    for row in code_rows_raw:
        cid = row["cid"]
        if cid not in all_codes:
            all_codes[cid] = {
                "code_cid": cid,
                "legi_id": row["id"],
                "titre": row["titre"] or "",
                "titrefull": row["titrefull"] or "",
                "parent_code_cid": _parent_code_cid(cid),
                "etat": row["etat"] or "",
                "dossier": row["dossier"] or "",
                "is_pilot_code": cid in PILOT_CIDS,
            }

    selected_code_cids = sorted(
        cid for cid in all_codes if (not pilot or cid in PILOT_CIDS)
    )
    selected_codes = [all_codes[cid] for cid in selected_code_cids]

    # 2. Extract T0-active articles for selected codes
    sconn.execute("CREATE TEMP TABLE sel_cids (cid TEXT PRIMARY KEY)")
    sconn.executemany(
        "INSERT INTO sel_cids VALUES (?)", [(c,) for c in selected_code_cids]
    )

    art_rows = sconn.execute(
        """
        SELECT a.id, a.cid, a.section, a.num, a.etat, a.date_debut, a.date_fin,
               a.type, a.bloc_textuel
        FROM articles a
        JOIN sel_cids s ON a.cid = s.cid
        WHERE a.etat IN ('VIGUEUR', 'ABROGE_DIFF')
          AND a.date_debut <= ?
          AND (a.date_fin IS NULL OR a.date_fin = '' OR a.date_fin > ?)
          AND (a.date_fin IS NULL OR a.date_fin = '' OR a.date_debut != a.date_fin)
        ORDER BY a.cid, a.id
        """,
        (t0_date, t0_date),
    ).fetchall()

    article_records: list[tuple] = []
    article_table_info: dict[str, tuple[str, str, str]] = {}
    article_parent_family: dict[str, str] = {}

    for row in art_rows:
        legi_id = row["id"]
        code_cid = row["cid"]
        parent_family = _parent_code_cid(code_cid)
        norm = normalize_article_num(row["num"])
        bloc_html = row["bloc_textuel"] or ""
        contenu_text, table_text, prose_text, table_status, is_overseas = (
            parse_bloc_textuel(bloc_html)
        )
        article_records.append((
            legi_id,
            code_cid,
            parent_family,
            row["section"] or "",
            row["num"] or "",
            norm.norm_level.value,
            norm.canon_num,
            row["etat"] or "",
            row["date_debut"] or "",
            row["date_fin"] or "",
            row["type"] or "",
            table_status,
            is_overseas,
            bloc_html,
            contenu_text,
        ))
        article_parent_family[legi_id] = parent_family
        if table_status != "NONE":
            article_table_info[legi_id] = (
                table_status,
                _norm_match_text(table_text),
                _norm_match_text(prose_text),
            )

    # 3. Build external_index from all textes_versions (dedup by id + distinct cid)
    tv_rows = sconn.execute(
        """
        SELECT id, cid, nature, titre, etat, dossier, date_debut, mtime
        FROM textes_versions
        ORDER BY CASE WHEN etat = 'VIGUEUR' THEN 0 ELSE 1 END,
                 date_debut DESC,
                 mtime DESC
        """
    ).fetchall()

    ext_map: dict[str, tuple[str, str, str, str, str, str, str]] = {}
    cid_best: dict[str, sqlite3.Row] = {}
    for row in tv_rows:
        eid = row["id"]
        cid = row["cid"]
        is_const = eid == CONSTITUTION_ID or cid == CONSTITUTION_CID
        if eid not in ext_map:
            ext_map[eid] = (
                eid,
                cid,
                row["nature"] or "",
                row["titre"] or "",
                row["etat"] or "",
                row["dossier"] or "",
                "CONSTITUTION" if is_const else "LEGI_VERSION",
            )
        if cid and cid not in cid_best:
            cid_best[cid] = row

    for cid, row in cid_best.items():
        if cid not in ext_map:
            is_const = cid == CONSTITUTION_CID or row["id"] == CONSTITUTION_ID
            ext_map[cid] = (
                cid,
                cid,
                row["nature"] or "",
                row["titre"] or "",
                row["etat"] or "",
                row["dossier"] or "",
                "CONSTITUTION" if is_const else "LEGI_CHRONICLE_CID",
            )

    # 4. Extract indexed xml_links (source + cible) for selected articles
    sconn.execute("CREATE TEMP TABLE sel_arts (id TEXT PRIMARY KEY)")
    sconn.executemany(
        "INSERT INTO sel_arts VALUES (?)", [(r[0],) for r in article_records]
    )

    src_links = sconn.execute(
        """
        SELECT l.src_id, l.dst_id, l.dst_cid, l.dst_titre, l.typelien
        FROM liens l
        JOIN sel_arts s ON l.src_id = s.id
        WHERE NOT l._reversed
        """
    ).fetchall()

    rev_links = sconn.execute(
        """
        SELECT l.src_id, l.dst_id, l.dst_cid, l.dst_titre, l.typelien
        FROM liens l
        JOIN sel_arts s ON l.dst_id = s.id
        WHERE l._reversed
        """
    ).fetchall()

    # Collect target LEGIARTI/JORFARTI metadata
    target_ids = sorted({
        x
        for row in (*src_links, *rev_links)
        for x in (row["dst_id"], row["src_id"])
        if x and (x.startswith("LEGIARTI") or x.startswith("JORFARTI"))
        and x not in article_parent_family
    })

    target_meta_records: list[tuple] = []
    target_raw_num_map: dict[str, str] = {}
    target_cid_map: dict[str, str] = {}

    for legi_id, code_cid, *_rest in article_records:
        target_cid_map[legi_id] = code_cid
        target_raw_num_map[legi_id] = _rest[2]  # raw_num

    for chunk in _chunks(target_ids):
        qmarks = ",".join("?" * len(chunk))
        for row in sconn.execute(
            f"""
            SELECT id, cid, num, etat, date_debut, date_fin, dossier
            FROM articles
            WHERE id IN ({qmarks})
            """,
            chunk,
        ):
            tid = row["id"]
            tcid = row["cid"]
            norm = normalize_article_num(row["num"])
            target_raw_num_map[tid] = row["num"] or ""
            target_cid_map[tid] = tcid
            target_meta_records.append((
                tid,
                tcid,
                _parent_code_cid(tcid),
                row["num"] or "",
                norm.norm_level.value,
                norm.canon_num,
                row["etat"] or "",
                row["date_debut"] or "",
                row["date_fin"] or "",
                row["dossier"] or "",
            ))

    def classify_scope(
        src_family: str,
        dst_id: str,
        dst_cid: str,
    ) -> str:
        resolved_cid = dst_cid or target_cid_map.get(dst_id, "")
        if resolved_cid in all_codes:
            if _parent_code_cid(resolved_cid) == src_family:
                return "INTERNAL_SAME_FAMILY"
            return "INTERNAL_OTHER_CODE"
        if (resolved_cid and resolved_cid in ext_map) or (dst_id and dst_id in ext_map):
            return "EXTERNAL_IN_LEGI"
        if (resolved_cid.startswith("JORFTEXT")) or (dst_id.startswith("JORFTEXT")):
            return "UNCONSOLIDATED_JORF"
        return "UNKNOWN"

    link_records: list[tuple] = []
    for row in src_links:
        src_id = row["src_id"]
        dst_id = row["dst_id"] or ""
        dst_cid = row["dst_cid"] or ""
        dst_titre = row["dst_titre"] or ""
        typelien = row["typelien"] or ""
        src_family = article_parent_family[src_id]

        if src_id in article_table_info:
            t_status, t_text_norm, p_text_norm = article_table_info[src_id]
            in_table = derive_link_in_table(
                t_status,
                t_text_norm,
                p_text_norm,
                dst_titre,
                target_raw_num_map.get(dst_id),
            )
        else:
            in_table = False

        scope = classify_scope(src_family, dst_id, dst_cid)
        link_records.append((
            src_id,
            dst_id,
            dst_cid,
            dst_titre,
            typelien,
            "source",
            in_table,
            scope,
        ))

    for row in rev_links:
        src_id = row["src_id"] or ""
        dst_id = row["dst_id"]
        dst_cid = row["dst_cid"] or ""
        dst_titre = row["dst_titre"] or ""
        typelien = row["typelien"] or ""
        dst_family = article_parent_family[dst_id]
        scope = classify_scope(dst_family, src_id, dst_cid)
        link_records.append((
            src_id,
            dst_id,
            dst_cid,
            dst_titre,
            typelien,
            "cible",
            False,
            scope,
        ))

    sconn.close()

    # 5. Write atomically to DuckDB
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = out_path.with_suffix(".duckdb.tmp")
    if tmp_path.exists():
        tmp_path.unlink()

    dconn = duckdb.connect(str(tmp_path))
    dconn.execute("""
        CREATE TABLE codes (
            code_cid VARCHAR PRIMARY KEY,
            legi_id VARCHAR NOT NULL,
            titre VARCHAR NOT NULL,
            titrefull VARCHAR NOT NULL,
            parent_code_cid VARCHAR NOT NULL,
            etat VARCHAR NOT NULL,
            dossier VARCHAR NOT NULL,
            is_pilot_code BOOLEAN NOT NULL
        );
        CREATE TABLE articles (
            legi_id VARCHAR PRIMARY KEY,
            code_cid VARCHAR NOT NULL,
            parent_code_cid VARCHAR NOT NULL,
            section_id VARCHAR NOT NULL,
            raw_num VARCHAR NOT NULL,
            norm_level VARCHAR NOT NULL,
            canon_num VARCHAR NOT NULL,
            etat VARCHAR NOT NULL,
            date_debut VARCHAR NOT NULL,
            date_fin VARCHAR NOT NULL,
            article_type VARCHAR NOT NULL,
            table_status VARCHAR NOT NULL,
            is_overseas_table BOOLEAN NOT NULL,
            contenu_html VARCHAR NOT NULL,
            contenu_text VARCHAR NOT NULL
        );
        CREATE TABLE xml_links (
            src_id VARCHAR NOT NULL,
            dst_id VARCHAR NOT NULL,
            dst_cid VARCHAR NOT NULL,
            dst_titre VARCHAR NOT NULL,
            typelien VARCHAR NOT NULL,
            sens VARCHAR NOT NULL,
            in_table BOOLEAN NOT NULL,
            target_scope VARCHAR NOT NULL
        );
        CREATE TABLE external_index (
            entity_id VARCHAR PRIMARY KEY,
            cid VARCHAR NOT NULL,
            nature VARCHAR NOT NULL,
            titre VARCHAR NOT NULL,
            etat VARCHAR NOT NULL,
            dossier VARCHAR NOT NULL,
            source_scope VARCHAR NOT NULL
        );
        CREATE TABLE target_article_meta (
            legi_id VARCHAR PRIMARY KEY,
            code_cid VARCHAR NOT NULL,
            parent_code_cid VARCHAR NOT NULL,
            raw_num VARCHAR NOT NULL,
            norm_level VARCHAR NOT NULL,
            canon_num VARCHAR NOT NULL,
            etat VARCHAR NOT NULL,
            date_debut VARCHAR NOT NULL,
            date_fin VARCHAR NOT NULL,
            dossier VARCHAR NOT NULL
        );
        CREATE TABLE snapshot_meta (
            key VARCHAR PRIMARY KEY,
            value VARCHAR NOT NULL
        );
    """)

    dconn.executemany(
        "INSERT INTO codes VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [
            (
                c["code_cid"],
                c["legi_id"],
                c["titre"],
                c["titrefull"],
                c["parent_code_cid"],
                c["etat"],
                c["dossier"],
                c["is_pilot_code"],
            )
            for c in selected_codes
        ],
    )
    dconn.executemany(
        "INSERT INTO articles VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        article_records,
    )
    dconn.executemany(
        "INSERT INTO xml_links VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        link_records,
    )
    dconn.executemany(
        "INSERT INTO external_index VALUES (?, ?, ?, ?, ?, ?, ?)",
        list(ext_map.values()),
    )
    dconn.executemany(
        "INSERT INTO target_article_meta VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        target_meta_records,
    )

    meta_rows = [
        ("t0_date", t0_date),
        ("mode", "pilot" if pilot else "all"),
        ("tarball_filename", meta["tarball_filename"]),
        ("tarball_sha256", meta["sha256"]),
        (
            "built_at_utc",
            datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        ),
    ]
    dconn.executemany("INSERT INTO snapshot_meta VALUES (?, ?)", meta_rows)

    dconn.execute("CREATE INDEX idx_articles_lookup ON articles (code_cid, section_id, norm_level, canon_num)")
    dconn.execute("CREATE INDEX idx_links_src ON xml_links (src_id, sens)")
    dconn.execute("CREATE INDEX idx_links_dst ON xml_links (dst_id, sens)")
    dconn.close()

    os.replace(tmp_path, out_path)

    return {
        "t0_date": t0_date,
        "mode": "pilot" if pilot else "all",
        "codes": len(selected_codes),
        "articles": len(article_records),
        "xml_links": len(link_records),
        "external_index": len(ext_map),
        "target_article_meta": len(target_meta_records),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build T0 DuckDB snapshot from legi_raw.sqlite")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--pilot", action="store_true", help="Build 3-code pilot snapshot")
    mode.add_argument("--all", action="store_true", help="Build full 76-code snapshot")
    parser.add_argument("--sqlite", type=Path, default=Path("data/legi_raw.sqlite"))
    parser.add_argument("--meta", type=Path, default=Path("data/raw/snapshot_meta.json"))
    parser.add_argument("--out", type=Path, default=Path("data/snapshot.duckdb"))
    args = parser.parse_args()

    stats = build_snapshot(
        sqlite_path=args.sqlite,
        meta_path=args.meta,
        out_path=args.out,
        pilot=args.pilot,
    )
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
