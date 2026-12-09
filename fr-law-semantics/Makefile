export PATH := $(HOME)/.elan/bin:$(PATH)

.PHONY: check-env b0-extract b0-verify b1-verify b2-verify b3-verify b4-verify b5-verify

check-env:
	@command -v uv >/dev/null || (echo "MISSING: uv" && exit 1)
	@uv --version
	@uv run python -c "import sys; assert sys.version_info[:2] == (3, 12), sys.version; print('python:', sys.version.split()[0])"
	@command -v swipl >/dev/null || (echo "MISSING: swipl" && exit 1)
	@swipl --version
	@swipl -g "use_module(library(scasp)), halt."
	@echo "swipl scasp: OK"
	@command -v lean >/dev/null || (echo "MISSING: lean" && exit 1)
	@lean --version
	@command -v lake >/dev/null || (echo "MISSING: lake" && exit 1)
	@lake --version
	@command -v node >/dev/null || (echo "MISSING: node" && exit 1)
	@node --version
	@node -e "import('@socialgouv/modeles-social').then(m => { const rules = m.default || m; const n = Object.keys(rules).length; if (!n) process.exit(1); console.log('@socialgouv/modeles-social rules:', n); })"

b0-extract:
	@uv run python -m audit.extract_slice

b0-verify:
	@uv run python -m audit.verify_gate_b0

b1-verify:
	@swipl -p library=prolog -g "run_tests, halt(0)" -t "halt(1)" prolog/test_severance.pl
	@swipl -p library=prolog -q prolog/cliff_finder.pl
	@test -s results/semantics/prolog_justifications.txt
	@echo "Exit Gate B1 PASSED"

b2-verify:
	@(cd lean && lake build)
	@uv run pytest -q diff/test_boundary_parity.py
	@echo "Exit Gate B2 PASSED"

b3-verify:
	@uv run python -m diff.three_way_diff --count 10000 --seed 20261209
	@uv run python diff/verify_gate_b3.py

b4-verify:
	@(cd lean && lake build && lake env lean scripts/check_axioms.lean > ../results/semantics/lean_axioms_report.txt)
	@uv run python lean/scripts/verify_axioms.py
	@test -s results/semantics/executive_summary.md
	@echo "Exit Gate B4 PASSED"

b5-verify:
	@uv run python -m audit.extract_slice2
	@swipl -p library=prolog -g "run_tests, halt(0)" -t "halt(1)" prolog/test_inaptitude.pl
	@(cd lean && lake build && lake env lean scripts/check_axioms.lean > ../results/semantics/lean_axioms_report.txt)
	@uv run python lean/scripts/verify_axioms.py
	@uv run python -m diff.three_way_inaptitude --count 5000 --seed 20261209
	@echo "Exit Gate B5 PASSED"
