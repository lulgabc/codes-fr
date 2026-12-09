"""Frozen-seed stratified sampler for HUMAN_CHECKPOINT_1 (80 F1 + 60 F2 = 140 gold samples)."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import random

F1_CATEGORIES = ("SINGLE_EXPLICIT", "RANGE_EXPANSION", "ANAPHORA", "COMPOUND_LIST")


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(65536):
            h.update(chunk)
    return h.hexdigest()


def sample_gold(
    f1_csv: Path = Path("results/heuristics/f1_plaintext.csv"),
    f2_csv: Path = Path("results/heuristics/f2_classified.csv"),
    out_csv: Path = Path("audit/samples/gold_to_review.csv"),
    out_manifest: Path = Path("audit/samples/sampling_manifest.json"),
    seed: int = 20261209,
) -> dict[str, object]:
    rng = random.Random(seed)

    # Load and deterministically sort F1 by extraction_id
    with f1_csv.open("r", encoding="utf-8", newline="") as fh:
        f1_rows = list(csv.DictReader(fh))
    f1_by_cat: dict[str, list[dict[str, str]]] = {c: [] for c in F1_CATEGORIES}
    for r in f1_rows:
        if r["category"] in f1_by_cat:
            f1_by_cat[r["category"]].append(r)

    f1_selected: list[tuple[str, dict[str, str]]] = []
    f1_manifest: dict[str, dict[str, int]] = {}
    for cat in F1_CATEGORIES:
        pool = sorted(f1_by_cat[cat], key=lambda x: x["extraction_id"])
        uncovered = [r for r in pool if r["in_xml_links"] == "false"]
        covered = [r for r in pool if r["in_xml_links"] != "false"]
        if len(uncovered) >= 20:
            picked = rng.sample(uncovered, 20)
        else:
            need = 20 - len(uncovered)
            assert len(pool) >= 20, f"Category {cat} has only {len(pool)} rows (< 20)"
            picked = list(uncovered) + rng.sample(covered, need)
        picked.sort(key=lambda x: x["extraction_id"])
        f1_manifest[cat] = {
            "pool_total": len(pool),
            "sampled": len(picked),
            "uncovered_in_sample": sum(1 for r in picked if r["in_xml_links"] == "false"),
        }
        for r in picked:
            f1_selected.append((cat, r))

    # Load and deterministically sort F2
    with f2_csv.open("r", encoding="utf-8", newline="") as fh:
        f2_rows = list(csv.DictReader(fh))
    f2_by_cat: dict[str, list[dict[str, str]]] = {}
    for r in f2_rows:
        f2_by_cat.setdefault(r["f2_category"], []).append(r)

    non_empty_cats = sorted(f2_by_cat.keys())
    total_f2 = sum(len(f2_by_cat[c]) for c in non_empty_cats)
    assert total_f2 >= 60, f"Expected >= 60 F2 rows, got {total_f2}"

    # Proportional allocation with floor min(len(pool), 5) per non-empty category, totaling 60
    alloc: dict[str, int] = {
        c: min(len(f2_by_cat[c]), max(1, min(5, len(f2_by_cat[c]))))
        for c in non_empty_cats
    }
    remaining = 60 - sum(alloc.values())
    if remaining > 0:
        weights = {c: len(f2_by_cat[c]) - alloc[c] for c in non_empty_cats}
        # Distribute remaining proportionally by pool size, then largest remainder
        total_w = sum(weights.values())
        exact = {c: remaining * weights[c] / total_w for c in non_empty_cats}
        for c in non_empty_cats:
            add = min(weights[c], int(exact[c]))
            alloc[c] += add
        leftover = 60 - sum(alloc.values())
        for c in sorted(
            non_empty_cats,
            key=lambda x: (exact[x] - int(exact[x]), len(f2_by_cat[x])),
            reverse=True,
        ):
            if leftover == 0:
                break
            if alloc[c] < len(f2_by_cat[c]):
                alloc[c] += 1
                leftover -= 1
    elif remaining < 0:
        for c in sorted(non_empty_cats, key=lambda x: alloc[x], reverse=True):
            if sum(alloc.values()) == 60:
                break
            drop = min(alloc[c] - 1, sum(alloc.values()) - 60)
            alloc[c] -= drop

    assert sum(alloc.values()) == 60, f"F2 alloc sum != 60: {alloc}"

    f2_selected: list[tuple[str, dict[str, str]]] = []
    f2_manifest: dict[str, dict[str, int]] = {}
    for cat in non_empty_cats:
        pool = sorted(
            f2_by_cat[cat],
            key=lambda x: (x["src_id"], x["dst_id"], x["dst_cid"], x["dst_titre"]),
        )
        picked = rng.sample(pool, alloc[cat])
        picked.sort(key=lambda x: (x["src_id"], x["dst_id"], x["dst_cid"], x["dst_titre"]))
        f2_manifest[cat] = {"pool_total": len(pool), "sampled": len(picked)}
        for r in picked:
            f2_selected.append((cat, r))

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow([
            "sample_id",
            "task",
            "stratum",
            "src_id",
            "src_url",
            "raw_match_or_titre",
            "predicted_output",
            "in_xml_links",
            "context_excerpt",
            "human_verdict",
            "reviewer_notes",
        ])

        idx = 1
        for cat, r in f1_selected:
            writer.writerow([
                f"F1-{idx:03d}",
                "F1",
                cat,
                r["src_id"],
                r["src_url"],
                r["raw_match"],
                f"{r['normalized_targets']} [{r['target_code_hint']}]" if r["target_code_hint"] else r["normalized_targets"],
                r["in_xml_links"],
                r["context_excerpt"],
                "",
                "",
            ])
            idx += 1

        idx = 1
        for cat, r in f2_selected:
            writer.writerow([
                f"F2-{idx:03d}",
                "F2",
                cat,
                r["src_id"],
                r["src_url"],
                r["dst_titre"],
                f"{r['f2_category']} ({r['matched_rule']})",
                "n/a",
                f"dst_id={r['dst_id']}; dst_cid={r['dst_cid']}; scope={r['target_scope']}",
                "",
                "",
            ])
            idx += 1

    manifest = {
        "seed": seed,
        "total_samples": len(f1_selected) + len(f2_selected),
        "f1_total": len(f1_selected),
        "f2_total": len(f2_selected),
        "f1_strata": f1_manifest,
        "f2_strata": f2_manifest,
        "gold_to_review_csv": str(out_csv),
        "gold_to_review_sha256": _sha256_file(out_csv),
    }
    out_manifest.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate frozen 140-sample gold audit set")
    parser.add_argument("--seed", type=int, default=20261209)
    parser.add_argument("--f1-csv", type=Path, default=Path("results/heuristics/f1_plaintext.csv"))
    parser.add_argument("--f2-csv", type=Path, default=Path("results/heuristics/f2_classified.csv"))
    parser.add_argument("--out-csv", type=Path, default=Path("audit/samples/gold_to_review.csv"))
    parser.add_argument("--out-manifest", type=Path, default=Path("audit/samples/sampling_manifest.json"))
    args = parser.parse_args()
    manifest = sample_gold(args.f1_csv, args.f2_csv, args.out_csv, args.out_manifest, args.seed)
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
