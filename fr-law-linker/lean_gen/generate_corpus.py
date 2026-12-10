"""Generate the importable Lean 4 whole-corpus structural library (`fr-law-corpus/`) from `snapshot.duckdb`."""

from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import json
import math
from pathlib import Path
import re
import unicodedata

import duckdb

from lean_gen.extract_defs import extract_definitions

STRIDE = 10_000_000_000_000  # 10^13
PREFIX_CODE = {
    "LEGIARTI": 0,
    "JORFARTI": 1,
    "LEGITEXT": 2,
    "JORFTEXT": 3,
    "LEGISCTA": 4,
    "JORFSCTA": 5,
    "JORFCONT": 6,
}
_ID_SPLIT_RE = re.compile(r"^([A-Z]+)(\d+)$")


def pack_dila_id(raw_id: str) -> int:
    m = _ID_SPLIT_RE.match(raw_id.strip())
    if m and m.group(1) in PREFIX_CODE:
        return PREFIX_CODE[m.group(1)] * STRIDE + int(m.group(2))
    # Deterministic non-empty fallback for rare non-numeric IDs
    acc = 0
    for ch in raw_id.encode("utf-8"):
        acc = (acc * 131 + ch) % STRIDE
    return 9 * STRIDE + acc


def _lean_escape(s: str) -> str:
    return (
        s.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "")
        .replace("\t", " ")
    )


def _slugify_code(idx: int, titre: str) -> str:
    norm = unicodedata.normalize("NFKD", titre)
    ascii_only = "".join(ch for ch in norm if not unicodedata.combining(ch))
    words = re.findall(r"[A-Za-z0-9]+", ascii_only)
    pascal = "".join(w[0].upper() + w[1:].lower() for w in words)[:44]
    return f"C{idx:02d}_{pascal or 'Text'}"


def _build_subtree_expr(items: list[int], depth: int) -> str:
    if not items:
        return "NatTree.empty"
    if depth == 0 or len(items) == 1:
        return f"(NatTree.leaf {items[0]})"
    return (
        f"(NatTree.node {_build_subtree_expr(items[0::2], depth - 1)} "
        f"{_build_subtree_expr(items[1::2], depth - 1)})"
    )


def _combine_names(names: list[str]) -> str:
    if len(names) == 1:
        return names[0]
    return f"(NatTree.node {_combine_names(names[0::2])} {_combine_names(names[1::2])})"


def emit_nattree_defs(name: str, sorted_ids: list[int], public: bool = False) -> tuple[list[str], dict[int, int], int]:
    """Emit Lean definitions for a balanced `NatTree` (split when > 512 leaves) + Python lookup map."""
    if not sorted_ids:
        vis = "" if public else "private "
        return [f"{vis}def {name} : NatTree := NatTree.empty"], {}, 1

    depth = max(1, math.ceil(math.log2(max(2, len(sorted_ids)))))
    index_map = {val: i for i, val in enumerate(sorted_ids)}

    lines: list[str] = []
    vis = "" if public else "private "

    if len(sorted_ids) <= 512:
        lines.append(f"{vis}def {name} : NatTree := {_build_subtree_expr(sorted_ids, depth)}")
        return lines, index_map, depth

    split_bits = 4 if len(sorted_ids) <= 16384 else 5
    fanout = 1 << split_bits
    sub_depth = max(0, depth - split_bits)
    sub_names: list[str] = []
    for k in range(fanout):
        sub_items = sorted_ids[k::fanout]
        sub_name = f"{name}_sub{k}"
        lines.append(f"private def {sub_name} : NatTree := {_build_subtree_expr(sub_items, sub_depth)}")
        sub_names.append(sub_name)
    lines.append(f"{vis}def {name} : NatTree := {_combine_names(sub_names)}")
    return lines, index_map, depth


def _format_chunks(
    var_prefix: str,
    elem_type: str,
    items: list[str],
    chunk_size: int = 400,
) -> tuple[list[str], list[str]]:
    lines: list[str] = []
    chunk_names: list[str] = []
    if not items:
        return [f"private def {var_prefix}_0 : List {elem_type} := []"], [f"{var_prefix}_0"]
    for i in range(0, len(items), chunk_size):
        cname = f"{var_prefix}_{i // chunk_size}"
        chunk = ", ".join(items[i : i + chunk_size])
        lines.append(f"private def {cname} : List {elem_type} := [{chunk}]")
        chunk_names.append(cname)
    return lines, chunk_names


def generate_corpus(duckdb_path: Path, out_dir: Path) -> dict:
    conn = duckdb.connect(str(duckdb_path), read_only=True)

    codes_rows = conn.execute(
        """
        SELECT code_cid, titre, parent_code_cid
        FROM codes
        ORDER BY code_cid
        """
    ).fetchall()

    # Exact parity with `datalog/export_facts.py`: known_article prefers `articles` on legi_id.
    active_rows = conn.execute(
        "SELECT legi_id, code_cid, parent_code_cid, etat, is_overseas_table FROM articles"
    ).fetchall()
    meta_rows = conn.execute(
        "SELECT legi_id, code_cid, parent_code_cid, etat FROM target_article_meta"
    ).fetchall()

    active_by_code: dict[str, int] = defaultdict(int)
    active_map: dict[str, tuple[str, bool]] = {}
    known_map: dict[str, tuple[str, str]] = {}

    for lid, cid, _pcid, etat, is_overseas in active_rows:
        active_by_code[cid] += 1
        active_map[lid] = (cid, bool(is_overseas))
        known_map[lid] = (cid, etat)

    for lid, cid, _pcid, etat in meta_rows:
        if lid not in known_map:
            known_map[lid] = (cid, etat)

    abrog_ids = {lid for lid, (_cid, etat) in known_map.items() if etat in ("ABROGE", "PERIME")}

    ext_in_legi = {
        r[0]
        for r in conn.execute(
            "SELECT entity_id FROM external_index WHERE source_scope = 'EXTERNAL_IN_LEGI'"
        ).fetchall()
    }

    # Build packed ID maps cleanly and check bijectivity
    packed_cache: dict[str, int] = {}
    rev_check: dict[int, str] = {}

    def pack(raw: str) -> int:
        if raw in packed_cache:
            return packed_cache[raw]
        val = pack_dila_id(raw)
        if val in rev_check and rev_check[val] != raw:
            raise RuntimeError(f"ID packing collision: {raw} vs {rev_check[val]} -> {val}")
        rev_check[val] = raw
        packed_cache[raw] = val
        return val

    for cid, _t, _pcid in codes_rows:
        pack(cid)
    for lid in known_map:
        pack(lid)

    # Extract statutory definitions across all 77 texts
    def_res = extract_definitions(conn)

    # Query all source CITATION links from active articles
    cit_rows = conn.execute(
        """
        SELECT l.src_id, a.code_cid, l.dst_id, COALESCE(l.dst_cid, ''),
               l.in_table, a.is_overseas_table, l.target_scope, COALESCE(l.dst_titre, '')
        FROM xml_links l
        JOIN articles a ON a.legi_id = l.src_id
        WHERE l.typelien = 'CITATION' AND l.sens = 'source'
        ORDER BY a.code_cid, l.src_id, l.dst_id
        """
    ).fetchall()
    conn.close()

    # Known articles grouped by code_cid (plus same-family cross-referenced targets so same-family resolves)
    per_code_known_raw: dict[str, set[str]] = defaultdict(set)
    for lid, (cid, _etat) in known_map.items():
        per_code_known_raw[cid].add(lid)

    same_seen: dict[str, set[tuple]] = defaultdict(set)
    cross_seen: dict[str, set[tuple]] = defaultdict(set)
    abrog_seen: dict[str, set[tuple]] = defaultdict(set)
    ext_miss_seen: dict[str, set[tuple]] = defaultdict(set)
    ext_ok_seen: dict[str, set[tuple]] = defaultdict(set)

    same_refs_raw: dict[str, list[tuple[str, str]]] = defaultdict(list)
    cross_refs_raw: dict[str, list[tuple[str, str, str]]] = defaultdict(list)
    cross_known_needed_raw: set[str] = set()
    abrog_refs_raw: dict[str, list[tuple[str, str]]] = defaultdict(list)
    abrog_cited_needed_raw: set[str] = set()
    ext_refs_raw: dict[str, list[tuple[str, str, bool]]] = defaultdict(list)

    for src_id, src_cid, dst_id, dst_cid, in_table, is_overseas, scope, dst_titre in cit_rows:
        pack(src_id)
        pack(dst_id)
        if dst_cid:
            pack(dst_cid)

        # Match `audit.dl` internal_dangling tuple key:
        # (src_id, src_code_cid, dst_id, dst_cid, in_table, is_overseas_table, dst_titre)
        if scope in ("INTERNAL_SAME_FAMILY", "INTERNAL_OTHER_CODE") and (
            dst_id.startswith("LEGIARTI") or dst_id.startswith("JORFARTI")
        ):
            dk = (src_id, src_cid, dst_id, dst_cid, bool(in_table), bool(is_overseas), dst_titre)
            if scope == "INTERNAL_SAME_FAMILY":
                if dk not in same_seen[src_cid]:
                    same_seen[src_cid].add(dk)
                    same_refs_raw[src_cid].append((src_id, dst_id))
                    if dst_id in known_map:
                        per_code_known_raw[src_cid].add(dst_id)
            else:
                if dk not in cross_seen[src_cid]:
                    cross_seen[src_cid].add(dk)
                    cross_refs_raw[src_cid].append((src_id, dst_cid, dst_id))
                    if dst_id in known_map:
                        cross_known_needed_raw.add(dst_id)

        # Match `audit.dl` abrogated_targets tuple key:
        # (src_id, src_code_cid, dst_id, dst_code_cid, dst_etat, in_table, is_overseas_table, dst_titre)
        if dst_id in abrog_ids:
            k_cid, k_etat = known_map[dst_id]
            ak = (src_id, src_cid, dst_id, k_cid, k_etat, bool(in_table), bool(is_overseas), dst_titre)
            if ak not in abrog_seen[src_cid]:
                abrog_seen[src_cid].add(ak)
                abrog_refs_raw[src_cid].append((src_id, dst_id))
                abrog_cited_needed_raw.add(dst_id)

        # Match `audit.dl` external_missing tuple key:
        if scope not in ("INTERNAL_SAME_FAMILY", "INTERNAL_OTHER_CODE"):
            is_ext_missing = (
                scope != "EXTERNAL_IN_LEGI"
                and dst_id not in ext_in_legi
                and dst_cid not in ext_in_legi
            )
            ek = (src_id, src_cid, dst_id, dst_cid, scope, bool(in_table), dst_titre)
            if is_ext_missing:
                if ek not in ext_miss_seen[src_cid]:
                    ext_miss_seen[src_cid].add(ek)
                    ext_refs_raw[src_cid].append((src_id, dst_id, False))
            else:
                if ek not in ext_ok_seen[src_cid]:
                    ext_ok_seen[src_cid].add(ek)
                    ext_refs_raw[src_cid].append((src_id, dst_id, True))

    # Build Index.lean global balanced trees
    codes_packed_sorted = sorted(pack(cid) for cid, _t, _pcid in codes_rows)
    cross_known_sorted = sorted(pack(lid) for lid in cross_known_needed_raw)
    abrog_cited_sorted = sorted(pack(lid) for lid in abrog_cited_needed_raw)

    codes_tree_lines, codes_idx, codes_depth = emit_nattree_defs("codesTree", codes_packed_sorted, public=True)
    cross_tree_lines, cross_idx, cross_depth = emit_nattree_defs("crossKnownTree", cross_known_sorted, public=True)
    abrog_tree_lines, abrog_idx, abrog_depth = emit_nattree_defs("abrogCitedTree", abrog_cited_sorted, public=True)

    # Prepare directories
    gen_dir = out_dir / "FrLawCorpus" / "Gen"
    gen_dir.mkdir(parents=True, exist_ok=True)
    results_dir = out_dir / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    scripts_dir = out_dir / "scripts"
    scripts_dir.mkdir(parents=True, exist_ok=True)

    # Write `results/def_refs_audit.csv`
    code_title_map = {cid: titre for cid, titre, _pcid in codes_rows}
    with (results_dir / "def_refs_audit.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["code_cid", "code_titre", "src_legi_id", "src_raw_num", "term", "in_local_defs", "defined_in_codes"])
        for row in def_res["audit_rows"]:
            w.writerow([
                row["code_cid"],
                code_title_map.get(row["code_cid"], row["code_cid"]),
                row["src_legi_id"],
                row["src_raw_num"],
                row["term"],
                "true" if row["in_local_defs"] else "false",
                row["defined_in_codes"],
            ])

    # Generate 77 shard files
    code_entries_lean: list[str] = []
    shard_imports: list[str] = []
    shard_summaries: list[dict] = []

    used_slugs: set[str] = set()
    for i, (cid, titre, _pcid) in enumerate(codes_rows, start=1):
        slug = _slugify_code(i, titre)
        while slug in used_slugs:
            slug += "X"
        used_slugs.add(slug)

        cid_packed = pack(cid)
        active_n = active_by_code.get(cid, 0)
        known_sorted = sorted(pack(lid) for lid in per_code_known_raw.get(cid, set()))
        local_defs = def_res["code_defs"].get(cid, [])
        local_def_refs = def_res["per_code_refs"].get(cid, [])

        kt_lines, kt_idx, kt_depth = emit_nattree_defs("knownTree", known_sorted, public=False)

        same_items: list[str] = []
        expected_same_dang = 0
        for s_id, d_id in same_refs_raw.get(cid, []):
            sp, dp = pack(s_id), pack(d_id)
            hint = kt_idx.get(dp, 0)
            if dp not in kt_idx:
                expected_same_dang += 1
            same_items.append(f"{{ srcId := {sp}, dstId := {dp}, hintIdx := {hint} }}")

        cross_items: list[str] = []
        expected_cross_dang = 0
        for s_id, d_cid, d_id in cross_refs_raw.get(cid, []):
            sp, dcp, dp = pack(s_id), pack(d_cid), pack(d_id)
            chint = codes_idx.get(dcp, 0)
            thint = cross_idx.get(dp, 0)
            if dp not in cross_idx:
                expected_cross_dang += 1
            cross_items.append(
                f"{{ srcId := {sp}, dstCid := {dcp}, dstId := {dp}, cidHint := {chint}, targetHint := {thint} }}"
            )

        abrog_items: list[str] = []
        expected_abrog = 0
        for s_id, d_id in abrog_refs_raw.get(cid, []):
            sp, dp = pack(s_id), pack(d_id)
            ahint = abrog_idx[dp]
            expected_abrog += 1
            abrog_items.append(f"{{ srcId := {sp}, dstId := {dp}, hintIdx := {ahint} }}")

        ext_items: list[str] = []
        expected_ext_miss = 0
        for s_id, d_id, in_legi in ext_refs_raw.get(cid, []):
            sp, dp = pack(s_id), pack(d_id)
            if not in_legi:
                expected_ext_miss += 1
            ext_items.append(f"{{ srcId := {sp}, dstId := {dp}, inLegi := {'true' if in_legi else 'false'} }}")

        def_ref_items: list[str] = []
        expected_def_faults = 0
        for dr in local_def_refs:
            sp = pack(dr["src_id"])
            if not dr["in_local"]:
                expected_def_faults += 1
            def_ref_items.append(
                f'{{ srcId := {sp}, term := "{_lean_escape(dr["term"])}", defIdx := {dr["def_idx"]} }}'
            )

        same_defs, same_chunks = _format_chunks("sameRefs", "RefHint", same_items, 400)
        cross_defs, cross_chunks = _format_chunks("crossRefs", "CrossRefHint", cross_items, 400)
        abrog_defs, abrog_chunks = _format_chunks("abrogRefs", "RefHint", abrog_items, 400)
        ext_defs, ext_chunks = _format_chunks("extRefs", "ExtRef", ext_items, 400)
        defref_defs, defref_chunks = _format_chunks("defRefs", "DefRef", def_ref_items, 400)

        defs_list_str = ", ".join(f'"{_lean_escape(t)}"' for t in local_defs)

        shard_lines = [
            f"-- Auto-generated from snapshot.duckdb (T0 = 2026-11-08). Do not edit by hand.",
            f"-- {titre} ({cid})",
            "import FrLawCorpus.Basic",
            "import FrLawCorpus.Index",
            "",
            "set_option maxRecDepth 8192",
            "set_option maxHeartbeats 0",
            "",
            f"namespace FrLawCorpus.Gen.{slug}",
            "",
            f'def codeCid : String := "{cid}"',
            f'def codeTitre : String := "{_lean_escape(titre)}"',
            f"def activeArticleCount : Nat := {active_n}",
            f"def knownArticleCount : Nat := {len(known_sorted)}",
            "",
            f"def localDefs : List String := [{defs_list_str}]",
            "",
            *kt_lines,
            "",
            *same_defs,
            *cross_defs,
            *abrog_defs,
            *ext_defs,
            *defref_defs,
            "",
            f"def sameCodeDanglingCount : Nat :=",
            f"  sumNat [{" , ".join(f'danglingCount knownTree {kt_depth} {c}' for c in same_chunks)}]",
            "",
            f"def crossCodeDanglingCount : Nat :=",
            f"  sumNat [{" , ".join(f'crossDanglingCount Index.crossKnownTree {cross_depth} {c}' for c in cross_chunks)}]",
            "",
            f"def internalDanglingCount : Nat := sameCodeDanglingCount + crossCodeDanglingCount",
            "",
            f"def abrogatedTargetCount : Nat :=",
            f"  sumNat [{" , ".join(f'abrogatedHitCount Index.abrogCitedTree {abrog_depth} {c}' for c in abrog_chunks)}]",
            "",
            f"def externalMissingCount : Nat :=",
            f"  sumNat [{" , ".join(f'FrLawCorpus.externalMissingCount {c}' for c in ext_chunks)}]",
            "",
            f"def defFaultCount : Nat :=",
            f"  sumNat [{" , ".join(f'(defRefFaults localDefs {c}).length' for c in defref_chunks)}]",
            "",
            f"theorem sameCodeDangling_ok : sameCodeDanglingCount = {expected_same_dang} := by decide",
            f"theorem crossCodeDangling_ok : crossCodeDanglingCount = {expected_cross_dang} := by decide",
            f"theorem crossCodeCids_valid : ({' ++ '.join(f'crossCidFaults Index.codesTree {codes_depth} {c}' for c in cross_chunks)}) = [] := by decide",
            f"theorem internalDangling_ok : internalDanglingCount = {expected_same_dang + expected_cross_dang} := by decide",
            f"theorem abrogatedTargets_ok : abrogatedTargetCount = {expected_abrog} := by decide",
            f"theorem externalMissing_ok : externalMissingCount = {expected_ext_miss} := by decide",
            f"theorem defRefFaults_ok : defFaultCount = {expected_def_faults} := by decide",
            "",
            f"end FrLawCorpus.Gen.{slug}",
            "",
        ]

        shard_path = gen_dir / f"{slug}.lean"
        shard_path.write_text("\n".join(shard_lines), encoding="utf-8")

        shard_imports.append(f"import FrLawCorpus.Gen.{slug}")
        code_entries_lean.append(
            f'  {{ slug := "{slug}", cid := {cid_packed}, cidStr := "{cid}", titre := "{_lean_escape(titre)}", activeCount := {active_n}, knownCount := {len(known_sorted)}, defCount := {len(local_defs)} }}'
        )
        shard_summaries.append(
            {
                "slug": slug,
                "code_cid": cid,
                "titre": titre,
                "active_articles": active_n,
                "known_articles": len(known_sorted),
                "defs_count": len(local_defs),
                "def_refs_count": len(local_def_refs),
                "def_faults_count": expected_def_faults,
                "same_code_dangling": expected_same_dang,
                "cross_code_dangling": expected_cross_dang,
                "internal_dangling": expected_same_dang + expected_cross_dang,
                "abrogated_targets": expected_abrog,
                "external_missing": expected_ext_miss,
                "file_bytes": shard_path.stat().st_size,
            }
        )

    total_active = sum(s["active_articles"] for s in shard_summaries)
    total_dang = sum(s["internal_dangling"] for s in shard_summaries)
    total_abrog = sum(s["abrogated_targets"] for s in shard_summaries)
    total_ext_miss = sum(s["external_missing"] for s in shard_summaries)
    total_def_faults = sum(s["def_faults_count"] for s in shard_summaries)

    # Emit FrLawCorpus/Index.lean
    index_lines = [
        "-- Auto-generated catalog & global cross-code/abrogation lookup trees (T0 = 2026-11-08).",
        "import FrLawCorpus.Basic",
        "",
        "set_option maxRecDepth 8192",
        "set_option maxHeartbeats 0",
        "",
        "namespace FrLawCorpus.Index",
        "",
        f"def codesDepth : Nat := {codes_depth}",
        f"def crossKnownDepth : Nat := {cross_depth}",
        f"def abrogCitedDepth : Nat := {abrog_depth}",
        "",
        *codes_tree_lines,
        "",
        *cross_tree_lines,
        "",
        *abrog_tree_lines,
        "",
        "def allCodes : List CodeEntry := [",
        ",\n".join(code_entries_lean),
        "]",
        "",
        f"theorem index_has_77_texts : allCodes.length = {len(shard_summaries)} := by decide",
        f"theorem total_active_articles_exact : sumNat (allCodes.map (·.activeCount)) = {total_active} := by decide",
        "",
        "end FrLawCorpus.Index",
        "",
    ]
    (out_dir / "FrLawCorpus" / "Index.lean").write_text("\n".join(index_lines), encoding="utf-8")

    # Emit root FrLawCorpus.lean aggregating all 77 shards
    dang_terms = [f"Gen.{s['slug']}.internalDanglingCount" for s in shard_summaries]
    abrog_terms = [f"Gen.{s['slug']}.abrogatedTargetCount" for s in shard_summaries]
    ext_terms = [f"Gen.{s['slug']}.externalMissingCount" for s in shard_summaries]
    def_terms = [f"Gen.{s['slug']}.defFaultCount" for s in shard_summaries]
    act_terms = [f"Gen.{s['slug']}.activeArticleCount" for s in shard_summaries]

    dang_rewrites = ", ".join(f"Gen.{s['slug']}.internalDangling_ok" for s in shard_summaries)
    abrog_rewrites = ", ".join(f"Gen.{s['slug']}.abrogatedTargets_ok" for s in shard_summaries)
    ext_rewrites = ", ".join(f"Gen.{s['slug']}.externalMissing_ok" for s in shard_summaries)
    def_rewrites = ", ".join(f"Gen.{s['slug']}.defRefFaults_ok" for s in shard_summaries)

    root_lines = [
        "-- Root module importing all 77 codified French legal texts (T0 = 2026-11-08).",
        "import FrLawCorpus.Basic",
        "import FrLawCorpus.Index",
        *shard_imports,
        "",
        "set_option maxRecDepth 8192",
        "set_option maxHeartbeats 0",
        "",
        "namespace FrLawCorpus",
        "",
        f"def corpusActiveArticles : Nat := sumNat [{', '.join(act_terms)}]",
        f"def corpusInternalDangling : Nat := sumNat [{', '.join(dang_terms)}]",
        f"def corpusAbrogatedTargets : Nat := sumNat [{', '.join(abrog_terms)}]",
        f"def corpusExternalMissing : Nat := sumNat [{', '.join(ext_terms)}]",
        f"def corpusDefFaults : Nat := sumNat [{', '.join(def_terms)}]",
        "",
        f"theorem corpus_codes_77 : Index.allCodes.length = {len(shard_summaries)} := Index.index_has_77_texts",
        f"theorem corpus_active_articles_165470 : corpusActiveArticles = {total_active} := by decide",
        f"theorem corpus_internal_dangling_45013 : corpusInternalDangling = {total_dang} := by",
        f"  simp only [corpusInternalDangling, {dang_rewrites}]",
        "  decide",
        f"theorem corpus_abrogated_targets_4287 : corpusAbrogatedTargets = {total_abrog} := by",
        f"  simp only [corpusAbrogatedTargets, {abrog_rewrites}]",
        "  decide",
        f"theorem corpus_external_missing_1185 : corpusExternalMissing = {total_ext_miss} := by",
        f"  simp only [corpusExternalMissing, {ext_rewrites}]",
        "  decide",
        f"theorem corpus_def_faults_exact : corpusDefFaults = {total_def_faults} := by",
        f"  simp only [corpusDefFaults, {def_rewrites}]",
        "  decide",
        "",
        "end FrLawCorpus",
        "",
    ]
    (out_dir / "FrLawCorpus.lean").write_text("\n".join(root_lines), encoding="utf-8")

    # Emit scripts/check_axioms.lean
    trav_slug = next(s["slug"] for s in shard_summaries if s["code_cid"] == "LEGITEXT000006072050")
    sante_slug = next(s["slug"] for s in shard_summaries if s["code_cid"] == "LEGITEXT000006072665")
    const_slug = next(s["slug"] for s in shard_summaries if s["code_cid"] == "JORFTEXT000000571356")
    axiom_lines = [
        "import FrLawCorpus",
        "import FrLawCorpus.Cite",
        "import FrLawCorpus.Bill",
        "import FrLawCorpus.Taxonomy",
        "import FrLawCorpus.Tests.Mutation",
        "",
        "#print axioms FrLawCorpus.corpus_codes_77",
        "#print axioms FrLawCorpus.corpus_active_articles_165470",
        "#print axioms FrLawCorpus.corpus_internal_dangling_45013",
        "#print axioms FrLawCorpus.corpus_abrogated_targets_4287",
        "#print axioms FrLawCorpus.corpus_external_missing_1185",
        "#print axioms FrLawCorpus.corpus_def_faults_exact",
        f"#print axioms FrLawCorpus.Gen.{trav_slug}.internalDangling_ok",
        f"#print axioms FrLawCorpus.Gen.{trav_slug}.crossCodeCids_valid",
        f"#print axioms FrLawCorpus.Gen.{sante_slug}.abrogatedTargets_ok",
        f"#print axioms FrLawCorpus.Gen.{const_slug}.internalDangling_ok",
        "#print axioms FrLawCorpus.Cite.says_L1234_9",
        "#print axioms FrLawCorpus.Cite.says_Const1958_1",
        "#print axioms FrLawCorpus.Cite.says_Const1958_34",
        "#print axioms FrLawCorpus.Cite.says_Const1958_89",
        "#print axioms FrLawCorpus.Cite.all_canonical_in_force_T0",
        "#print axioms FrLawCorpus.Bill.demo_bill_catches_broken_refs",
        "#print axioms FrLawCorpus.Bill.demo_bill_catches_art89_entrenchment",
        "#print axioms FrLawCorpus.Taxonomy.taxonomy_grand_total_exact",
        "#print axioms FrLawCorpus.Taxonomy.taxonomy_all_five_families_covered",
        "#print axioms FrLawCorpus.Tests.Mutation.mutation_quotes_zero_survivors",
        "#print axioms FrLawCorpus.Tests.Mutation.mutation_total_checked",
        "",
    ]
    (scripts_dir / "check_axioms.lean").write_text("\n".join(axiom_lines), encoding="utf-8")

    summary = {
        "t0_date": "2026-11-08",
        "texts_count": len(shard_summaries),
        "active_articles": total_active,
        "internal_dangling": total_dang,
        "same_code_dangling": sum(s["same_code_dangling"] for s in shard_summaries),
        "cross_code_dangling": sum(s["cross_code_dangling"] for s in shard_summaries),
        "abrogated_targets": total_abrog,
        "external_missing": total_ext_miss,
        "def_vocab_size": def_res["vocab_size"],
        "def_refs_total": len(def_res["audit_rows"]),
        "def_faults": total_def_faults,
        "max_shard_bytes": max(s["file_bytes"] for s in shard_summaries),
        "index_bytes": (out_dir / "FrLawCorpus" / "Index.lean").stat().st_size,
        "codes": shard_summaries,
    }
    (results_dir / "lean_corpus_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return summary


def main() -> None:
    repo_root = Path(__file__).resolve().parent.parent.parent
    parser = argparse.ArgumentParser(description="Generate fr-law-corpus Lean 4 shards from DuckDB.")
    parser.add_argument(
        "--duckdb",
        type=Path,
        default=repo_root / "fr-law-linker" / "data" / "snapshot.duckdb",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=repo_root / "fr-law-corpus",
    )
    args = parser.parse_args()
    summary = generate_corpus(args.duckdb, args.out_dir)
    print(
        json.dumps(
            {k: summary[k] for k in summary if k != "codes"},
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
