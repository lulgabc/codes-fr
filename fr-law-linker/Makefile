LIBARCHIVE ?= /opt/homebrew/opt/libarchive/lib/libarchive.13.dylib
export LIBARCHIVE
export PATH := $(HOME)/.elan/bin:$(PATH)

.PHONY: check-env a0-verify a1-pilot a1-verify a2-all a2-audit a2-verify a3-run a3-verify a3-verify-gold a4-run a4-verify a4-full52

check-env:
	@command -v uv >/dev/null || (echo "MISSING: uv" && exit 1)
	@uv --version
	@uv run python -c "import sys; assert sys.version_info[:2] == (3, 12), sys.version; print('python:', sys.version.split()[0])"
	@command -v souffle >/dev/null || (echo "MISSING: souffle" && exit 1)
	@souffle --version | head -n 1
	@uv run python -c "import re, subprocess; out = subprocess.check_output(['souffle', '--version'], text=True); m = re.search(r'(\d+)\.(\d+)', out); assert m and tuple(map(int, m.groups())) >= (2, 4), out"
	@command -v swipl >/dev/null || (echo "MISSING: swipl" && exit 1)
	@swipl --version
	@uv run python -c "import re, subprocess; out = subprocess.check_output(['swipl', '--version'], text=True); m = re.search(r'version (\d+)\.(\d+)', out); assert m and tuple(map(int, m.groups())) >= (9, 2), out"
	@swipl -g "use_module(library(scasp)), halt."
	@echo "swipl scasp: OK"
	@command -v lean >/dev/null || (echo "MISSING: lean" && exit 1)
	@lean --version
	@command -v duckdb >/dev/null || (echo "MISSING: duckdb" && exit 1)
	@duckdb --version
	@command -v sqlite3 >/dev/null || (echo "MISSING: sqlite3" && exit 1)
	@sqlite3 --version
	@command -v node >/dev/null || (echo "MISSING: node" && exit 1)
	@node --version
	@test -f "$(LIBARCHIVE)" || (echo "MISSING LIBARCHIVE: $(LIBARCHIVE)" && exit 1)
	@echo "libarchive: $(LIBARCHIVE)"
	@uv run python -c "import shutil; free_gb = shutil.disk_usage('.').free / (1024**3); print(f'free disk: {free_gb:.1f} GB'); assert free_gb >= 25.0, f'Need >= 25 GB free, got {free_gb:.1f} GB'"

a0-verify:
	@test -f data/raw/manifest.sha256 || (echo "MISSING: data/raw/manifest.sha256" && exit 1)
	@(cd data/raw && shasum -a 256 -c manifest.sha256)
	@test -f data/raw/snapshot_meta.json || (echo "MISSING: data/raw/snapshot_meta.json" && exit 1)
	@uv run python -c "import json; m = json.load(open('data/raw/snapshot_meta.json')); req = {'t0_date', 'tarball_filename', 'sha256', 'source_url', 'downloaded_at_utc'}; missing = req - set(m); assert not missing, f'Missing keys: {missing}'; assert all(m[k] for k in req), 'Empty metadata field'; print('snapshot_meta.json OK:', m['t0_date'], m['tarball_filename'])"
	@test -s data/legi_raw.sqlite || (echo "MISSING or empty: data/legi_raw.sqlite" && exit 1)
	@uv run python -c "import sqlite3; conn = sqlite3.connect('data/legi_raw.sqlite'); cnt = conn.execute('SELECT COUNT(*) FROM articles').fetchone()[0]; assert cnt > 0, 'articles table empty'; print('legi_raw.sqlite articles:', cnt)"
	@test -r audit/upstream_dila_anomalies.txt || (echo "MISSING or unreadable: audit/upstream_dila_anomalies.txt" && exit 1)
	@echo "upstream_dila_anomalies.txt lines: $$(wc -l < audit/upstream_dila_anomalies.txt)"
	@echo "Exit Gate A0 PASSED"

a1-pilot:
	@uv run python -m etl.build_snapshot --pilot

a1-verify:
	@uv run pytest etl/
	@uv run python -m etl.invariants
	@echo "Exit Gate A1 automated checks PASSED"

a2-all:
	@uv run python -m etl.build_snapshot --all

a2-audit:
	@bash datalog/run_souffle.sh

a2-verify:
	@uv run python -m datalog.verify_gate_a2

a3-run:
	@uv run pytest analyzers/
	@uv run python -m analyzers.f1_plaintext
	@uv run python -m analyzers.f2_classify_ext
	@uv run python -m analyzers.sampler --seed 20261212
	@uv run python -m analyzers.silver_audit

a3-verify:
	@uv run pytest analyzers/
	@uv run python -m analyzers.verify_gate_a3 --mode silver

a3-verify-gold:
	@uv run pytest analyzers/
	@uv run python -m analyzers.verify_gate_a3 --mode human

a4-run:
	@uv run pytest bills/
	@uv run python -m bills.parse_bill
	@uv run python -m bills.check_patch

a4-verify:
	@uv run pytest bills/
	@uv run python -m bills.verify_gate_a4

a4-full52:
	@uv run pytest bills/
	@uv run python -m bills.cli --html bills/raw/pjl26-192.html --bill-id SENAT-PJL-26-192-FULL52 --all-articles --out-dir results/bills/full52
