# Reproducibility Guide (`REPRODUCE.md`)

Every figure, theorem, differential test, and fault catalog in `codes-fr` is deterministically reproducible from the official DILA LEGI open-data snapshot locked at **`T0 = 2026-11-08`**.

---

## 1. Authoritative Input Snapshot (`T0 = 2026-11-08`)

Recorded verbatim in [`fr-law-linker/data/raw/snapshot_meta.json`](fr-law-linker/data/raw/snapshot_meta.json):

| Field | Value |
| --- | --- |
| Snapshot date (`t0_date`) | `2026-11-08` |
| Tarball filename | `Freemium_legi_global_20261108-140000.tar.gz` |
| Size (bytes) | `1,260,809,118` |
| SHA-256 | `90c9dc4a0a362943eef055881f00a727ac5d5f08fb9b4ec472e9da6da572bda2` |
| Official source URL | `https://echanges.dila.gouv.fr/OPENDATA/LEGI/Freemium_legi_global_20261108-140000.tar.gz` |

---

## 2. Native Prerequisites (macOS `arm64` / Linux CI)

- **Python 3.12** via `uv` (`uv --project fr-law-linker sync --frozen`, `uv --project fr-law-semantics sync --frozen`)
- **Lean 4.35.0** via `elan` (`leanprover/lean4:v4.35.0`, zero Mathlib dependencies)
- **Soufflé Datalog** (Workspace A corpus & bill CI)
- **SWI-Prolog >= 10** with `library(scasp)` and `library(clpq)` (Workspace B)
- **Node.js >= 22** with `@socialgouv/modeles-social` (`npm ci` inside `fr-law-semantics/`)

Verify your local toolchain:

```sh
make check-env
```

---

## 3. Full Step-by-Step Verification

```sh
# 1. Regenerate 77-code Lean 4 structural shards from local DuckDB (requires snapshot.duckdb)
make corpus-generate

# 2. Build all 77 shards + Cite + Bill + Taxonomy + Mutation, rebuild catalogs, and run zero-trust audit
make corpus-verify

# 3. Run Workspace A, Workspace B, Corpus + Audit, MCP Server tests, and Dashboard API tests
make verify-all

# 4. Run zero-trust Lean 4 static & axiom purity check directly
bash scripts/audit_all.sh       # full local check (91 Lean files, 35+ theorems checked)
bash scripts/audit_all.sh --ci  # lightweight CI subset
```

### AI / MCP & REST API Local Verification

```sh
# Run MCP server protocol & offline fallback tests
PYTHONPATH=. uv --project fr-law-linker run pytest -q tests/test_mcp_server.py

# Start interactive Dashboard & REST API (http://127.0.0.1:8765)
make dashboard
```

---

## 4. What This Project Does NOT Claim (Honest Epistemic Boundaries)

- **No legal advice**: Outputs measure syntactic/structural citation health, deterministic statutory rules in bounded slices, and kernel-checked proofs over `T0 = 2026-11-08`.
- **Wording / typo slips (`wording` family = `0`, `not_yet_automated`)**: Unlike `reference`, `numbering`, `logic`, and `outdated` checks, comprehensive French orthography/numeral-in-words linting across all 165,470 active articles has **not yet** been automated and is explicitly tagged `not_yet_automated` rather than claimed zero.
- **Silver precision vs. French-lawyer gold audit**: Phase A3 precision (`F1 = 100.00%`, `F2 = 91.67%`) was verified via three automated verifier subagent passes (`AUTOMATED_SILVER`), not a certified French lawyer (`human_expert_verified: false`).
- **CI fallback mode**: GitHub Actions runners do not host the 1.26 GB LEGI tarball or `snapshot.duckdb`; `dashboard/corpus_api.py` transparently falls back to curated audited JSON fixtures (`data_mode: "fallback_json"`) while disclosing mode in `_meta_scope`.
