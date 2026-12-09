"""Exit Gate A3 verifier supporting HUMAN_CHECKPOINT_1 (--mode human) and AUTOMATED_SILVER (--mode silver)."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import sys


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(65536):
            h.update(chunk)
    return h.hexdigest()


def _eval_rows(rows: list[dict[str, str]], verdict_col: str) -> tuple[int, int, dict[str, dict[str, object]]]:
    tp_all = 0
    n_all = 0
    by_stratum: dict[str, dict[str, int]] = {}
    for r in rows:
        verdict = r[verdict_col].strip().upper()
        if verdict not in ("TRUE", "FALSE"):
            raise AssertionError(
                f"Missing/invalid {verdict_col}={r[verdict_col]!r} on {r['sample_id']}"
            )
        s = r["stratum"]
        by_stratum.setdefault(s, {"tp": 0, "total": 0})
        by_stratum[s]["total"] += 1
        n_all += 1
        if verdict == "TRUE":
            by_stratum[s]["tp"] += 1
            tp_all += 1
    out: dict[str, dict[str, object]] = {}
    for s, d in sorted(by_stratum.items()):
        prec = d["tp"] / d["total"] if d["total"] else 0.0
        out[s] = {
            "tp": d["tp"],
            "total": d["total"],
            "precision": round(prec, 4),
            "weak_class": prec < 0.80,
        }
    return tp_all, n_all, out


def verify_gate_a3(
    f1_csv: Path = Path("results/heuristics/f1_plaintext.csv"),
    f2_csv: Path = Path("results/heuristics/f2_classified.csv"),
    gold_csv: Path = Path("audit/samples/gold_to_review.csv"),
    manifest_json: Path = Path("audit/samples/sampling_manifest.json"),
    approval_json: Path = Path("audit/approvals/HUMAN_CHECKPOINT_1.json"),
    precision_out: Path = Path("results/heuristics/precision_report.json"),
    *,
    mode: str = "human",
    silver_csv: Path = Path("audit/samples/silver_audit_140.csv"),
    verifier_report: Path = Path("audit/phase_a3_silver_verifier_report.md"),
) -> int:
    for p in (f1_csv, f2_csv, gold_csv, manifest_json):
        if not p.exists() or p.stat().st_size == 0:
            print(f"MISSING/EMPTY ARTIFACT: {p}", file=sys.stderr)
            return 1

    with gold_csv.open("r", encoding="utf-8", newline="") as fh:
        gold_rows = list(csv.DictReader(fh))
    assert len(gold_rows) == 140, f"Expected 140 gold rows, got {len(gold_rows)}"
    f1_gold = [r for r in gold_rows if r["task"] == "F1"]
    f2_gold = [r for r in gold_rows if r["task"] == "F2"]
    assert len(f1_gold) == 80 and len(f2_gold) == 60, (
        f"Expected 80 F1 + 60 F2, got {len(f1_gold)} + {len(f2_gold)}"
    )

    gold_sha = _sha256_file(gold_csv)
    manifest = json.loads(manifest_json.read_text(encoding="utf-8"))

    if mode == "silver":
        for p in (silver_csv, verifier_report):
            if not p.exists() or p.stat().st_size == 0:
                print(f"MISSING/EMPTY SILVER ARTIFACT: {p}", file=sys.stderr)
                return 1
        assert gold_sha == manifest.get("gold_to_review_sha256"), (
            f"gold_to_review.csv SHA mismatch vs manifest: {gold_sha} != {manifest.get('gold_to_review_sha256')}"
        )

        report_text = verifier_report.read_text(encoding="utf-8")
        assert re.search(
            r"Verifier Conversation\*{0,2}:\s*\*{0,2}`?[0-9a-f-]{8,}`?",
            report_text,
            re.IGNORECASE,
        ), (
            f"Missing verifier conversation ID in {verifier_report}"
        )

        with silver_csv.open("r", encoding="utf-8", newline="") as fh:
            silver_rows = list(csv.DictReader(fh))
        assert len(silver_rows) == 140, f"Expected 140 silver rows, got {len(silver_rows)}"
        for g_row, s_row in zip(gold_rows, silver_rows, strict=True):
            for key in ("sample_id", "task", "stratum", "src_id", "raw_match_or_titre"):
                assert g_row[key] == s_row[key], (
                    f"1-to-1 mismatch on {g_row['sample_id']} field {key}: {g_row[key]!r} != {s_row[key]!r}"
                )
            assert s_row["silver_rationale"].strip(), f"Empty silver_rationale on {s_row['sample_id']}"

        f1_rows = [r for r in silver_rows if r["task"] == "F1"]
        f2_rows = [r for r in silver_rows if r["task"] == "F2"]
        f1_tp, f1_n, f1_by_stratum = _eval_rows(f1_rows, "silver_verdict")
        f2_tp, f2_n, f2_by_stratum = _eval_rows(f2_rows, "silver_verdict")
        f1_prec = f1_tp / f1_n
        f2_prec = f2_tp / f2_n

        report = {
            "audit_tier": "AUTOMATED_SILVER",
            "human_expert_verified": False,
            "sampling_seed": manifest.get("seed"),
            "gold_csv_sha256": gold_sha,
            "silver_csv_sha256": _sha256_file(silver_csv),
            "verifier_report": str(verifier_report),
            "epistemic_disclaimer": (
                "Automated silver-standard audit (DuckDB T0 cross-check + independent read-only "
                "[VERIFIER] subagent) approved by non-lawyer project owner; NOT a human French-law "
                "expert gold standard."
            ),
            "f1": {
                "tp": f1_tp,
                "total": f1_n,
                "precision": round(f1_prec, 4),
                "passed_95pct_gate": f1_prec >= 0.95,
                "by_stratum": f1_by_stratum,
            },
            "f2": {
                "tp": f2_tp,
                "total": f2_n,
                "precision": round(f2_prec, 4),
                "weak_classes": [k for k, v in f2_by_stratum.items() if v["weak_class"]],
                "by_stratum": f2_by_stratum,
            },
        }
    elif mode == "human":
        if not approval_json.exists():
            print(f"WAITING_FOR_HUMAN_CHECKPOINT_1: {approval_json} does not exist yet.")
            print(f"Review {gold_csv} (current sha256={gold_sha}) and create signed approval file.")
            return 2

        approval = json.loads(approval_json.read_text(encoding="utf-8"))
        if approval.get("checkpoint_id") != "HUMAN_CHECKPOINT_1":
            print("GATE A3 FAILED: invalid checkpoint_id", file=sys.stderr)
            return 1
        if approval.get("status") != "APPROVED":
            print(f"GATE A3 FAILED: status={approval.get('status')!r} != 'APPROVED'", file=sys.stderr)
            return 1
        reviewer = str(approval.get("reviewer", "")).strip()
        if not reviewer or any(tok in reviewer.lower() for tok in ("agent", "claude", "gemini", "llm", "ai")):
            print(f"GATE A3 FAILED: invalid reviewer={reviewer!r}", file=sys.stderr)
            return 1
        if approval.get("artifact_sha256") != gold_sha:
            print(
                f"GATE A3 FAILED: artifact_sha256 mismatch ({approval.get('artifact_sha256')} != {gold_sha})",
                file=sys.stderr,
            )
            return 1

        f1_tp, f1_n, f1_by_stratum = _eval_rows(f1_gold, "human_verdict")
        f2_tp, f2_n, f2_by_stratum = _eval_rows(f2_gold, "human_verdict")
        f1_prec = f1_tp / f1_n
        f2_prec = f2_tp / f2_n

        report = {
            "audit_tier": "HUMAN_GOLD",
            "human_expert_verified": True,
            "checkpoint_id": "HUMAN_CHECKPOINT_1",
            "reviewer": reviewer,
            "reviewed_at": approval.get("reviewed_at", ""),
            "sampling_seed": manifest.get("seed"),
            "gold_csv_sha256": gold_sha,
            "f1": {
                "tp": f1_tp,
                "total": f1_n,
                "precision": round(f1_prec, 4),
                "passed_95pct_gate": f1_prec >= 0.95,
                "by_stratum": f1_by_stratum,
            },
            "f2": {
                "tp": f2_tp,
                "total": f2_n,
                "precision": round(f2_prec, 4),
                "weak_classes": [k for k, v in f2_by_stratum.items() if v["weak_class"]],
                "by_stratum": f2_by_stratum,
            },
        }
    else:
        raise ValueError(f"Unsupported mode: {mode!r}")

    precision_out.parent.mkdir(parents=True, exist_ok=True)
    precision_out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    if f1_prec < 0.95:
        print(
            f"GATE A3 ({mode.upper()}) FAILED: F1 precision {f1_prec:.2%} < 95.00% (see {precision_out})",
            file=sys.stderr,
        )
        return 1

    print(
        f"Exit Gate A3 ({report['audit_tier']}) PASSED: "
        f"F1 precision={f1_prec:.2%}, F2 precision={f2_prec:.2%}, "
        f"weak F2 classes={report['f2']['weak_classes']}"
    )
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify Phase A3 precision gate (human or silver)")
    parser.add_argument("--mode", choices=("human", "silver"), default="human")
    parser.add_argument("--silver-csv", type=Path, default=Path("audit/samples/silver_audit_140.csv"))
    parser.add_argument(
        "--verifier-report",
        type=Path,
        default=Path("audit/phase_a3_silver_verifier_report.md"),
    )
    args = parser.parse_args()
    sys.exit(
        verify_gate_a3(
            mode=args.mode,
            silver_csv=args.silver_csv,
            verifier_report=args.verifier_report,
        )
    )


if __name__ == "__main__":
    main()
