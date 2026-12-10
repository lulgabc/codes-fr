"""Verify Lean 4 axiom purity and 100% Soufflé Datalog parity across all 77 texts in fr-law-corpus."""

from __future__ import annotations

import csv
import json
import os
from pathlib import Path
import re
import subprocess
import sys


def _build_env() -> dict[str, str]:
    env = os.environ.copy()
    elan_bin = str(Path.home() / ".elan" / "bin")
    env["PATH"] = f"{elan_bin}:{env.get('PATH', '')}"
    return env


def verify_axioms(corpus_dir: Path, results_dir: Path) -> None:
    proc = subprocess.run(
        ["lake", "env", "lean", "scripts/check_axioms.lean"],
        cwd=str(corpus_dir),
        env=_build_env(),
        text=True,
        capture_output=True,
        check=True,
    )
    out = proc.stdout + ("\n" + proc.stderr if proc.stderr else "")
    (results_dir / "lean_axioms_report.txt").write_text(out.strip() + "\n", encoding="utf-8")

    forbidden = ("sorryAx", "Lean.ofReduceBool", "Lean.trustCompiler")
    for token in forbidden:
        assert token not in out, f"Forbidden axiom/reduction '{token}' found in check_axioms output:\n{out}"

    # Verify all 10 `#print axioms` checks printed cleanly
    checked = [ln for ln in out.splitlines() if "axioms" in ln or "does not depend on any axioms" in ln]
    assert len(checked) >= 10, f"Unexpected check_axioms output:\n{out}"
    print(f"Axiom purity PASSED ({len(checked)} kernel theorems verified; 0 sorryAx, 0 native_decide)")


def verify_datalog_parity(corpus_dir: Path, linker_results: Path) -> None:
    summary = json.loads((corpus_dir / "results" / "lean_corpus_summary.json").read_text(encoding="utf-8"))
    run_meta = json.loads((linker_results / "run_meta.json").read_text(encoding="utf-8"))

    # Global parity assertions
    assert summary["texts_count"] == 77, summary["texts_count"]
    assert summary["active_articles"] == 165470, summary["active_articles"]
    assert summary["internal_dangling"] == run_meta["counts"]["internal_dangling"]
    assert summary["abrogated_targets"] == run_meta["counts"]["abrogated_targets"]
    assert summary["external_missing"] == run_meta["counts"]["external_missing"]

    # Check shard sizes stay under 3 MB
    max_bytes = summary["max_shard_bytes"]
    assert max_bytes < 3_000_000, f"Shard exceeds 3 MB: {max_bytes}"

    # Per-code parity against Soufflé CSVs (for all 77 texts)
    def count_by_code(csv_name: str) -> dict[str, int]:
        counts: dict[str, int] = {}
        with (linker_results / csv_name).open("r", encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                cid = row["src_code_cid"]
                counts[cid] = counts.get(cid, 0) + 1
        return counts

    dl_dang = count_by_code("internal_dangling.csv")
    dl_abrog = count_by_code("abrogated_targets.csv")
    dl_ext = count_by_code("external_missing.csv")

    for code in summary["codes"]:
        cid = code["code_cid"]
        assert code["internal_dangling"] == dl_dang.get(cid, 0), (
            f"internal_dangling mismatch for {cid}: Lean={code['internal_dangling']} vs Soufflé={dl_dang.get(cid, 0)}"
        )
        assert code["abrogated_targets"] == dl_abrog.get(cid, 0), (
            f"abrogated_targets mismatch for {cid}: Lean={code['abrogated_targets']} vs Soufflé={dl_abrog.get(cid, 0)}"
        )
        assert code["external_missing"] == dl_ext.get(cid, 0), (
            f"external_missing mismatch for {cid}: Lean={code['external_missing']} vs Soufflé={dl_ext.get(cid, 0)}"
        )

    print(
        f"77-Code Parity PASSED: "
        f"internal_dangling={summary['internal_dangling']}, "
        f"abrogated_targets={summary['abrogated_targets']}, "
        f"external_missing={summary['external_missing']}, "
        f"def_faults={summary['def_faults']} (max shard {round(max_bytes/1024/1024, 2)} MiB)"
    )


def verify_cite_encodings(corpus_dir: Path) -> None:
    """Verify every `StatutoryArticle` in `FrLawCorpus/Cite.lean` has exact base-256 `encoded` parity with `text`."""
    sys.set_int_max_str_digits(50000)
    src = (corpus_dir / "FrLawCorpus" / "Cite.lean").read_text(encoding="utf-8")
    pattern = re.compile(
        r'def\s+(art_\w+)\s*:\s*StatutoryArticle\s+where\s+'
        r'.*?text\s*:=\s*"((?:[^"\\]|\\.)*)"\s+'
        r'encoded\s*:=\s*⟨(\d+),\s*(\d+)⟩',
        re.S,
    )
    matches = pattern.findall(src)
    assert len(matches) == 10, f"Expected 10 canonical StatutoryArticle records in Cite.lean, got {len(matches)}"
    for name, escaped_txt, blen_s, code_s in matches:
        txt = escaped_txt.replace("\\n", "\n").replace('\\"', '"').replace("\\\\", "\\")
        raw = txt.encode("utf-8")
        assert len(raw) == int(blen_s), f"{name}: byteLen mismatch {len(raw)} vs {blen_s}"
        assert int.from_bytes(raw, "little") == int(code_s), f"{name}: base-256 code mismatch vs text"
    print(f"Cite base-256 parity PASSED ({len(matches)} canonical articles verified)")


def main() -> None:
    root = Path(__file__).resolve().parent.parent.parent
    corpus_dir = root / "fr-law-corpus"
    linker_results = root / "fr-law-linker" / "results" / "datalog"
    verify_axioms(corpus_dir, corpus_dir / "results")
    verify_datalog_parity(corpus_dir, linker_results)
    verify_cite_encodings(corpus_dir)


if __name__ == "__main__":
    main()
