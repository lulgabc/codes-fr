"""Verify zero sorryAx, zero Lean.ofReduceBool, and only standard Lean core axioms."""

from __future__ import annotations

from pathlib import Path
import re
import sys

ALLOWED_AXIOMS = {"propext", "Classical.choice", "Quot.sound"}
EXPECTED_THEOREMS = {
    "FrLaw.severance_conflict_free",
    "FrLaw.severance_exhaustive",
    "FrLaw.severance_monotone_exact",
    "FrLaw.severance_monotone_cents",
    "FrLaw.ten_year_boundary_continuous",
    "FrLaw.cliff_7_to_8_witness",
    "FrLaw.macron_2017_reform_non_regressive",
    "FrLaw.macron_2017_strict_gain_9m",
    "FrLaw.macron_2017_strict_gain_60m",
    "FrLaw.inaptitude_conflict_free",
    "FrLaw.inaptitude_exhaustive",
    "FrLaw.inaptitude_dominates_double_standard",
    "FrLaw.inaptitude_waives_8m_cliff_witness",
    "FrLaw.notice_monotone_in_seniority",
}


def verify_axioms(report_path: Path = Path("results/semantics/lean_axioms_report.txt")) -> None:
    text = report_path.read_text(encoding="utf-8")
    assert "sorryAx" not in text, "Forbidden sorryAx found in Lean axioms report!"
    assert "ofReduceBool" not in text, "Forbidden Lean.ofReduceBool (native_decide) found!"

    found: dict[str, list[str]] = {}
    current_thm: str | None = None
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if m := re.match(r"^'?(FrLaw\.[A-Za-z0-9_]+)'?\s+does not depend on any axioms$", line):
            found[m.group(1)] = []
            current_thm = None
        elif m := re.match(r"^'?(FrLaw\.[A-Za-z0-9_]+)'?\s+depends on axioms:\s*\[(.*)\]$", line):
            axs = [a.strip() for a in m.group(2).split(",") if a.strip()]
            found[m.group(1)] = axs
            current_thm = None
        elif m := re.match(r"^'?(FrLaw\.[A-Za-z0-9_]+)'?\s+depends on axioms:$", line):
            current_thm = m.group(1)
            found[current_thm] = []
        elif current_thm is not None:
            found[current_thm].extend(a.strip() for a in line.split() if a.strip())

    missing = EXPECTED_THEOREMS - set(found.keys())
    assert not missing, f"Missing theorems in axiom report: {sorted(missing)} (found={sorted(found.keys())})"

    for thm, axs in sorted(found.items()):
        bad = set(axs) - ALLOWED_AXIOMS
        assert not bad, f"{thm} uses non-standard axioms: {sorted(bad)}"

    print(f"Zero-axiom check PASSED for all {len(found)} theorems.")


if __name__ == "__main__":
    verify_axioms()
