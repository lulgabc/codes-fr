# Changelog

All notable releases and verified milestones for **Codes-FR** are documented in this file.

## [1.0.0] - 2026-12-09

### Workspace A (`fr-law-linker` — T0 = `2026-11-08`)
- **Phases A0–A1 (ETL & Normalization)**: Verified 1.26 GB DILA LEGI archive (`1,833,396` raw records) into `snapshot.duckdb` covering **77** active French texts (76 codes + 1958 Constitution), **165,470** T0-active articles, and **1,050,212** `xml_links`; `67/67` unit tests pass.
- **Phase A2 (Whole-Corpus Soufflé Datalog)**: Audited all 77 texts in **1.047 s**, exposing **45,013** `internal_dangling`, **4,287** `abrogated_targets`, **1,074** `hierarchy_debt`, **1,185** `external_missing`, **75** cyclic SCCs (`174` nodes), and **49,693** `fault_blame` edges.
- **Phase A3 (Plain-Text Recovery — `AUTOMATED_SILVER`)**: Extracted **251,764** plain-text citations (**132,495** uncovered by `xml_links`) and classified **1,185** external references across 6 categories. Verified via 3 independent silver-audit passes (`seed=20261212`, `human_expert_verified: false`): **F1 = 80/80 (100.00%)**, **F2 = 55/60 (91.67%)** with `UNCLASSIFIED` (`4/9`) explicitly disclosed as a weak class; `36/36` unit tests pass.
- **Phase A4 (Legislative CI — Sénat *PJL 26-192*)**: Archived real DDADUE bill tabled `2026-11-25`. Both the audited 5-article slice (`65` clauses, `0.4926 s`) and full 52-article CLI run (`426` clauses, `29` whole-article ops, `0.5052–0.5577 s`) flagged Sénat drafting defect **`L. 624-,6`** in `Art. 34 II. 3°` (`ANCHOR_NOT_FOUND`) and **34** impacted active articles across **6** codes (`32` across 4 codes from repealing `CSP L. 1111-24`).

### Workspace B (`fr-law-semantics` — *Code du travail*)
- **Slice 1 (`L. 1234-9`, `R. 1234-1..4`)**: Signed `HUMAN_CHECKPOINT_2` (`Lulgabc`), `11/11` SWI-Prolog `plunit` checks, and `10,000/10,000` Prolog `CLP(Q)` == Lean 4 `QRat` parity against `@socialgouv/modeles-social` (`INTERNAL_DRIFT = 0`, `23` IEEE-754 `.5`-cent float diffs proved).
- **Slice 2 (`L. 1226-14`, `L. 1234-1`, `L. 1234-5`)**: `8/8` SWI-Prolog `plunit` checks and `5,000/5,000` Prolog == Lean exact parity (`INTERNAL_DRIFT = 0`), discovering Publicodes pre-rounding-before-doubling (`766` pure + `9` compound = `775` +/-1c diffs across `2,697` in-scope vectors, `0` `MODEL_BUG`).
- **Lean 4 Proofs**: Proved **14 / 14** universal theorems with zero `sorryAx`, zero `native_decide`, zero Mathlib (`[propext, Quot.sound]` only), including universal non-regression of the 2017 Macron reform and `L. 1226-14` dominance.

### Interactive Dashboard, Whitepaper & Packaging
- **Dashboard (`dashboard/`)**: Local HTTP server + live 3-engine comparison API (`SWI-Prolog + Lean 4 + Publicodes`), 4 accessible tabs, 6 presets, SVG charts, sortable/responsive tables (`5/5` integration tests pass).
- **Documentation & CI**: Added [`docs/WHITEPAPER.md`](docs/WHITEPAPER.md), [`docs/whitepaper.tex`](docs/whitepaper.tex), [`Makefile`](Makefile), `README.md` guides, MIT `LICENSE`, and GitHub Actions workflow [`.github/workflows/ci.yml`](.github/workflows/ci.yml).
