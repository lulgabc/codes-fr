"""Boundary parity tests ensuring Lean 4 `severance-eval` and Prolog `eval_cli.pl` match 100%."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess

import pytest

PROLOG_CLI = ["swipl", "-p", "library=prolog", "-q", "prolog/eval_cli.pl"]
LEAN_CLI = ["lean/.lake/build/bin/severance-eval"]

BOUNDARY_CASES = [
    ("0m", {"contract_type": "CDI", "fault_level": "NONE", "eligibility_months": 0, "calculation_months": 0, "service_months_count": 1, "last_n_months_total_cents": 300000, "last_3m_regular_cents": 300000, "last_3m_annual_bonus_cents": 0}, "ineligible", "INSUFFICIENT_SENIORITY", 0, 1, 0),
    ("7m", {"contract_type": "CDI", "fault_level": "NONE", "eligibility_months": 7, "calculation_months": 7, "service_months_count": 7, "last_n_months_total_cents": 2100000, "last_3m_regular_cents": 900000, "last_3m_annual_bonus_cents": 0}, "ineligible", "INSUFFICIENT_SENIORITY", 0, 1, 0),
    ("8m", {"contract_type": "CDI", "fault_level": "NONE", "eligibility_months": 8, "calculation_months": 8, "service_months_count": 8, "last_n_months_total_cents": 2400000, "last_3m_regular_cents": 900000, "last_3m_annual_bonus_cents": 0}, "eligible", "OK", 50000, 1, 50000),
    ("10m_sub12", {"contract_type": "CDI", "fault_level": "NONE", "eligibility_months": 10, "calculation_months": 10, "service_months_count": 10, "last_n_months_total_cents": 3000000, "last_3m_regular_cents": 600000, "last_3m_annual_bonus_cents": 0}, "eligible", "OK", 62500, 1, 62500),
    ("120m_10y", {"contract_type": "CDI", "fault_level": "NONE", "eligibility_months": 120, "calculation_months": 120, "service_months_count": 12, "last_n_months_total_cents": 3600000, "last_3m_regular_cents": 900000, "last_3m_annual_bonus_cents": 0}, "eligible", "OK", 750000, 1, 750000),
    ("125m_10y5m", {"contract_type": "CDI", "fault_level": "NONE", "eligibility_months": 125, "calculation_months": 125, "service_months_count": 12, "last_n_months_total_cents": 3600000, "last_3m_regular_cents": 900000, "last_3m_annual_bonus_cents": 0}, "eligible", "OK", 2375000, 3, 791667),
    ("faute_grave", {"contract_type": "CDI", "fault_level": "FAUTE_GRAVE", "eligibility_months": 60, "calculation_months": 60, "service_months_count": 12, "last_n_months_total_cents": 3600000, "last_3m_regular_cents": 900000, "last_3m_annual_bonus_cents": 0}, "ineligible", "FAUTE_GRAVE", 0, 1, 0),
    ("faute_lourde", {"contract_type": "CDI", "fault_level": "FAUTE_LOURDE", "eligibility_months": 120, "calculation_months": 120, "service_months_count": 12, "last_n_months_total_cents": 3600000, "last_3m_regular_cents": 900000, "last_3m_annual_bonus_cents": 0}, "ineligible", "FAUTE_LOURDE", 0, 1, 0),
    ("cdd", {"contract_type": "CDD", "fault_level": "NONE", "eligibility_months": 24, "calculation_months": 24, "service_months_count": 12, "last_n_months_total_cents": 3600000, "last_3m_regular_cents": 900000, "last_3m_annual_bonus_cents": 0}, "ineligible", "NON_CDI", 0, 1, 0),
    ("bonus_3m_prorata", {"contract_type": "CDI", "fault_level": "NONE", "eligibility_months": 48, "calculation_months": 48, "service_months_count": 12, "last_n_months_total_cents": 2400000, "last_3m_regular_cents": 600000, "last_3m_annual_bonus_cents": 1200000}, "eligible", "OK", 300000, 1, 300000),
    ("dual_seniority", {"contract_type": "CDI", "fault_level": "NONE", "eligibility_months": 8, "calculation_months": 10, "service_months_count": 8, "last_n_months_total_cents": 2400000, "last_3m_regular_cents": 900000, "last_3m_annual_bonus_cents": 0}, "eligible", "OK", 62500, 1, 62500),
]


def _run_batch(cmd: list[str], cases: list[dict]) -> list[dict]:
    ndjson = "\n".join(json.dumps(c) for c in cases) + "\n"
    proc = subprocess.run(cmd, input=ndjson, text=True, capture_output=True, check=True)
    return [json.loads(line) for line in proc.stdout.strip().splitlines()]


def test_lean_and_prolog_boundary_parity() -> None:
    cases = [c[1] for c in BOUNDARY_CASES]
    p_res = _run_batch(PROLOG_CLI, cases)
    l_res = _run_batch(LEAN_CLI, cases)
    assert len(p_res) == len(BOUNDARY_CASES)
    assert len(l_res) == len(BOUNDARY_CASES)

    for (name, _, exp_status, exp_reason, exp_num, exp_den, exp_cents), p, l in zip(
        BOUNDARY_CASES, p_res, l_res
    ):
        assert p == l, f"{name}: Prolog {p} != Lean {l}"
        assert p["status"] == exp_status, f"{name}: status {p}"
        assert p["reason"] == exp_reason, f"{name}: reason {p}"
        assert p["exact_num"] == exp_num, f"{name}: exact_num {p}"
        assert p["exact_den"] == exp_den, f"{name}: exact_den {p}"
        assert p["cents_half_up"] == exp_cents, f"{name}: cents {p}"
