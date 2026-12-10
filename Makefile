export PATH := $(HOME)/.elan/bin:$(PATH)

.PHONY: check-env verify-a verify-b corpus-generate corpus-verify dashboard-build dashboard-test dashboard verify-all

check-env:
	@$(MAKE) -C fr-law-linker check-env
	@$(MAKE) -C fr-law-semantics check-env
	@echo "Environment check PASSED"

verify-a:
	@$(MAKE) -C fr-law-linker a0-verify a1-verify a2-verify a3-verify a4-verify a4-full52

verify-b:
	@$(MAKE) -C fr-law-semantics b0-verify b1-verify b2-verify b3-verify b4-verify b5-verify

corpus-generate:
	@PYTHONPATH=fr-law-linker uv --project fr-law-linker run python -m lean_gen.generate_corpus

corpus-verify:
	@(cd fr-law-corpus && lake build)
	@uv --project fr-law-linker run python fr-law-corpus/scripts/verify_corpus.py

dashboard-build:
	@uv --project fr-law-linker run python dashboard/build_data.py

dashboard-test: dashboard-build
	@PYTHONPATH=. uv --project fr-law-linker run pytest -q dashboard/test_dashboard.py

dashboard: dashboard-build
	@uv --project fr-law-linker run python dashboard/server.py --port 8765

verify-all: verify-a verify-b corpus-verify dashboard-test
	@echo "ALL WORKSPACES, CORPUS & DASHBOARD VERIFIED PASSED"
