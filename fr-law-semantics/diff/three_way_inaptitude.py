"""5,000-vector 3-way differential verification for Slice 2 (L.1226-14 + L.1234-1)."""

from __future__ import annotations

import argparse
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import sys

from hypothesis import HealthCheck, Phase, given, seed as hyp_seed, settings
from hypothesis import strategies as st

PROLOG_CMD = ["swipl", "-p", "library=prolog", "-q", "prolog/eval_inaptitude_cli.pl"]
LEAN_CMD = ["lean/.lake/build/bin/inaptitude-eval"]
ORACLE_CMD = ["node", "diff/oracle_inaptitude.mjs"]


def _edge_seed_vectors() -> list[dict]:
    edges: list[dict] = []
    for contract in ("CDI", "CDD"):
        for fault in ("NONE", "FAUTE_SIMPLE", "FAUTE_GRAVE", "FAUTE_LOURDE"):
            for abusive in (False, True):
                for elig in (0, 1, 5, 6, 7, 8, 11, 12, 23, 24, 119, 120, 121):
                    svc = max(1, min(12, elig)) if elig > 0 else 1
                    reg3 = 900000
                    bonus3 = 600000 if (elig % 2 == 0) else 0
                    prior = max(0, svc - 3) * 300000
                    edges.append({
                        "contract_type": contract,
                        "fault_level": fault,
                        "abusive_refusal": abusive,
                        "eligibility_months": elig,
                        "calculation_months": elig,
                        "service_months_count": svc,
                        "last_n_months_total_cents": prior + reg3 + bonus3,
                        "last_3m_regular_cents": reg3,
                        "last_3m_annual_bonus_cents": bonus3,
                    })
    # Zero-salary edge vectors
    for elig in (0, 5, 6, 8, 24, 120):
        edges.append({
            "contract_type": "CDI",
            "fault_level": "NONE",
            "abusive_refusal": False,
            "eligibility_months": elig,
            "calculation_months": elig,
            "service_months_count": max(1, min(12, elig)),
            "last_n_months_total_cents": 0,
            "last_3m_regular_cents": 0,
            "last_3m_annual_bonus_cents": 0,
        })
    return edges


@st.composite
def inaptitude_case_strategy(draw: st.DrawFn) -> dict:
    contract = draw(st.sampled_from(["CDI", "CDI", "CDI", "CDD"]))
    fault = draw(st.sampled_from(["NONE", "NONE", "NONE", "FAUTE_SIMPLE", "FAUTE_GRAVE", "FAUTE_LOURDE"]))
    abusive = draw(st.sampled_from([False, False, False, False, True]))
    elig = draw(
        st.one_of(
            st.sampled_from([0, 1, 5, 6, 7, 8, 10, 12, 23, 24, 119, 120, 121]),
            st.integers(min_value=0, max_value=420),
        )
    )
    calc = elig + draw(st.integers(min_value=0, max_value=6))
    svc = max(1, min(12, elig)) if elig > 0 else draw(st.integers(min_value=1, max_value=3))
    reg3 = draw(st.one_of(st.just(0), st.integers(min_value=10000, max_value=5000000)))
    bonus3 = draw(st.one_of(st.just(0), st.integers(min_value=1, max_value=5000000)))
    prior = draw(st.one_of(st.just(0), st.integers(min_value=0, max_value=15000000))) if svc > 3 else 0
    return {
        "contract_type": contract,
        "fault_level": fault,
        "abusive_refusal": abusive,
        "eligibility_months": elig,
        "calculation_months": calc,
        "service_months_count": svc,
        "last_n_months_total_cents": prior + reg3 + bonus3,
        "last_3m_regular_cents": reg3,
        "last_3m_annual_bonus_cents": bonus3,
    }


def generate_vectors(target_count: int = 5000, seed: int = 20261209) -> list[dict]:
    vectors = _edge_seed_vectors()
    need = max(0, target_count - len(vectors))
    if need > 0:
        collected: list[dict] = []

        @hyp_seed(seed)
        @settings(
            max_examples=need,
            database=None,
            phases=[Phase.generate],
            suppress_health_check=list(HealthCheck),
        )
        @given(inaptitude_case_strategy())
        def _collect(case: dict) -> None:
            collected.append(case)

        _collect()
        vectors.extend(collected)
    return vectors[:target_count]


def _run_stream(cmd: list[str], vectors: list[dict]) -> list[dict]:
    payload = "\n".join(json.dumps(v) for v in vectors) + "\n"
    proc = subprocess.run(cmd, input=payload, text=True, capture_output=True, check=True)
    out = [json.loads(line) for line in proc.stdout.strip().splitlines()]
    assert len(out) == len(vectors), f"{cmd}: expected {len(vectors)} outputs, got {len(out)}"
    return out


def run_inaptitude_diff(
    count: int = 5000,
    seed: int = 20261209,
    report_path: Path = Path("results/semantics/inaptitude_diff_report.json"),
) -> int:
    vectors = generate_vectors(target_count=count, seed=seed)
    prolog_out = _run_stream(PROLOG_CMD, vectors)
    lean_out = _run_stream(LEAN_CMD, vectors)
    oracle_out = _run_stream(ORACLE_CMD, vectors)

    internal_drifts: list[dict] = []
    oracle_status_diffs: list[dict] = []
    oracle_notice_diffs: list[dict] = []
    oracle_non_rounding_bugs: list[dict] = []
    oracle_pre_rounding_2x_count = 0
    oracle_pre_rounding_plus_float_count = 0
    in_scope_total = 0
    notice_in_scope_total = 0
    oracle_diff_hist: Counter[int] = Counter()

    for idx, (vec, p, l, o) in enumerate(zip(vectors, prolog_out, lean_out, oracle_out)):
        if p != l:
            internal_drifts.append({"index": idx, "input": vec, "prolog": p, "lean": l})
            continue

        if o["notice_scope"] == "IN_SCOPE":
            notice_in_scope_total += 1
            if p["notice_months"] != o["notice_months"]:
                oracle_notice_diffs.append({"index": idx, "input": vec, "dual": p, "oracle": o})

        if o["oracle_scope"] != "IN_SCOPE":
            continue

        in_scope_total += 1
        if p["status"] != o["status"]:
            oracle_status_diffs.append({"index": idx, "input": vec, "dual": p, "oracle": o})
            continue

        if p["status"] == "eligible" and p["cents_half_up"] != o["cents_float_round"]:
            diff = o["cents_float_round"] - p["cents_half_up"]
            oracle_diff_hist[diff] += 1
            base_f = Fraction(p["exact_num"], 2 * p["exact_den"])
            base_pre_round = (2 * base_f.numerator + base_f.denominator) // (2 * base_f.denominator)
            base_is_half = (base_f.denominator == 2 and base_f.numerator % 2 == 1)
            if o["cents_float_round"] == 2 * base_pre_round:
                oracle_pre_rounding_2x_count += 1
            elif base_is_half and o["cents_float_round"] == 2 * (base_pre_round - 1):
                oracle_pre_rounding_plus_float_count += 1
            else:
                oracle_non_rounding_bugs.append({"index": idx, "input": vec, "dual": p, "oracle": o, "diff": diff})

    report = {
        "slice": "L.1226-14 + L.1234-1 + L.1234-5",
        "seed": seed,
        "total_vectors": len(vectors),
        "internal_drift_count": len(internal_drifts),
        "internal_exact_match_rate": round((len(vectors) - len(internal_drifts)) / len(vectors), 6),
        "oracle_in_scope_vectors": in_scope_total,
        "oracle_notice_in_scope_vectors": notice_in_scope_total,
        "oracle_status_divergences": len(oracle_status_diffs),
        "oracle_notice_divergences": len(oracle_notice_diffs),
        "oracle_pre_rounding_before_double_count": oracle_pre_rounding_2x_count,
        "oracle_pre_rounding_plus_float_count": oracle_pre_rounding_plus_float_count,
        "oracle_model_bug_count": len(oracle_non_rounding_bugs) + len(oracle_status_diffs) + len(oracle_notice_diffs),
        "oracle_cent_diff_histogram": {str(k): v for k, v in sorted(oracle_diff_hist.items())},
        "sample_status_diffs": oracle_status_diffs[:5],
        "sample_model_bugs": oracle_non_rounding_bugs[:5],
        "sample_internal_drifts": internal_drifts[:5],
    }

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({
        k: report[k]
        for k in (
            "total_vectors",
            "internal_drift_count",
            "oracle_in_scope_vectors",
            "oracle_notice_in_scope_vectors",
            "oracle_status_divergences",
            "oracle_notice_divergences",
            "oracle_pre_rounding_before_double_count",
            "oracle_pre_rounding_plus_float_count",
            "oracle_model_bug_count",
        )
    }, indent=2))

    if report["internal_drift_count"] > 0 or report["oracle_model_bug_count"] > 0:
        return 1
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Run 3-way differential verification for Slice 2")
    parser.add_argument("--count", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=20261209)
    parser.add_argument("--report", type=Path, default=Path("results/semantics/inaptitude_diff_report.json"))
    args = parser.parse_args()
    sys.exit(run_inaptitude_diff(args.count, args.seed, args.report))


if __name__ == "__main__":
    main()
