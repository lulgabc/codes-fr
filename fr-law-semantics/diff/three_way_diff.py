"""Three-way differential verification over 10,000 Hypothesis vectors (Prolog vs Lean 4 vs @socialgouv/modeles-social)."""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys

from hypothesis import HealthCheck, Phase, given, seed as hyp_seed, settings
from hypothesis import strategies as st

PROLOG_CMD = ["swipl", "-p", "library=prolog", "-q", "prolog/eval_cli.pl"]
LEAN_CMD = ["lean/.lake/build/bin/severance-eval"]
ORACLE_CMD = ["node", "diff/oracle_publicodes.mjs"]


def _edge_seed_vectors() -> list[dict]:
    """Explicit statutory corner cases before random Hypothesis fill."""
    edges: list[dict] = []
    for contract in ("CDI", "CDD"):
        for fault in ("NONE", "FAUTE_SIMPLE", "FAUTE_GRAVE", "FAUTE_LOURDE"):
            for elig in (0, 1, 7, 8, 9, 10, 11, 12, 119, 120, 121, 240):
                for calc_delta in (0, 2):
                    calc = elig + calc_delta
                    svc = max(1, min(12, elig)) if elig > 0 else 1
                    reg3 = 900000
                    bonus3 = 600000 if (elig % 2 == 0) else 0
                    prior = max(0, svc - 3) * 300000
                    edges.append({
                        "contract_type": contract,
                        "fault_level": fault,
                        "eligibility_months": elig,
                        "calculation_months": calc,
                        "service_months_count": svc,
                        "last_n_months_total_cents": prior + reg3 + bonus3,
                        "last_3m_regular_cents": reg3,
                        "last_3m_annual_bonus_cents": bonus3,
                    })
    # Zero-wage and extreme bonus spike vectors
    for elig in (7, 8, 10, 12, 120, 125):
        svc = min(12, elig)
        edges.append({
            "contract_type": "CDI",
            "fault_level": "NONE",
            "eligibility_months": elig,
            "calculation_months": elig,
            "service_months_count": svc,
            "last_n_months_total_cents": 0,
            "last_3m_regular_cents": 0,
            "last_3m_annual_bonus_cents": 0,
        })
        edges.append({
            "contract_type": "CDI",
            "fault_level": "NONE",
            "eligibility_months": elig,
            "calculation_months": elig + 1,
            "service_months_count": svc,
            "last_n_months_total_cents": 3000000,
            "last_3m_regular_cents": 600000,
            "last_3m_annual_bonus_cents": 2400000,
        })
    return edges


@st.composite
def employee_case_strategy(draw: st.DrawFn) -> dict:
    contract = draw(st.sampled_from(["CDI", "CDI", "CDI", "CDD"]))
    fault = draw(st.sampled_from(["NONE", "NONE", "NONE", "FAUTE_SIMPLE", "FAUTE_GRAVE", "FAUTE_LOURDE"]))
    elig = draw(
        st.one_of(
            st.sampled_from([0, 7, 8, 9, 10, 11, 12, 119, 120, 121]),
            st.integers(min_value=0, max_value=480),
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
        "eligibility_months": elig,
        "calculation_months": calc,
        "service_months_count": svc,
        "last_n_months_total_cents": prior + reg3 + bonus3,
        "last_3m_regular_cents": reg3,
        "last_3m_annual_bonus_cents": bonus3,
    }


def generate_vectors(target_count: int = 10000, seed: int = 20261209) -> list[dict]:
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
        @given(employee_case_strategy())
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


def run_three_way_diff(
    count: int = 10000,
    seed: int = 20261209,
    vectors_path: Path = Path("results/semantics/diff_vectors_10k.jsonl"),
    report_path: Path = Path("results/semantics/three_way_diff_report.json"),
) -> int:
    vectors_path.parent.mkdir(parents=True, exist_ok=True)
    vectors = generate_vectors(target_count=count, seed=seed)
    with vectors_path.open("w", encoding="utf-8") as fh:
        for v in vectors:
            fh.write(json.dumps(v) + "\n")

    prolog_out = _run_stream(PROLOG_CMD, vectors)
    lean_out = _run_stream(LEAN_CMD, vectors)
    oracle_out = _run_stream(ORACLE_CMD, vectors)

    internal_drifts: list[dict] = []
    oracle_status_diffs: list[dict] = []
    oracle_cent_diffs: list[dict] = []
    oracle_diff_hist: Counter[int] = Counter()

    for idx, (vec, p, l, o) in enumerate(zip(vectors, prolog_out, lean_out, oracle_out)):
        if p != l:
            internal_drifts.append({"index": idx, "input": vec, "prolog": p, "lean": l})
            continue
        if p["status"] != o["status"]:
            oracle_status_diffs.append({"index": idx, "input": vec, "dual": p, "oracle": o})
            continue
        if p["status"] == "eligible" and p["cents_half_up"] != o["cents_float_round"]:
            diff = o["cents_float_round"] - p["cents_half_up"]
            oracle_diff_hist[diff] += 1
            if len(oracle_cent_diffs) < 30:
                oracle_cent_diffs.append({
                    "index": idx,
                    "input": vec,
                    "dual": p,
                    "oracle": o,
                    "diff_cents": diff,
                })

    report = {
        "seed": seed,
        "total_vectors": len(vectors),
        "prolog_lean_exact_matches": len(vectors) - len(internal_drifts),
        "internal_drift_count": len(internal_drifts),
        "internal_drifts_sample": internal_drifts[:10],
        "oracle_status_diff_count": len(oracle_status_diffs),
        "oracle_status_diffs_sample": oracle_status_diffs[:20],
        "oracle_cent_diff_count": sum(oracle_diff_hist.values()),
        "oracle_cent_diff_histogram": {str(k): v for k, v in sorted(oracle_diff_hist.items())},
        "oracle_cent_diffs_sample": oracle_cent_diffs[:15],
    }
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        k: report[k]
        for k in (
            "total_vectors",
            "prolog_lean_exact_matches",
            "internal_drift_count",
            "oracle_status_diff_count",
            "oracle_cent_diff_count",
            "oracle_cent_diff_histogram",
        )
    }, indent=2))

    if internal_drifts:
        print(f"INTERNAL_DRIFT DETECTED: {len(internal_drifts)} cases!", file=sys.stderr)
        return 1
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Run 10,000-vector 3-way differential verification")
    parser.add_argument("--count", type=int, default=10000)
    parser.add_argument("--seed", type=int, default=20261209)
    args = parser.parse_args()
    sys.exit(run_three_way_diff(count=args.count, seed=args.seed))


if __name__ == "__main__":
    main()
