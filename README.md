**English** | [中文](README.zh-CN.md) | [Français](README.fr.md)

# Codes-FR: Static Analysis & Formal Verification of French Codified Law

[![Codes-FR Verification CI](https://github.com/lulgabc/codes-fr/actions/workflows/ci.yml/badge.svg)](https://github.com/lulgabc/codes-fr/actions/workflows/ci.yml)
![Lean 4.35.0](https://img.shields.io/badge/Lean-4.35.0-blue)
![License MIT](https://img.shields.io/badge/License-MIT-green)

**Codes-FR** is a deterministic, zero-trust computational law engineering suite analyzing the entire consolidated corpus of active French codified legislation (**DILA LEGI Open Data**, locked at **`T0 = 2026-11-08`**: `77` active texts, `165,470` active articles, `1,050,212` XML citation edges), paired with formal mathematical proofs in **Lean 4.35.0**, logic-programming verification in **SWI-Prolog**, and **15,000-vector** 3-way differential testing against **Publicodes (`@socialgouv/modeles-social`)**.

> [!NOTE]
> Every headline claim carries an explicit epistemic provenance tag (`KERNEL_VERIFIED_LEAN4`, `DETERMINISTIC_DATALOG`, `DIFFERENTIAL_ORACLE`, `AUTOMATED_SILVER`, or `not_yet_automated`) so machine-checked guarantees are never blurred with heuristics. This project is technical research and software tooling, not legal advice.

---

## 1. Project Composition & Architecture

Rather than treating French law solely as text for RAG or as an isolated toy snippet, **Codes-FR** is organized into four tightly coupled layers running from the raw official DILA archive down to AI/REST developer interfaces:

```mermaid
flowchart LR
  LEGI["DILA LEGI Snapshot T0 2026-11-08 (77 texts / 165,470 active articles)"] --> DB["DuckDB Snapshot (snapshot.duckdb)"]
  DB --> WSA["1. Workspace A: fr-law-linker (Souffle Datalog + F1/F2 + Bill CI)"]
  DB --> CORPUS["2. Whole-Corpus Lean 4: fr-law-corpus (77 Shards + Cite + Bill + Mutation)"]
  DB --> WSB["3. Workspace B: fr-law-semantics (Prolog + Lean 4 QRat + Publicodes)"]
  WSA --> CAT["Catalogs & Audit (build_catalogs.py + audit_all.sh)"]
  CORPUS --> CAT
  WSB --> CAT
  CAT --> UI["4a. Local Web Dashboard & REST API (dashboard/)"]
  CAT --> MCP["4b. Zero-Dependency MCP Server (mcp_server.py)"]
```

### Detailed Module Breakdown

| Layer / Directory | Role in the Project | Core Engines & Technologies | Verified Scope & Output |
| --- | --- | --- | --- |
| **1. [`fr-law-linker/`](fr-law-linker/README.md)** *(Workspace A — Corpus ETL, Datalog Audit & Legislative CI)* | Ingests the raw 1.26 GB DILA LEGI tarball into a normalized SQLite/DuckDB `T0` snapshot; runs declarative static analysis across all codes; extracts unlinked plain-text citations (`F1`/`F2`); runs pre-enactment lint checks on pending parliamentary bills (*Sénat PJL 26-192*). | DuckDB, SQLite, **Soufflé Datalog**, Python 3.12 (`uv`), deterministic silver verifier (`AUTOMATED_SILVER`) | Audits `77` active texts & `1,050,212` XML links in `1.047 s`; runs `426`-clause bill CI (`L1`/`L2`/`L3` blast radius) in `~0.5 s`. |
| **2. [`fr-law-corpus/`](fr-law-corpus/README.md)** *(Whole-Corpus Importable Lean 4 Library)* | Translates all `77` active texts (`76` codes + 1958 Constitution) into importable `FrLawCorpus.Gen.C01..C77_*` Lean 4.35 shards (each `< 3 MB`, generated deterministically by [`generate_corpus.py`](fr-law-linker/lean_gen/generate_corpus.py)); verifies reference resolution, statutory definition scope, verbatim text anchors, hypothetical bill repeals, and kernel mutation resistance. | **Lean 4.35.0** (zero Mathlib), $O(\log N)$ balanced `NatTree`, Base-256 GMP integer text encoding (`EncodedText`), `by decide` / `by decide +kernel` | `100.00%` bit-for-bit parity with Soufflé (`45,013` dangling, `4,287` abrogated, `1,185` external missing, `132` def faults); `10` verbatim `Says` anchors; `41` kernel mutants / `0` survivors. |
| **3. [`fr-law-semantics/`](fr-law-semantics/README.md)** *(Workspace B — Executable Semantics & Universal Proofs)* | Formalizes concrete statutory calculation slices of the *Code du travail* — ordinary severance (`L. 1234-9` / `R. 1234-1..4`) and occupational inaptitude (`L. 1226-14` / `L. 1234-1` / `L. 1234-5`) — anchored to exact statutory spans, across three independent execution engines and universal universal-quantifier theorems. | **SWI-Prolog** (`s(CASP)` + `CLP(Q)`), **Lean 4** (`QRat` + Catala-style `DefaultLogic`), **Node.js** (`@socialgouv/modeles-social` Publicodes oracle) | `14 / 14` universal theorems (`[propext, Quot.sound]`); `15,000 / 15,000` (`10k + 5k`) exact parity between Prolog and Lean 4; `0 MODEL_BUG` vs Publicodes. |
| **4a. [`dashboard/`](dashboard/) & [GitHub Pages](https://lulgabc.github.io/codes-fr/)** *(Web Audit UI, Three.js 3D Atlas & REST API)* | Aggregates workspace artifacts into a local-first web application (`index.html`, `app.js`, **Three.js `atlas3d.js`**, offline [`data.json`](dashboard/static/data.json)) backed by an HTTP server ([`server.py`](dashboard/server.py)) sharing read-only logic in [`corpus_api.py`](dashboard/corpus_api.py), plus automated standalone **GitHub Pages** builds ([`build_pages.py`](scripts/build_pages.py)). | Python HTTP server (`127.0.0.1:8765`), vendored **Three.js r187** (77-code citation galaxy & 3D proof surfaces), client BigInt fallback for GitHub Pages | Exposes `GET /api/codes`, `/api/search`, `/api/taxonomy`, `/api/theorems`, `/api/article/:id`, `POST /api/lint-bill`, 3-engine evaluators, and Tab 5 **3D Atlas**. |
| **4b. [`mcp_server.py`](mcp_server.py) & [`MCP.md`](MCP.md)** *(AI-Native Stdio MCP Server)* | Exposes verified French law lookup, citation graphs, 5-family defect taxonomy, unified 35-theorem proof catalog, bill abrogation linter, and 3-engine labor-law evaluators to Claude Code, Cursor, VS Code, and Codex. | Python 3 stdlib newline-delimited JSON-RPC 2.0 (uses DuckDB locally, automatic JSON fallback in CI) | `8` read-only tools + `2` JSON resources (`codes-fr://taxonomy`, `codes-fr://theorems`); mandatory `_meta_scope` on every reply. |
| **5. [`scripts/`](scripts/) & [`docs/`](docs/WHITEPAPER.md)** *(Zero-Trust Auditing & Academic Outputs)* | Builds unified machine-readable catalogs ([`build_catalogs.py`](scripts/build_catalogs.py)), enforces a static ban on `sorry`/`native_decide`/custom axioms across all `91` Lean files ([`audit_all.sh`](scripts/audit_all.sh)), and publishes the whitepaper and Sénat legislative memo. | Bash, Python 3.12, Lean 4 kernel `#print axioms`, LaTeX ([`whitepaper.tex`](docs/whitepaper.tex)) | Checks all `91` Lean files & all `35` indexed theorems; documents real drafting defects in Sénat bill *PJL 26-192* ([`memo_senat_pjl26_192_fr.md`](docs/outreach/memo_senat_pjl26_192_fr.md)). |

---

## 2. Core Formal Verification Capabilities (Inside `fr-law-corpus/` & `fr-law-semantics/`)

- **77-Code Kernel Structural Parity (`FrLawCorpus.lean`)**: Verifies all `77` active French texts (`165,470` articles) purely via `by decide` inside Lean's kernel without Mathlib, matching Soufflé counts bit-for-bit.
- **Base-256 GMP Verbatim Anti-Drift ([`Cite.lean`](fr-law-corpus/FrLawCorpus/Cite.lean))**: Encodes full French UTF-8 statutory articles into little-endian natural numbers (`EncodedText`) so `hasBytesAt` reduces substring checks to arithmetic (`(code / 256^bytePos) % 256^len`) in `0.36 s` — proving `Says` anchors across *Code du travail* (`L. 1234-9`, `R. 1234-1..4`, `L. 1226-14`, `L. 1234-1`, `L. 1234-5`) and the **1958 Constitution** (`Art. 1`, `Art. 34`, `Art. 89`) plus active `T0` validity (`20261108`).
- **Kernel Bill Patch & Entrenchment Linter ([`Bill.lean`](fr-law-corpus/FrLawCorpus/Bill.lean))**: Models `abrogate` / `create` / `retargetRef` operations and proves in Lean's kernel that repealing constitutional provisions triggers incoming broken-reference diagnostics and Art. 1 / Art. 89 eternity-clause flags (*forme républicaine du Gouvernement*).
- **Zero-Survivor Kernel Mutation Suite ([`Mutation.lean`](fr-law-corpus/FrLawCorpus/Tests/Mutation.lean))**: Injects `41` systematic corruptions across `NatTree` lookups, cross-code CIDs, `DefRef` scopes, and all `10` verbatim `Cite` anchors (`typoFirstByte` + `shiftBytePos`) and proves **0 surviving mutants**.

---

## 3. Verified Key Findings & 5-Family Defect Taxonomy

### Pipeline Summary by Workspace & Epistemic Tier

| Component | Tier | Headline Verified Output |
| --- | --- | --- |
| **Whole-Corpus Datalog Audit** (`fr-law-linker/`) | `DETERMINISTIC_DATALOG` | **77** texts (`76` codes + Constitution), **165,470** T0-active articles, **1,050,212** XML links audited in **1.047 s**: **45,013** `internal_dangling`, **4,287** `abrogated_targets`, **1,074** `hierarchy_debt`, **1,185** `external_missing`, **75** cyclic SCCs (`174` nodes), **49,693** `fault_blame`. |
| **Plain-Text Citation & External Audit** (`A3`) | `AUTOMATED_SILVER` | **251,764** F1 plain-text extractions (**132,495** uncovered by XML); **1,185** F2 classifications. Silver verifier (`seed=20261212`, `human_expert_verified: false`): **F1 = 80/80 (100.00%)**, **F2 = 55/60 (91.67%)** (`UNCLASSIFIED` `4/9` disclosed as weak class). |
| **Pending Bill CI (`PJL 26-192`)** (`A4`) | `DETERMINISTIC_DATALOG` | Full 52-article run (**426** clauses, **29** whole-article ops, `~0.5 s` Soufflé): flagged real Sénat typo **`L. 624-,6`** in `Art. 34 II. 3°` (`ANCHOR_NOT_FOUND`), plus **34** impacted articles across **6** codes (`32` across 4 codes from repealing `CSP L. 1111-24`). |
| **Whole-Corpus Lean 4 Library** (`fr-law-corpus/`) | `KERNEL_VERIFIED_LEAN4` | **77** shards compiled (`0 sorryAx` / `0 native_decide`), matching Soufflé bit-for-bit (`45,013` dangling, `4,287` abrogated, `1,185` external missing), plus `132` single-code definition leaks across `376` statutory terms, `10` verbatim `Says` proofs, and `41 / 41` mutation kills. |
| **3-Way Differential Testing** (`fr-law-semantics/`) | `DIFFERENTIAL_ORACLE` | **15,000 / 15,000 (100.00%)** SWI-Prolog `CLP(Q)` == Lean 4 `QRat` parity (`INTERNAL_DRIFT = 0`); **0** `MODEL_BUG` vs `@socialgouv/modeles-social`, surfacing `23` half-cent IEEE-754 float diffs (Slice 1) and `775` pre-rounding-before-doubling diffs (`766 + 9`, Slice 2) documented in [`audit/diff_audit.md`](fr-law-semantics/audit/diff_audit.md). |
| **Universal Proofs & Unified Catalog** | `KERNEL_VERIFIED_LEAN4` | **14** semantic theorems (`[propext, Quot.sound]`, including 2017 Macron reform non-regression & `L. 1226-14` >= 2x dominance) + **21** corpus theorems indexed in [`theorems_catalog.json`](fr-law-corpus/results/theorems_catalog.json) (`35` total) and audited by [`scripts/audit_all.sh`](scripts/audit_all.sh). |

### Lexifina-Aligned 5-Family Taxonomy (`52,567` Audited Items in [`fault_taxonomy.json`](fr-law-corpus/results/fault_taxonomy.json))

| Family | Count | Epistemic Tier | Breakdown |
| --- | ---: | --- | --- |
| **`reference`** | `46,330` | `kernel_proved` | `45,013` internal dangling + `1,185` unindexed external missing + `132` cross-code statutory definition scope leaks |
| **`outdated`** | `5,301` | `kernel_proved` / `datalog_mechanical` | `4,287` active links pointing into `ABROGE`/`PERIME` targets (`kernel_proved`) + `1,014` regulatory (`R`/`D`/`A`) hierarchy links to abrogated laws |
| **`logic`** | `933` | `datalog_mechanical` / `differential_oracle` | `75` mutual citation SCC cycles + `60` statute-to-regulation hierarchy inversions + `23` Slice 1 IEEE-754 diffs + `775` Slice 2 pre-rounding diffs (`766 + 9`) |
| **`numbering`** | `3` | `datalog_mechanical` | `3` duplicate canonical article number groups active at `T0` |
| **`wording`** | `0` | `not_yet_automated` | **Explicit honest boundary**: prose typo/agreement linting across all `165,470` active French articles has not yet been automated |

---

## 4. Quickstart & AI / MCP Integration

```sh
# 1. Check local native toolchain (Soufflé, SWI-Prolog, Lean 4.35, Node, DuckDB, Python 3.12)
make check-env

# 2. Run all verification gates (Workspace A + Workspace B + 77-Code Lean Corpus + Audit + MCP + Dashboard API)
make verify-all

# 3. Run zero-trust static & #print axioms verification across all 91 Lean files
bash scripts/audit_all.sh       # full local mode
bash scripts/audit_all.sh --ci  # lightweight CI subset

# 4. Launch Web Dashboard & REST API (http://127.0.0.1:8765)
make dashboard
```

### Connect an AI Coding Agent via MCP ([`MCP.md`](MCP.md))

```sh
# Claude Code (strictly read-only stdio MCP server; works with DuckDB locally or fallback JSON in minimal clones)
claude mcp add --transport stdio codes-fr -- python3 "/path/to/codes-fr/mcp_server.py"
```

Exposed MCP tools: `list_codes`, `search_articles`, `get_article`, `get_article_citations`, `get_fault_taxonomy`, `list_theorems`, `lint_bill_abrogations`, `eval_labor_law`.

---

## 5. Honest Epistemic Boundaries & Reproducibility

- **Frozen Snapshot**: Metrics reflect DILA LEGI archive [`Freemium_legi_global_20261108-140000.tar.gz`](fr-law-linker/data/raw/snapshot_meta.json) (`1,260,809,118` bytes, SHA-256 `90c9dc4a0a362943eef055881f00a727ac5d5f08fb9b4ec472e9da6da572bda2`) at `T0 = 2026-11-08`.
- **Reproducible Binary Exclusion**: Heavy generated files (`snapshot.duckdb`, `legi_raw.sqlite`, `fr-law-corpus/.lake/`, and three CSVs: `f1_plaintext.csv` 92.7 MB, `fault_blame.csv` 15.3 MB, `internal_dangling.csv` 12.6 MB) are excluded via [`.gitignore`](.gitignore) and regenerated locally. In CI / minimal clones without DBs, [`corpus_api.py`](dashboard/corpus_api.py) switches automatically to `data_mode: "fallback_json"`.
- **Step-by-step Reproduction**: See [`REPRODUCE.md`](REPRODUCE.md).

---

## 6. Repository Map, Citation & License

- [`fr-law-linker/`](fr-law-linker/README.md) — Workspace A (ETL, Soufflé macro audit, F1/F2 extractors, bill CI CLI, Lean generator [`lean_gen/`](fr-law-linker/lean_gen/generate_corpus.py)).
- [`fr-law-corpus/`](fr-law-corpus/README.md) — Importable Lean 4.35 library (`Basic.lean`, `Index.lean`, `Gen/C01..C77_*.lean`, [`Cite.lean`](fr-law-corpus/FrLawCorpus/Cite.lean), [`Bill.lean`](fr-law-corpus/FrLawCorpus/Bill.lean), [`Taxonomy.lean`](fr-law-corpus/FrLawCorpus/Taxonomy.lean), [`Mutation.lean`](fr-law-corpus/FrLawCorpus/Tests/Mutation.lean)).
- [`fr-law-semantics/`](fr-law-semantics/README.md) — Workspace B (provenance slices, SWI-Prolog models, Lean 4 `QRat` models & 14 theorems, 15,000-vector 3-way differential testing).
- [`dashboard/`](dashboard/) — Pre-aggregator ([`build_data.py`](dashboard/build_data.py)), shared query engine ([`corpus_api.py`](dashboard/corpus_api.py)), HTTP server ([`server.py`](dashboard/server.py)), web UI ([`static/`](dashboard/static/index.html)), integration tests ([`test_dashboard.py`](dashboard/test_dashboard.py)).
- [`mcp_server.py`](mcp_server.py), [`MCP.md`](MCP.md), [`tests/test_mcp_server.py`](tests/test_mcp_server.py) — Zero-dependency MCP server, setup guide, and stdio protocol + fallback tests.
- [`scripts/`](scripts/) — Unified catalog builder ([`build_catalogs.py`](scripts/build_catalogs.py)) and zero-trust Lean verifier ([`audit_all.sh`](scripts/audit_all.sh)).
- [`docs/WHITEPAPER.md`](docs/WHITEPAPER.md), [`docs/whitepaper.tex`](docs/whitepaper.tex), [`docs/outreach/memo_senat_pjl26_192_fr.md`](docs/outreach/memo_senat_pjl26_192_fr.md) — Technical paper and Sénat *PJL 26-192* memo.
- [`Makefile`](Makefile), [`REPRODUCE.md`](REPRODUCE.md), [`CITATION.cff`](CITATION.cff), [`CHANGELOG.md`](CHANGELOG.md), [`LICENSE`](LICENSE) (MIT code license + Etalab Licence Ouverte v2.0 for DILA data), [`.github/workflows/ci.yml`](.github/workflows/ci.yml).
