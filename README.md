# Codes-FR: Static Analysis & Formal Verification of French Codified Law

[![Codes-FR Verification CI](https://github.com/lulgabc/codes-fr/actions/workflows/ci.yml/badge.svg)](https://github.com/lulgabc/codes-fr/actions/workflows/ci.yml)

**Codes-FR** is a reproducible dual-workspace computational law system analyzing the complete French codified corpus (**DILA LEGI Open Data**, locked at `T0 = 2026-11-08`) alongside zero-axiom formal verification of *Code du travail* entitlement rules on native macOS `arm64`.

---

## Architecture Overview

```mermaid
flowchart LR
  LEGI["DILA LEGI Snapshot T0=2026-11-08\n(77 texts / 165,470 active articles)"] --> DB["DuckDB Snapshot\n(snapshot.duckdb)"]
  DB --> A2["Workspace A: Soufflé Datalog\n(45,013 dangling / 75 SCCs)"]
  DB --> A3["Workspace A: F1/F2 Recovery\n(AUTOMATED_SILVER)"]
  DB --> A4["Workspace A: Legislative CI\n(Sénat Bill PJL 26-192)"]
  DB --> B0["Workspace B: Audited Slices\n(HUMAN_CHECKPOINT_2)"]
  B0 --> PROLOG["SWI-Prolog\ns(CASP) + CLP(Q)"]
  B0 --> LEAN["Lean 4.35.0\nQRat + DefaultLogic (14 Theorems)"]
  B0 --> ORACLE["@socialgouv/modeles-social\n(Publicodes Oracle)"]
  PROLOG --> DIFF["15,000-Vector 3-Way Diff\n(0 Internal Drift)"]
  LEAN --> DIFF
  ORACLE --> DIFF
  A2 --> UI["Local Web Dashboard\n(http://127.0.0.1:8765)"]
  A4 --> UI
  DIFF --> UI
```

---

## Verified Key Findings & Epistemic Tiers

| Component | Tier | Headline Verified Output |
| --- | --- | --- |
| **Whole-Corpus Datalog Audit** (`fr-law-linker/`) | `DETERMINISTIC_DATALOG` | **77** texts (`76` codes + Constitution), **165,470** T0-active articles, **1,050,212** XML links audited in **1.047 s**: **45,013** `internal_dangling`, **4,287** `abrogated_targets`, **1,074** `hierarchy_debt`, **1,185** `external_missing`, **75** cyclic SCCs (`174` nodes), **49,693** `fault_blame`. |
| **Plain-Text Citation & External Audit** (`A3`) | `AUTOMATED_SILVER` | **251,764** F1 plain-text extractions (**132,495** uncovered by XML); **1,185** F2 classifications. Silver verifier (`seed=20261212`, `human_expert_verified: false`): **F1 = 80/80 (100.00%)**, **F2 = 55/60 (91.67%)** (`UNCLASSIFIED` `4/9` disclosed as weak class). |
| **Pending Bill CI (`PJL 26-192`)** (`A4`) | `DETERMINISTIC_DATALOG_CI` | Full 52-article run (**426** clauses, **29** whole-article ops, **0.5577 s** Soufflé): flagged real Sénat typo **`L. 624-,6`** in `Art. 34 II. 3°` (`ANCHOR_NOT_FOUND`), plus **34** impacted articles across **6** codes (`32` across 4 codes from repealing `CSP L. 1111-24`). |
| **Whole-Corpus Lean 4 Library** (`fr-law-corpus/`) | `KERNEL_VERIFIED_LEAN4` | **All 77 French texts (`165,470` articles)** compiled into importable Lean 4.35 shards (`FrLawCorpus.Gen.*`), kernel-checked via pure `by decide` with **0 `sorryAx` / 0 `native_decide`** and **100.00% bit-for-bit parity** against Soufflé (`45,013` dangling, `4,287` abrogated, `1,185` external missing, plus `132` single-code definition faults across `376` statutory terms). Includes base-256 verbatim quotation anti-drift (`Cite.lean`), kernel Bill Linter (`Bill.lean`), Lexifina-aligned 5-family defect taxonomy (`Taxonomy.lean`), and a **41-mutant / 0-survivor** kernel mutation test suite (`Tests/Mutation.lean`). |
| **3-Way Differential Testing** (`fr-law-semantics/`) | `KERNEL_VERIFIED_LEAN4` | **15,000 / 15,000 (100.00%)** SWI-Prolog `CLP(Q)` == Lean 4 `QRat` parity (`INTERNAL_DRIFT = 0`); **0 eligibility/formula divergences** (`MODEL_BUG = 0`) vs `@socialgouv/modeles-social`, with minor `±1`-cent rounding-order differences (`23` `.5`-cent midpoints + `775` pre-rounding-before-doubling) explained in [`audit/diff_audit.md`](fr-law-semantics/audit/diff_audit.md). |
| **Lean 4 Universal Proofs** (`fr-law-semantics/`) | `KERNEL_VERIFIED_LEAN4` | **14 / 14** semantic theorems (`[propext, Quot.sound]`) + unified **35-theorem Proof Catalog** (`fr-law-corpus/results/theorems_catalog.json`), audited end-to-end by [`scripts/audit_all.sh`](scripts/audit_all.sh). |
| **AI / MCP & REST Interface** (`mcp_server.py`, `dashboard/`) | `LOCAL_FIRST_API` | Zero-dependency read-only stdio MCP server (`8` tools + `2` JSON resources; [`MCP.md`](MCP.md)) + interactive Web Dashboard exposing `/api/codes`, `/api/search`, `/api/taxonomy`, `/api/theorems`, `POST /api/lint-bill`, and 3-engine live evaluator. |

---

## Quickstart

```sh
# 1. Verify local native toolchain (Soufflé, SWI-Prolog, Lean 4, Node, DuckDB, Python 3.12)
make check-env

# 2. Run every verification gate across both workspaces + dashboard API tests
make verify-all

# 3. Launch the interactive Web Dashboard & live 3-engine evaluator
make dashboard
# -> Open http://127.0.0.1:8765
```

---

## Repository Map

- [`fr-law-linker/`](fr-law-linker/README.md): Workspace A — DILA LEGI ETL (`etl/`), Soufflé macro audit (`datalog/`), F1/F2 extractors & silver audit (`analyzers/`), and article-level Bill CI CLI (`bills/`).
- [`fr-law-corpus/`](fr-law-corpus/README.md): Importable Lean 4.35.0 structural library (`Index.lean`, 77 `Gen/C*.lean` shards, `Cite.lean` base-256 anti-drift, `Bill.lean` linter, `Taxonomy.lean`, and `Tests/Mutation.lean`).
- [`fr-law-semantics/`](fr-law-semantics/README.md): Workspace B — Provenance anchoring (`audit/`), SWI-Prolog `s(CASP)+CLP(Q)` models (`prolog/`), Lean 4 `QRat` models & 14 theorems (`lean/`), and 15,000-vector Publicodes 3-way differential suites (`diff/`).
- [`mcp_server.py`](mcp_server.py) & [`MCP.md`](MCP.md): Zero-dependency read-only stdio MCP server + setup guide for Claude Code, Cursor, VS Code, and Codex.
- [`dashboard/`](dashboard/): Pre-aggregator (`build_data.py`), shared read-only corpus API (`corpus_api.py`), live HTTP + 3-engine API (`server.py`), accessible web UI (`static/`), and integration test suite (`test_dashboard.py`).
- [`scripts/audit_all.sh`](scripts/audit_all.sh) & [`scripts/build_catalogs.py`](scripts/build_catalogs.py): Zero-trust Lean static/axiom verifier (`0 sorry`, `0 native_decide`) and machine-readable taxonomy/theorem catalog builder.
- [`docs/WHITEPAPER.md`](docs/WHITEPAPER.md) & [`docs/whitepaper.tex`](docs/whitepaper.tex): Academic technical paper summarizing design, metrics, and formal proofs.
- [`docs/outreach/memo_senat_pjl26_192_fr.md`](docs/outreach/memo_senat_pjl26_192_fr.md): French legislative quality memo for Sénat bill *PJL 26-192* (`L. 624-,6` & 34 cross-code impacts).
- [`REPRODUCE.md`](REPRODUCE.md), [`CITATION.cff`](CITATION.cff), [`Makefile`](Makefile), [`CHANGELOG.md`](CHANGELOG.md), [`LICENSE`](LICENSE), and [`.github/workflows/ci.yml`](.github/workflows/ci.yml).

> **Note on Large Reproducible CSVs**: Three deterministic CSV outputs (`f1_plaintext.csv` 92.7 MB, `fault_blame.csv` 15.3 MB, `internal_dangling.csv` 12.6 MB) are excluded from Git via `.gitignore` and regenerated locally from the DILA LEGI tarball (`make -C fr-law-linker a2-audit a3-run`); all summary JSONs, bill reports, and Lean/Prolog differential vectors remain tracked.
