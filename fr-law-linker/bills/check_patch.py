"""Article-level legislative patch simulator and L1/L2/L3 static CI linter (Phase A4 / F5)."""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time
from typing import Any
import unicodedata

import duckdb

from bills.schema import (
    InsertArticle,
    ParsedBillPatch,
    RepealArticle,
    ReplaceArticle,
    UnparsedClause,
)
from etl.normalize import NormLevel, normalize_article_num

LEGIFRANCE_ART_URL = "https://www.legifrance.gouv.fr/codes/article_lc/{}"
DEFAULT_PARSED_PATH = Path("results/bills/parsed_patch.json")
DEFAULT_DUCKDB_PATH = Path("data/snapshot.duckdb")
DEFAULT_REPORT_JSON = Path("results/bills/lint_report.json")
DEFAULT_SUMMARY_MD = Path("results/bills/lint_summary.md")
DEFAULT_PATCH_DL = Path("bills/patch_ci.dl")
DEFAULT_AUDIT_DL = Path("datalog/audit.dl")
DEFAULT_BASELINE_META = Path("results/datalog/run_meta.json")

_CTRL_RE = re.compile(r"[\t\r\n]+")
_ART_HEAD_STRIP_RE = re.compile(
    r"^\s*Art\.?\s+(?:L\.?\s*O\.?|R\.?\s*\*|D\.?\s*\*|[LRDA])\.?\s*[0-9A-Za-z-]+(?:\s+(?:bis|ter|quater|quinquies|sexies|septies|octies|nonies|decies))?\s*\.?\s*[–-]?\s*"
)
_DST_TITRE_ART_RE = re.compile(r"-\s*art\.?\s*([^(\n]+?)(?:\s*\([^)]*\))?$", re.IGNORECASE)

_PREFIX = r"(?:L\.?\s*O\.?|R\.?\s*\*|D\.?\s*\*|[LRDA])\.?\s*"
_LATIN = r"(?:bis|ter|quater|quinquies|sexies|septies|octies|nonies|decies)"
_ART_NUM_PAT = rf"(?:{_PREFIX}[0-9A-Za-z-]+(?:\s+{_LATIN})?|\d+(?:-\d+)*(?:\s+{_LATIN})?)"
_L2_CITE_RE = re.compile(
    rf"(?P<prefix_ctx>(?:\b(?:au|du|de\s+l[’']|à\s+l[’']|l[’']|aux?)\s+)?(?:même\s+)?)?"
    rf"\barticles?\s+(?P<num>{_ART_NUM_PAT})",
    re.IGNORECASE,
)
_EXTERNAL_ACT_RE = re.compile(
    r"^\s*(?:de\s+la\s+directive|du\s+règlement|du\s+reglement|du\s+traité|du\s+traite|"
    r"de\s+la\s+loi|du\s+décret|du\s+decret|de\s+l[’']ordonnance|de\s+la\s+convention)\b",
    re.IGNORECASE,
)
_SELF_CODE_RE = re.compile(r"^\s*du\s+(?:présent|même|dudit)\s+code\b", re.IGNORECASE)
_CODE_QUAL_RE = re.compile(r"^\s*(?:du|de)\s+(?P<phrase>code\s+[^,.;:\n)]+)", re.IGNORECASE)


def _clean_tsv(val: object) -> str:
    if val is None:
        return ""
    return _CTRL_RE.sub(" ", str(val)).strip()


def _art_url(legi_id: str) -> str:
    if re.match(r"^(?:LEGI|JORF)ARTI\d{12}$", legi_id):
        return LEGIFRANCE_ART_URL.format(legi_id)
    return ""


def _norm_code_key(raw: str) -> str:
    s = unicodedata.normalize("NFKD", raw)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = s.replace("’", "'").replace("`", "'")
    s = re.sub(r"\s+", " ", s).strip().rstrip(".").lower()
    return s


def _make_excerpt(text: str | None, needle: str = "", radius: int = 120) -> str:
    if not text:
        return "[NO TEXT AVAILABLE]"
    flat = re.sub(r"\s+", " ", text).strip()
    if needle:
        idx = flat.lower().find(needle.lower())
        if idx == -1 and " " in needle:
            # Also try compact needle without spaces (e.g. L. 1111-24 vs L.1111-24 or 1111-24)
            tail = needle.split()[-1]
            idx = flat.lower().find(tail.lower())
        if idx != -1:
            lo = max(0, idx - radius)
            hi = min(len(flat), idx + len(needle) + radius)
            out = flat[lo:hi]
            if lo > 0:
                out = "..." + out
            if hi < len(flat):
                out = out + "..."
            return out
    return (flat[: 2 * radius] + "...") if len(flat) > 2 * radius else flat


def _write_tsv(path: Path, rows: list[tuple[str, ...]]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write("\t".join(row) + "\n")


def _read_tsv(path: Path) -> list[list[str]]:
    if not path.exists():
        return []
    rows: list[list[str]] = []
    with path.open("r", encoding="utf-8", newline="") as fh:
        for line in fh:
            stripped = line.rstrip("\r\n")
            if stripped:
                rows.append(stripped.split("\t"))
    return rows


class CodeRegistry:
    """Lookup registry for all French codes and the Constitution in snapshot.duckdb."""

    def __init__(self, conn: duckdb.DuckDBPyConnection) -> None:
        self.by_key: dict[str, tuple[str, str, str]] = {}
        self.by_cid: dict[str, tuple[str, str]] = {}
        rows = conn.execute("SELECT code_cid, parent_code_cid, titre FROM codes").fetchall()
        for cid, pcid, titre in rows:
            self.by_cid[cid] = (pcid, titre)
            key = _norm_code_key(titre)
            self.by_key[key] = (cid, pcid, titre)
        # Longest titles first for matching trailing prose like "code de la sante publique justifient..."
        self.sorted_keys = sorted(self.by_key.keys(), key=len, reverse=True)

    def resolve_exact(self, raw_code: str | None) -> tuple[str, str, str] | None:
        if not raw_code:
            return None
        key = _norm_code_key(raw_code)
        if key in self.by_key:
            return self.by_key[key]
        # Allow minor article omissions like "code de consommation"
        alt = re.sub(r"^code de consommation$", "code de la consommation", key)
        return self.by_key.get(alt)

    def resolve_phrase_prefix(self, raw_phrase: str) -> tuple[str, str, str] | None:
        key = _norm_code_key(raw_phrase)
        for cand in self.sorted_keys:
            if key == cand or key.startswith(cand + " "):
                return self.by_key[cand]
        return None

    def title_for_cid(self, cid: str) -> str:
        if cid in self.by_cid:
            return self.by_cid[cid][1]
        return cid


def _lookup_active(
    conn: duckdb.DuckDBPyConnection,
    parent_code_cid: str,
    norm_level: str,
    canon_num: str,
) -> list[tuple[str, str, str, str]]:
    return conn.execute(
        """
        SELECT legi_id, code_cid, etat, contenu_text
        FROM articles
        WHERE parent_code_cid = ? AND norm_level = ? AND canon_num = ?
        ORDER BY legi_id
        """,
        [parent_code_cid, norm_level, canon_num],
    ).fetchall()


def _lookup_known(
    conn: duckdb.DuckDBPyConnection,
    parent_code_cid: str,
    norm_level: str,
    canon_num: str,
) -> list[tuple[str, str, str]]:
    return conn.execute(
        """
        SELECT legi_id, code_cid, etat
        FROM target_article_meta
        WHERE parent_code_cid = ? AND norm_level = ? AND canon_num = ?
        ORDER BY legi_id
        """,
        [parent_code_cid, norm_level, canon_num],
    ).fetchall()


def _extract_l2_citations(
    op_id: str,
    new_label: str,
    body_raw: str,
    enclosing_pcid: str,
    registry: CodeRegistry,
) -> tuple[list[tuple[str, str, str, str, str, str]], list[dict[str, str]]]:
    """Extract internal code citations (for Soufflé) and external non-code citations."""
    body = _ART_HEAD_STRIP_RE.sub("", body_raw, count=1)
    internal: list[tuple[str, str, str, str, str, str]] = []
    external_or_unresolved: list[dict[str, str]] = []
    seen_external_nums: set[str] = set()
    seen_internal_keys: set[tuple[str, str, str]] = set()

    for m in _L2_CITE_RE.finditer(body):
        raw_num = m.group("num").strip()
        nn = normalize_article_num(raw_num)
        prefix_ctx = (m.group("prefix_ctx") or "").lower()
        tail = body[m.end() : m.end() + 120]

        if _EXTERNAL_ACT_RE.match(tail):
            seen_external_nums.add(nn.canon_num)
            external_or_unresolved.append(
                {
                    "op_id": op_id,
                    "source_article": new_label,
                    "raw_match": body[m.start() : m.end() + 35].strip(),
                    "classification": "EXTERNAL_NON_CODE",
                }
            )
            continue

        target_pcid: str | None = None
        if _SELF_CODE_RE.match(tail):
            target_pcid = enclosing_pcid
        elif m_code := _CODE_QUAL_RE.match(tail):
            resolved_code = registry.resolve_phrase_prefix(m_code.group("phrase"))
            if resolved_code is not None:
                target_pcid = resolved_code[1]
            else:
                external_or_unresolved.append(
                    {
                        "op_id": op_id,
                        "source_article": new_label,
                        "raw_match": body[m.start() : m.end() + 45].strip(),
                        "classification": "UNKNOWN_CODE_TITLE",
                    }
                )
                continue
        elif "même" in prefix_ctx and nn.canon_num in seen_external_nums:
            external_or_unresolved.append(
                {
                    "op_id": op_id,
                    "source_article": new_label,
                    "raw_match": m.group(0).strip(),
                    "classification": "EXTERNAL_NON_CODE_ANAPHORA",
                }
            )
            continue
        elif nn.norm_level != NormLevel.UNPREFIXED:
            target_pcid = enclosing_pcid
        else:
            external_or_unresolved.append(
                {
                    "op_id": op_id,
                    "source_article": new_label,
                    "raw_match": m.group(0).strip(),
                    "classification": "UNQUALIFIED_UNPREFIXED",
                }
            )
            continue

        key = (target_pcid, nn.norm_level.value, nn.canon_num)
        if key not in seen_internal_keys:
            seen_internal_keys.add(key)
            internal.append(
                (
                    op_id,
                    new_label,
                    target_pcid,
                    nn.norm_level.value,
                    nn.canon_num,
                    _clean_tsv(m.group(0)),
                )
            )

    return internal, external_or_unresolved


def run_patch_ci(
    patch: ParsedBillPatch,
    duckdb_path: Path = DEFAULT_DUCKDB_PATH,
    *,
    patch_dl_path: Path = DEFAULT_PATCH_DL,
    audit_dl_path: Path = DEFAULT_AUDIT_DL,
    baseline_meta_path: Path = DEFAULT_BASELINE_META,
) -> dict[str, Any]:
    """Run L1 target checks and Soufflé L2/L3 static CI on a parsed legislative bill patch."""
    conn = duckdb.connect(str(duckdb_path), read_only=True)
    registry = CodeRegistry(conn)

    # --- Step 1: L1 Target Existence Checks ---
    l1_results: list[dict[str, Any]] = []
    repealed_rows: list[tuple[str, str, str, str, str, str]] = []
    repealed_meta_by_id: dict[str, dict[str, str]] = {}
    repealed_id_set: set[str] = set()
    synthetic_inserted: list[tuple[str, str, str, str, str, str]] = []
    inserted_citations: list[tuple[str, str, str, str, str, str]] = []
    external_non_code: list[dict[str, str]] = []

    for op in patch.operations:
        if isinstance(op, UnparsedClause):
            continue

        resolved_code = registry.resolve_exact(op.target_code_raw)
        if resolved_code is None:
            l1_results.append(
                {
                    "op_id": op.op_id,
                    "op_type": op.op_type,
                    "clause_ref": op.clause_ref,
                    "target_code_raw": op.target_code_raw,
                    "status": "CODE_NOT_FOUND",
                }
            )
            continue

        code_cid, parent_cid, code_titre = resolved_code

        if isinstance(op, (RepealArticle, ReplaceArticle)):
            active_hits = _lookup_active(conn, parent_cid, op.norm_level, op.canon_num)
            if active_hits:
                primary_id, primary_cid, _, primary_text = active_hits[0]
                l1_results.append(
                    {
                        "op_id": op.op_id,
                        "op_type": op.op_type,
                        "clause_ref": op.clause_ref,
                        "code": code_titre,
                        "code_cid": primary_cid,
                        "article": f"{op.norm_level} {op.canon_num}".strip(),
                        "status": "OK_ACTIVE",
                        "legi_id": primary_id,
                        "url": _art_url(primary_id),
                        "active_match_count": len(active_hits),
                    }
                )
                if isinstance(op, RepealArticle):
                    for lid, cid, _, text in active_hits:
                        repealed_id_set.add(lid)
                        repealed_rows.append((op.op_id, lid, cid, parent_cid, op.norm_level, op.canon_num))
                        repealed_meta_by_id[lid] = {
                            "code_titre": registry.title_for_cid(cid),
                            "excerpt": _make_excerpt(text),
                        }
                else:
                    # Extract L2 citations inside ReplaceArticle
                    ins_cites, ext_cites = _extract_l2_citations(
                        op.op_id,
                        f"{code_titre} {op.norm_level}. {op.canon_num}",
                        op.quoted_text,
                        parent_cid,
                        registry,
                    )
                    inserted_citations.extend(ins_cites)
                    external_non_code.extend(ext_cites)
            else:
                known_hits = _lookup_known(conn, parent_cid, op.norm_level, op.canon_num)
                if known_hits:
                    lid, cid, etat = known_hits[0]
                    l1_results.append(
                        {
                            "op_id": op.op_id,
                            "op_type": op.op_type,
                            "clause_ref": op.clause_ref,
                            "code": code_titre,
                            "article": f"{op.norm_level} {op.canon_num}".strip(),
                            "status": "ALREADY_ABROGATED",
                            "legi_id": lid,
                            "url": _art_url(lid),
                            "etat": etat,
                        }
                    )
                else:
                    l1_results.append(
                        {
                            "op_id": op.op_id,
                            "op_type": op.op_type,
                            "clause_ref": op.clause_ref,
                            "code": code_titre,
                            "article": f"{op.norm_level} {op.canon_num}".strip(),
                            "status": "TARGET_NOT_FOUND",
                        }
                    )

        elif isinstance(op, InsertArticle):
            anchor_hits = _lookup_active(conn, parent_cid, op.after_norm_level, op.after_canon_num)
            new_hits = _lookup_active(conn, parent_cid, op.new_norm_level, op.new_canon_num)
            anchor_status = "ANCHOR_OK_ACTIVE" if anchor_hits else "ANCHOR_NOT_FOUND"
            new_status = "COLLISION_ALREADY_ACTIVE" if new_hits else "NEW_ID_AVAILABLE"

            entry: dict[str, Any] = {
                "op_id": op.op_id,
                "op_type": op.op_type,
                "clause_ref": op.clause_ref,
                "code": code_titre,
                "after_article": op.after_article_raw,
                "anchor_status": anchor_status,
                "new_article": op.new_article_raw,
                "new_id_status": new_status,
                "status": f"{anchor_status}|{new_status}",
            }
            if anchor_hits:
                entry["anchor_legi_id"] = anchor_hits[0][0]
                entry["anchor_url"] = _art_url(anchor_hits[0][0])
            else:
                # Non-mutating diagnostic hint if stray punctuation (like "L. 624-,6") hides an existing article
                cleaned_raw = re.sub(r"[^0-9A-Za-zÀ-ÿ\s.*-]", "", op.after_article_raw)
                cleaned_nn = normalize_article_num(cleaned_raw)
                hint_hits = _lookup_active(conn, parent_cid, cleaned_nn.norm_level.value, cleaned_nn.canon_num)
                if hint_hits:
                    entry["diagnostic_hint"] = (
                        f"Possible drafting typo in bill text '{op.after_article_raw}': "
                        f"normalized '{cleaned_nn.norm_level.value} {cleaned_nn.canon_num}' exists as "
                        f"{hint_hits[0][0]} ({_art_url(hint_hits[0][0])})"
                    )
            if new_hits:
                entry["collision_legi_id"] = new_hits[0][0]
                entry["collision_url"] = _art_url(new_hits[0][0])
            l1_results.append(entry)

            syn_id = f"PATCH_INS_{op.op_id}"
            synthetic_inserted.append(
                (syn_id, code_cid, parent_cid, op.new_norm_level, op.new_canon_num, "VIGUEUR")
            )
            ins_cites, ext_cites = _extract_l2_citations(
                op.op_id,
                f"{code_titre} {op.new_norm_level}. {op.new_canon_num}",
                op.quoted_text,
                parent_cid,
                registry,
            )
            inserted_citations.extend(ins_cites)
            external_non_code.extend(ext_cites)

    # --- Step 2: Export temporary facts and run Soufflé L2/L3 ---
    all_articles = conn.execute(
        "SELECT legi_id, code_cid, parent_code_cid, norm_level, canon_num, etat FROM articles"
    ).fetchall()
    all_known_meta = conn.execute(
        "SELECT legi_id, code_cid, parent_code_cid, norm_level, canon_num, etat FROM target_article_meta"
    ).fetchall()

    known_info_by_id: dict[str, tuple[str, str, str, str, str]] = {}
    patched_active_rows: list[tuple[str, str, str, str, str, str]] = []
    for lid, cid, pcid, lvl, num, etat in all_articles:
        clid = _clean_tsv(lid)
        ccid = _clean_tsv(cid)
        cpcid = _clean_tsv(pcid)
        clvl = _clean_tsv(lvl)
        cnum = _clean_tsv(num)
        cetat = _clean_tsv(etat)
        known_info_by_id[clid] = (ccid, cpcid, clvl, cnum, cetat)
        if clid not in repealed_id_set:
            patched_active_rows.append((clid, ccid, cpcid, clvl, cnum, cetat))
    patched_active_rows.extend(synthetic_inserted)

    patched_known_map: dict[str, tuple[str, str, str, str, str, str]] = {}
    for row in patched_active_rows:
        patched_known_map[row[0]] = row
    # Keep repealed articles in patched_known_article with etat = ABROGE
    for lid, cid, pcid, lvl, num, _etat in all_articles:
        clid = _clean_tsv(lid)
        if clid in repealed_id_set:
            patched_known_map[clid] = (
                clid,
                _clean_tsv(cid),
                _clean_tsv(pcid),
                _clean_tsv(lvl),
                _clean_tsv(num),
                "ABROGE",
            )
    for lid, cid, pcid, lvl, num, etat in all_known_meta:
        clid = _clean_tsv(lid)
        ccid = _clean_tsv(cid)
        cpcid = _clean_tsv(pcid)
        clvl = _clean_tsv(lvl)
        cnum = _clean_tsv(num)
        cetat = _clean_tsv(etat)
        if clid not in known_info_by_id:
            known_info_by_id[clid] = (ccid, cpcid, clvl, cnum, cetat)
        if clid not in patched_known_map:
            patched_known_map[clid] = (clid, ccid, cpcid, clvl, cnum, cetat)

    # Resolve all XML citation links to (parent_code_cid, norm_level, canon_num) for alias-aware L3
    # Pre-build parsed dst_titre cache so we never re-parse identical dst_titre strings repeatedly
    parsed_titre_cache: dict[str, tuple[str, str]] = {}
    citation_resolved_rows: list[tuple[str, str, str, str, str, str, str]] = []
    xml_rows = conn.execute(
        """
        SELECT src_id, dst_id, dst_cid, in_table, dst_titre
        FROM xml_links
        WHERE sens = 'source' AND typelien = 'CITATION'
        """
    ).fetchall()
    for src_id, dst_id, dst_cid, in_table, dst_titre in xml_rows:
        csrc = _clean_tsv(src_id)
        cdst = _clean_tsv(dst_id)
        cdst_cid = _clean_tsv(dst_cid)
        cdst_titre = _clean_tsv(dst_titre)
        cin_tbl = "true" if in_table else "false"

        info = known_info_by_id.get(cdst)
        if info is not None:
            _, d_pcid, d_lvl, d_num, _ = info
        else:
            d_pcid = registry.by_cid[cdst_cid][0] if cdst_cid in registry.by_cid else ""
            cached = parsed_titre_cache.get(cdst_titre)
            if cached is None:
                m_art = _DST_TITRE_ART_RE.search(cdst_titre)
                if m_art:
                    nn = normalize_article_num(m_art.group(1).strip())
                    cached = (nn.norm_level.value, nn.canon_num)
                else:
                    cached = ("", "")
                parsed_titre_cache[cdst_titre] = cached
            d_lvl, d_num = cached

        citation_resolved_rows.append((csrc, cdst, d_pcid, d_lvl, d_num, cin_tbl, cdst_titre))

    with tempfile.TemporaryDirectory(prefix="fr_law_patch_ci_") as tmp:
        tmp_path = Path(tmp)
        facts_dir = tmp_path / "facts"
        out_dir = tmp_path / "out"
        facts_dir.mkdir(parents=True, exist_ok=True)
        out_dir.mkdir(parents=True, exist_ok=True)

        _write_tsv(facts_dir / "patched_active_article.facts", patched_active_rows)
        _write_tsv(facts_dir / "patched_known_article.facts", list(patched_known_map.values()))
        _write_tsv(facts_dir / "citation_resolved.facts", citation_resolved_rows)
        _write_tsv(facts_dir / "repealed_target.facts", repealed_rows)
        _write_tsv(facts_dir / "inserted_citation.facts", inserted_citations)

        t0 = time.perf_counter()
        subprocess.run(
            ["souffle", "-F", str(facts_dir), "-D", str(out_dir), str(patch_dl_path)],
            check=True,
        )
        souffle_ci_sec = round(time.perf_counter() - t0, 4)

        l2_raw = _read_tsv(out_dir / "l2_citation_result.csv")
        l3_raw = _read_tsv(out_dir / "l3_impact.csv")

        # Optional baseline Soufflé audit delta check (temp copy of baseline facts minus repealed articles)
        souffle_audit_delta: dict[str, Any] = {}
        baseline_facts_dir = Path("datalog/facts")
        if (
            audit_dl_path.exists()
            and baseline_facts_dir.exists()
            and (baseline_facts_dir / "active_article.facts").exists()
        ):
            audit_facts = tmp_path / "audit_facts"
            audit_out = tmp_path / "audit_out"
            audit_facts.mkdir(parents=True, exist_ok=True)
            audit_out.mkdir(parents=True, exist_ok=True)
            for fname in [
                "code_family.facts",
                "external_entity.facts",
                "citation_link.facts",
                "blame_edge.facts",
            ]:
                src_f = baseline_facts_dir / fname
                if src_f.exists():
                    shutil.copy2(src_f, audit_facts / fname)

            with (baseline_facts_dir / "active_article.facts").open("r", encoding="utf-8") as src_f, (
                audit_facts / "active_article.facts"
            ).open("w", encoding="utf-8") as dst_f:
                for line in src_f:
                    lid = line.split("\t", 1)[0]
                    if lid not in repealed_id_set:
                        dst_f.write(line)
                for row in synthetic_inserted:
                    dst_f.write(f"{row[0]}\t{row[1]}\t{row[2]}\t{row[3]}\t{row[4]}\t{row[5]}\tfalse\n")

            with (baseline_facts_dir / "known_article.facts").open("r", encoding="utf-8") as src_f, (
                audit_facts / "known_article.facts"
            ).open("w", encoding="utf-8") as dst_f:
                for line in src_f:
                    parts = line.rstrip("\n").split("\t")
                    if parts[0] in repealed_id_set and len(parts) >= 6:
                        parts[5] = "ABROGE"
                        dst_f.write("\t".join(parts) + "\n")
                    else:
                        dst_f.write(line)
                for row in synthetic_inserted:
                    dst_f.write("\t".join(row) + "\n")

            t1 = time.perf_counter()
            subprocess.run(
                ["souffle", "-F", str(audit_facts), "-D", str(audit_out), str(audit_dl_path)],
                check=True,
            )
            audit_dt = round(time.perf_counter() - t1, 4)
            baseline_counts = (
                json.loads(baseline_meta_path.read_text(encoding="utf-8")).get("counts", {})
                if baseline_meta_path.exists()
                else {}
            )
            patched_counts = {
                name: sum(1 for _ in (audit_out / f"{name}.csv").open("r", encoding="utf-8"))
                for name in ["internal_dangling", "abrogated_targets", "hierarchy_debt", "external_missing"]
                if (audit_out / f"{name}.csv").exists()
            }
            souffle_audit_delta = {
                "souffle_full_audit_runtime_sec": audit_dt,
                "baseline_counts": {k: baseline_counts.get(k) for k in patched_counts},
                "patched_counts": patched_counts,
                "deltas": {
                    k: patched_counts[k] - int(baseline_counts[k])
                    for k in patched_counts
                    if k in baseline_counts
                },
            }

    # --- Step 3: Enrich L2 & L3 with Snapshot Provenance & Verbatim Excerpts ---
    l2_items: list[dict[str, Any]] = []
    for row in sorted(l2_raw):
        op_id, new_label, target_pcid, lvl, num, raw_match, status, resolved_lid = (row + [""] * 8)[:8]
        l2_items.append(
            {
                "op_id": op_id,
                "source_article": new_label,
                "target_code": registry.title_for_cid(target_pcid),
                "target_parent_cid": target_pcid,
                "target_article": f"{lvl} {num}".strip(),
                "raw_match": raw_match,
                "status": status,
                "resolved_legi_id": resolved_lid or None,
                "resolved_url": _art_url(resolved_lid) or None,
            }
        )

    # Fetch citing article texts in one batch query for rich excerpts
    citing_ids = sorted({row[6] for row in l3_raw if len(row) >= 7})
    citing_text_map: dict[str, str] = {}
    if citing_ids:
        placeholders = ",".join(["?"] * len(citing_ids))
        for lid, txt in conn.execute(
            f"SELECT legi_id, contenu_text FROM articles WHERE legi_id IN ({placeholders})",
            citing_ids,
        ).fetchall():
            citing_text_map[lid] = txt or ""

    # Collect raw texts of all UnparsedClauses to annotate whether citing articles already appear in the bill
    unparsed_blobs = [
        op.raw_clause for op in patch.operations if isinstance(op, UnparsedClause)
    ]

    l3_items: list[dict[str, Any]] = []
    # Keep dst_titre lookup via (src_id, xml_dst_id)
    dst_titre_map = {(r[0], r[1]): r[6] for r in citation_resolved_rows if r[0] in citing_text_map}
    for row in sorted(l3_raw, key=lambda r: (r[0], r[2], r[7], r[8], r[9], r[6])):
        (
            op_id,
            match_mode,
            rep_id,
            rep_cid,
            rep_lvl,
            rep_num,
            src_id,
            src_cid,
            src_lvl,
            src_num,
            xml_dst_id,
            in_table_str,
            debt_str,
        ) = row[:13]

        rep_meta = repealed_meta_by_id.get(rep_id, {"code_titre": registry.title_for_cid(rep_cid), "excerpt": "[EXCERPT UNAVAILABLE]"})
        src_code_title = registry.title_for_cid(src_cid)
        needle = f"{rep_lvl}. {rep_num}" if rep_lvl not in ("UNPREFIXED", "ANNEXE") else rep_num
        src_excerpt = _make_excerpt(citing_text_map.get(src_id), needle=needle)
        src_art_label = f"{src_lvl}. {src_num}" if src_lvl not in ("UNPREFIXED", "ANNEXE") else src_num
        if src_lvl not in ("UNPREFIXED", "ANNEXE"):
            lvl_pat = re.escape(src_lvl).replace(r"\*", r"\s*\*")
            unparsed_pat = re.compile(rf"\b{lvl_pat}\.?\s*{re.escape(src_num)}\b")
        else:
            unparsed_pat = re.compile(rf"\barticle\s+{re.escape(src_num)}\b", re.IGNORECASE)
        mentioned_unparsed = any(unparsed_pat.search(blob) for blob in unparsed_blobs)

        l3_items.append(
            {
                "op_id": op_id,
                "match_mode": match_mode,
                "repealed_legi_id": rep_id,
                "repealed_url": _art_url(rep_id),
                "repealed_code": rep_meta["code_titre"],
                "repealed_article": needle,
                "repealed_article_excerpt": rep_meta["excerpt"],
                "citing_legi_id": src_id,
                "citing_url": _art_url(src_id),
                "citing_code": src_code_title,
                "citing_code_cid": src_cid,
                "citing_article": src_art_label,
                "citing_norm_level": src_lvl,
                "in_table": in_table_str == "true",
                "creates_hierarchy_debt": debt_str == "true",
                "xml_dst_id": xml_dst_id,
                "xml_dst_url": _art_url(xml_dst_id),
                "xml_dst_titre": dst_titre_map.get((src_id, xml_dst_id), ""),
                "citing_article_excerpt": src_excerpt,
                "mentioned_in_bill_unparsed": mentioned_unparsed,
            }
        )

    conn.close()

    unparsed_disclosures = [
        {
            "op_id": op.op_id,
            "bill_article": op.bill_article,
            "clause_ref": op.clause_ref,
            "target_code_raw": op.target_code_raw,
            "reason": op.reason,
            "raw_clause_preview": op.raw_clause.splitlines()[0][:200],
        }
        for op in patch.operations
        if isinstance(op, UnparsedClause)
    ]

    l2_status_counts = Counter(item["status"] for item in l2_items)
    l3_by_code = Counter(item["citing_code"] for item in l3_items)
    l3_by_repealed = Counter(f"{item['repealed_code']} {item['repealed_article']}" for item in l3_items)

    return {
        "bill_id": patch.bill_id,
        "source_url": patch.source_url,
        "html_sha256": patch.html_sha256,
        "selected_bill_articles": patch.selected_bill_articles,
        "souffle_ci_runtime_sec": souffle_ci_sec,
        "patch_summary": patch.summary_counts,
        "l1_target_existence": {
            "total_checked": len(l1_results),
            "status_counts": dict(Counter(r["status"] for r in l1_results)),
            "items": l1_results,
        },
        "l2_inserted_citation_validity": {
            "total_internal_citations": len(l2_items),
            "status_counts": dict(sorted(l2_status_counts.items())),
            "items": l2_items,
            "external_or_unparsed_citations": external_non_code,
        },
        "l3_repeal_impact_77_texts": {
            "total_impacted_articles": len(l3_items),
            "impacted_codes_count": len(l3_by_code),
            "hierarchy_debt_new_count": sum(1 for i in l3_items if i["creates_hierarchy_debt"]),
            "mentioned_in_bill_unparsed_count": sum(1 for i in l3_items if i["mentioned_in_bill_unparsed"]),
            "by_repealed_article": dict(sorted(l3_by_repealed.items())),
            "by_citing_code": dict(sorted(l3_by_code.items())),
            "items": l3_items,
        },
        "souffle_audit_delta": souffle_audit_delta,
        "unparsed_clause_disclosure": {
            "count": len(unparsed_disclosures),
            "by_reason": patch.summary_counts.get("unparsed_by_reason", {}),
            "items": unparsed_disclosures,
        },
    }


def render_summary_markdown(report: dict[str, Any]) -> str:
    """Render concise human-readable legislative CI summary in Markdown."""
    ps = report["patch_summary"]
    l1 = report["l1_target_existence"]
    l2 = report["l2_inserted_citation_validity"]
    l3 = report["l3_repeal_impact_77_texts"]

    lines = [
        f"# Legislative CI Report: {report['bill_id']}",
        "",
        f"- **Source**: {report['source_url']}",
        f"- **HTML SHA-256**: `{report['html_sha256']}`",
        f"- **Selected Bill Articles**: {', '.join(report['selected_bill_articles'])}",
        f"- **Soufflé CI Runtime**: `{report['souffle_ci_runtime_sec']}s`",
        "",
        "## Coverage & Honest Disclosure (`UnparsedClause`)",
        f"- Total clauses/operations inspected: **{ps['total_operations']}**",
        f"- Whole-article operations parsed: **{ps['parsed_whole_article_operations']}** ({ps['whole_article_coverage_pct']}%)"
        f" — `RepealArticle={ps['RepealArticle']}`, `InsertArticle={ps['InsertArticle']}`, `ReplaceArticle={ps['ReplaceArticle']}`",
        f"- Disclosed `UnparsedClause`: **{ps['UnparsedClause']}** (`{json.dumps(ps['unparsed_by_reason'])}`)",
        "",
        "## L1 Target Existence",
        f"- Checked: **{l1['total_checked']}** (`{json.dumps(l1['status_counts'])}`)",
        "",
    ]
    for item in l1["items"]:
        if item.get("diagnostic_hint"):
            lines.append(f"- **WARNING ({item['op_id']} / {item['clause_ref']})**: {item['diagnostic_hint']}")

    lines.extend(
        [
            "",
            "## L2 Inserted / Replaced Article Citation Validity",
            f"- Internal code citations checked via Soufflé: **{l2['total_internal_citations']}** (`{json.dumps(l2['status_counts'])}`)",
            f"- External / non-code citations segregated: **{len(l2['external_or_unparsed_citations'])}**",
            "",
            "## L3 Full 77-Text Repeal Impact",
            f"- Active citing articles impacted: **{l3['total_impacted_articles']}** across **{l3['impacted_codes_count']}** texts",
            f"- Newly created regulatory-to-statute hierarchy debt rows: **{l3['hierarchy_debt_new_count']}**",
            f"- Already mentioned in same bill's unparsed clauses: **{l3['mentioned_in_bill_unparsed_count']}**",
            "",
        ]
    )
    for k, v in l3["by_repealed_article"].items():
        lines.append(f"- `{k}`: {v} citing articles")

    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Phase A4 Soufflé patch CI linter")
    parser.add_argument("--parsed", type=Path, default=DEFAULT_PARSED_PATH)
    parser.add_argument("--duckdb", type=Path, default=DEFAULT_DUCKDB_PATH)
    parser.add_argument("--out-json", type=Path, default=DEFAULT_REPORT_JSON)
    parser.add_argument("--out-md", type=Path, default=DEFAULT_SUMMARY_MD)
    args = parser.parse_args()

    patch = ParsedBillPatch.model_validate_json(args.parsed.read_text(encoding="utf-8"))
    report = run_patch_ci(patch, args.duckdb)

    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    args.out_md.write_text(render_summary_markdown(report), encoding="utf-8")

    print(f"Wrote {args.out_json} and {args.out_md}")
    print(f"Soufflé CI runtime: {report['souffle_ci_runtime_sec']}s")
    print("L1:", report["l1_target_existence"]["status_counts"])
    print("L2:", report["l2_inserted_citation_validity"]["status_counts"])
    print(
        "L3:",
        report["l3_repeal_impact_77_texts"]["total_impacted_articles"],
        "impacted articles across",
        report["l3_repeal_impact_77_texts"]["impacted_codes_count"],
        "codes",
    )


if __name__ == "__main__":
    main()
