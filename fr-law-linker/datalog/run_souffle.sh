#!/usr/bin/env bash
set -euo pipefail

mkdir -p datalog/facts datalog/out results/datalog
rm -f datalog/out/*.csv

echo "Exporting DuckDB facts to TSV..."
uv run python -m datalog.export_facts

echo "Running Soufflé audit..."
SOUFFLE_SEC=$(uv run python -c "
import subprocess, time
t0 = time.perf_counter()
subprocess.run(['souffle', '-F', 'datalog/facts', '-D', 'datalog/out', 'datalog/audit.dl'], check=True)
dt = time.perf_counter() - t0
print(f'{dt:.4f}')
assert dt < 30.0, f'Souffle exceeded 30s budget: {dt:.2f}s'
")

echo "Soufflé finished in ${SOUFFLE_SEC}s"
uv run python -m datalog.format_reports --souffle-seconds "${SOUFFLE_SEC}"
