"""Verify Exit Gate B3 (10,000-vector 3-way parity and zero MODEL_BUG)."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys


def verify_gate_b3() -> None:
    vectors_path = Path("results/semantics/diff_vectors_10k.jsonl")
    report_path = Path("results/semantics/three_way_diff_report.json")
    audit_md = Path("audit/diff_audit.md")

    assert vectors_path.exists(), f"Missing {vectors_path}"
    assert report_path.exists(), f"Missing {report_path}"
    assert audit_md.exists(), f"Missing {audit_md}"

    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["total_vectors"] == 10000
    assert report["prolog_lean_exact_matches"] == 10000
    assert report["internal_drift_count"] == 0
    assert report["oracle_status_diff_count"] == 0

    vecs = [json.loads(line) for line in vectors_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(vecs) == 10000
    payload = "\n".join(json.dumps(v) for v in vecs) + "\n"
    l_out = [
        json.loads(line)
        for line in subprocess.run(
            ["lean/.lake/build/bin/severance-eval"],
            input=payload,
            text=True,
            capture_output=True,
            check=True,
        ).stdout.splitlines()
    ]
    o_out = [
        json.loads(line)
        for line in subprocess.run(
            ["node", "diff/oracle_publicodes.mjs"],
            input=payload,
            text=True,
            capture_output=True,
            check=True,
        ).stdout.splitlines()
    ]
    diffs = [
        (l, o)
        for l, o in zip(l_out, o_out)
        if l["status"] == "eligible" and l["cents_half_up"] != o["cents_float_round"]
    ]
    assert all(l["exact_den"] == 2 and l["exact_num"] % 2 == 1 for l, _ in diffs), (
        "Found non-midpoint cent divergence!"
    )
    print(
        f"Exit Gate B3 PASSED: 10,000/10,000 Prolog==Lean exact; "
        f"0 status diffs; {len(diffs)} exact .5-cent ORACLE_FLOAT_ROUNDING cases."
    )


if __name__ == "__main__":
    verify_gate_b3()
