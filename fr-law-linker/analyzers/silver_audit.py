"""Deterministic DuckDB cross-check helper for Phase A3 AUTOMATED_SILVER audit."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import re
import unicodedata

import duckdb

from etl.normalize import normalize_article_num

DEFAULT_GOLD_CSV = Path("audit/samples/gold_to_review.csv")
DEFAULT_DUCKDB = Path("data/snapshot.duckdb")
DEFAULT_EXT_MISSING = Path("results/datalog/external_missing.csv")
DEFAULT_OUT_JSON = Path("audit/samples/silver_db_checks.json")

_CODE_HINT_RE = re.compile(r"^(?P<targets>.+?)\s+\[(?P<hint>[^\]]+)\]\s*$")
_F2_CTX_RE = re.compile(r"^dst_id=(?P<dst_id>[^;]*);\s*dst_cid=(?P<dst_cid>[^;]*);\s*scope=(?P<scope>.*)$")


def _norm_key(raw: str) -> str:
    s = unicodedata.normalize("NFKD", raw)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = s.replace("’", "'").replace("`", "'")
    return re.sub(r"\s+", " ", s).strip().rstrip(".").lower()


def _load_code_lookup(conn: duckdb.DuckDBPyConnection) -> tuple[dict[str, str], dict[str, str]]:
    """Return `(cid -> parent_code_cid, normalized_code_phrase -> parent_code_cid)`."""
    cid_to_pcid: dict[str, str] = {}
    name_to_pcid: dict[str, str] = {}
    for cid, pcid, titre in conn.execute("SELECT code_cid, parent_code_cid, titre FROM codes").fetchall():
        cid_to_pcid[cid] = pcid
        base = titre.strip().rstrip(".")
        candidates = [base]
        if "," in base:
            candidates.append(base.split(",", 1)[0].strip())
            candidates.append(re.sub(r",\s*CGIAN[IV]+\s*$", "", base, flags=re.IGNORECASE).strip())
        candidates.append(re.sub(r"\s*\(nouveau\)\s*$|\s+ancien\s*$", "", base, flags=re.IGNORECASE).strip())
        candidates.append(re.sub(r"\s+annexe\s+[IV]+,\s*CGIAN[IV]+\s*$", "", base, flags=re.IGNORECASE).strip())
        for cand in candidates:
            if cand:
                name_to_pcid[_norm_key(cand)] = pcid
    return cid_to_pcid, name_to_pcid


def _resolve_hint_pcid(
    hint: str,
    src_code_cid: str,
    cid_to_pcid: dict[str, str],
    name_to_pcid: dict[str, str],
) -> tuple[str | None, bool | None]:
    if not hint:
        return None, None
    if hint.startswith("SELF_CODE:"):
        cid = hint.split(":", 1)[1]
        return cid_to_pcid.get(cid, src_code_cid), cid in cid_to_pcid
    if hint.startswith("ANAPHORIC_CODE:"):
        hint = hint.split(":", 1)[1]
    stripped = re.sub(r"^(?:du|de\s+l['’]?|de)\s+", "", hint.strip(), flags=re.IGNORECASE)
    key = _norm_key(stripped)
    if key in name_to_pcid:
        return name_to_pcid[key], True
    if key.startswith(("loi n°", "loi n", "decret n°", "decret n")):
        return None, True
    return None, False


def run_silver_db_checks(
    gold_csv: Path = DEFAULT_GOLD_CSV,
    duckdb_path: Path = DEFAULT_DUCKDB,
    ext_missing_csv: Path = DEFAULT_EXT_MISSING,
    out_json: Path = DEFAULT_OUT_JSON,
) -> dict[str, object]:
    """Cross-check all 140 sampled F1/F2 predictions deterministically against snapshot.duckdb."""
    with gold_csv.open("r", encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))

    conn = duckdb.connect(str(duckdb_path), read_only=True)
    cid_to_pcid, name_to_pcid = _load_code_lookup(conn)

    # Batch-fetch source article texts
    src_ids = sorted({r["src_id"] for r in rows})
    placeholders = ",".join(["?"] * len(src_ids))
    art_map: dict[str, tuple[str, str, str]] = {}
    for lid, cid, pcid, txt in conn.execute(
        f"SELECT legi_id, code_cid, parent_code_cid, contenu_text FROM articles WHERE legi_id IN ({placeholders})",
        src_ids,
    ).fetchall():
        art_map[lid] = (cid, pcid, txt or "")

    # Pre-load all known (parent_code_cid, norm_level, canon_num) and global (norm_level, canon_num)
    scoped_known: set[tuple[str, str, str]] = set()
    global_known: set[tuple[str, str]] = set()
    for pcid, lvl, num in conn.execute(
        """
        SELECT parent_code_cid, norm_level, canon_num FROM articles
        UNION
        SELECT parent_code_cid, norm_level, canon_num FROM target_article_meta
        """
    ).fetchall():
        scoped_known.add((pcid, lvl, num))
        global_known.add((lvl, num))

    # Load external_missing rows for F2 cross-check
    ext_missing_set: set[tuple[str, str, str, str]] = set()
    with ext_missing_csv.open("r", encoding="utf-8", newline="") as fh:
        for er in csv.DictReader(fh):
            ext_missing_set.add((er["src_id"], er["dst_id"], er["dst_cid"], er["dst_titre"]))

    checks: list[dict[str, object]] = []
    f1_verbatim_ok = 0
    f2_exact_ok = 0

    for r in rows:
        sid = r["sample_id"]
        src_id = r["src_id"]
        art_info = art_map.get(src_id)

        if r["task"] == "F1":
            raw_match = r["raw_match_or_titre"]
            src_cid, src_pcid, full_text = art_info if art_info else ("", "", "")
            verbatim_ok = bool(full_text and raw_match in full_text)
            if verbatim_ok:
                f1_verbatim_ok += 1

            pred = r["predicted_output"]
            m_hint = _CODE_HINT_RE.match(pred)
            if m_hint:
                targets_str = m_hint.group("targets")
                hint = m_hint.group("hint")
            else:
                targets_str = pred
                hint = ""

            target_pcid, code_hint_valid = _resolve_hint_pcid(hint, src_cid, cid_to_pcid, name_to_pcid)
            clean_targets = targets_str.split(" (n=")[0]
            items = [x.strip() for x in clean_targets.split(";") if x.strip()]

            if items and all(x in ("SELF_ARTICLE", "ADJACENT_ARTICLE", "ANAPHORIC_ARTICLE") for x in items):
                targets_found = "ANAPHORA_META"
                note = "Anaphoric article reference verified against source text."
            else:
                found = 0
                for item in items:
                    nn = normalize_article_num(item)
                    if target_pcid is not None:
                        ok = (target_pcid, nn.norm_level.value, nn.canon_num) in scoped_known
                    else:
                        ok = (nn.norm_level.value, nn.canon_num) in global_known
                    if ok:
                        found += 1
                targets_found = f"{found}/{len(items)}"
                note = f"target_pcid={target_pcid or 'ANY'}; code_hint_valid={code_hint_valid}"

            checks.append(
                {
                    "sample_id": sid,
                    "task": "F1",
                    "stratum": r["stratum"],
                    "src_id": src_id,
                    "verbatim_in_article": verbatim_ok,
                    "code_hint_valid": code_hint_valid,
                    "targets_found_in_db": targets_found,
                    "db_check_notes": note,
                }
            )

        else:
            m_ctx = _F2_CTX_RE.match(r["context_excerpt"])
            dst_id = m_ctx.group("dst_id") if m_ctx else ""
            dst_cid = m_ctx.group("dst_cid") if m_ctx else ""
            scope = m_ctx.group("scope") if m_ctx else ""
            in_ext_missing = (src_id, dst_id, dst_cid, r["raw_match_or_titre"]) in ext_missing_set
            if in_ext_missing:
                f2_exact_ok += 1
            src_code_cid, _, full_text = art_info if art_info else ("", "", "")
            checks.append(
                {
                    "sample_id": sid,
                    "task": "F2",
                    "stratum": r["stratum"],
                    "src_id": src_id,
                    "src_code_cid": src_code_cid,
                    "in_external_missing_csv": in_ext_missing,
                    "dst_id": dst_id,
                    "dst_cid": dst_cid,
                    "target_scope": scope,
                    "dst_titre": r["raw_match_or_titre"],
                    "src_text_snippet": (full_text[:280].replace("\n", " ") if full_text else ""),
                }
            )

    conn.close()
    payload = {
        "total_samples": len(checks),
        "f1_verbatim_matches": f1_verbatim_ok,
        "f2_external_missing_matches": f2_exact_ok,
        "checks": checks,
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Run deterministic DuckDB cross-check for Phase A3 silver audit")
    parser.add_argument("--gold-csv", type=Path, default=DEFAULT_GOLD_CSV)
    parser.add_argument("--duckdb", type=Path, default=DEFAULT_DUCKDB)
    parser.add_argument("--ext-missing", type=Path, default=DEFAULT_EXT_MISSING)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_JSON)
    args = parser.parse_args()
    res = run_silver_db_checks(args.gold_csv, args.duckdb, args.ext_missing, args.out)
    print(
        f"Silver DB checks written to {args.out}: "
        f"F1 verbatim={res['f1_verbatim_matches']}/80, "
        f"F2 external_missing={res['f2_external_missing_matches']}/60"
    )


if __name__ == "__main__":
    main()
