"""Automated Exit Gate A2 verifier for results/datalog/."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import re
import sys

ARTI_RE = re.compile(r"^(?:LEGI|JORF)ARTI\d{12}$")
URL_PREFIX = "https://www.legifrance.gouv.fr/codes/article_lc/"

REPORT_ID_COLS = {
    "internal_dangling.csv": ("src_id", "src_url"),
    "abrogated_targets.csv": ("src_id", "src_url"),
    "hierarchy_debt.csv": ("src_id", "src_url"),
    "external_missing.csv": ("src_id", "src_url"),
    "citation_cycles.csv": ("legi_id", "legi_url"),
    "fault_blame.csv": ("src_id", "src_url"),
}


def verify_gate_a2(results_dir: Path = Path("results/datalog")) -> None:
    meta_path = results_dir / "run_meta.json"
    assert meta_path.exists(), f"Missing {meta_path}"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    assert meta["souffle_seconds"] < 30.0, (
        f"Soufflé runtime {meta['souffle_seconds']}s >= 30s"
    )

    for fname, (id_col, url_col) in REPORT_ID_COLS.items():
        fpath = results_dir / fname
        assert fpath.exists(), f"Missing report {fpath}"
        with fpath.open("r", encoding="utf-8", newline="") as fh:
            reader = csv.DictReader(fh)
            for i, row in enumerate(reader, start=1):
                lid = row[id_col]
                url = row[url_col]
                assert ARTI_RE.match(lid), f"{fname} row {i}: invalid {id_col}={lid!r}"
                assert url == URL_PREFIX + lid, (
                    f"{fname} row {i}: invalid {url_col}={url!r}"
                )

    print(
        f"Exit Gate A2 automated checks PASSED (souffle_seconds={meta['souffle_seconds']}s)"
    )


def main() -> None:
    try:
        verify_gate_a2()
    except AssertionError as exc:
        print(f"GATE A2 FAILED: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
