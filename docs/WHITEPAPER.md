# From Citation Graphs to Zero-Axiom Proofs: A Dual-Workspace Static Analysis and Formal Verification Architecture for French Codified Law

**Corpus Lock**: DILA LEGI Open Data Snapshot `T0 = 2026-11-08` (`Freemium_legi_global_20261108-140000.tar.gz`, SHA-256 `90c9dc4a0a362943eef055881f00a727ac5d5f08fb9b4ec472e9da6da572bda2`)  
**Runtime Platform**: Native macOS `arm64` (`Soufflé 2.5`, `DuckDB v2.0.1`, `Python 3.12.13`, `SWI-Prolog 11.0.2`, `Lean 4.35.0`, `Node v22.22.3`)

---

## Abstract

Computational law projects frequently fail in one of two opposite ways: either they over-claim formal guarantees on noisy whole-corpus heuristics, or they confine formal verification to toy statutory fragments detached from the broader legislative graph. We present **Codes-FR**, a reproducible dual-workspace architecture that separates whole-corpus static analysis from closed-domain deductive verification under explicit epistemic tiers.

1. **Workspace A (`fr-law-linker`)** ingests the complete DILA LEGI snapshot locked at `T0 = 2026-11-08` spanning **77 texts** (76 active French codes plus the 1958 Constitution), **165,470 T0-active articles** (`160,127` `VIGUEUR`, `5,343` `ABROGE_DIFF`), and **1,050,212** structured `xml_links`. Compiled Soufflé Datalog audits the entire citation graph in **1.047 seconds**, exposing **45,013** internal dangling citations, **4,287** references to repealed (`ABROGE`) targets, **1,074** normative hierarchy debts, **1,185** unindexed external citations, and **75** cyclic citation strongly connected components (`174` articles). Plain-text regex recovery adds **251,764** structural citations (`132,495` uncovered by XML metadata), audited under an explicitly labeled `AUTOMATED_SILVER` protocol (**F1 = 80/80 = 100.00%**, **F2 = 55/60 = 91.67%**).
2. **Article-Level Legislative CI (`bills/`)** compiles pending French parliamentary bills against the 77-text Datalog graph in **0.49–0.56 seconds**. Evaluated on real pending Sénat bill *PJL 26-192* (*DDADUE*, tabled `2026-11-25`, 17 days after `T0`), the pipeline automatically catches a genuine Sénat drafting typo (`L. 624-,6` in `Article 34 II. 3°`) and flags **34** impacted active articles across **6** codes (`32` across 4 codes from repealing *Code de la santé publique* `L. 1111-24` alone) via `LOGICAL_ARTICLE_ALIAS` resolution.
3. **Workspace B (`fr-law-semantics`)** formalizes two interlocking statutory slices of *Code du travail* — statutory severance pay (`L. 1234-9`, `R. 1234-1..4`) and occupational-inaptitude double severance plus notice (`L. 1226-14`, `L. 1234-1`, `L. 1234-5`) — simultaneously in **SWI-Prolog (`s(CASP)` + `CLP(Q)`)** and **Lean 4 (`v4.35.0`, Catala-style `DefaultLogic`, exact `QRat`, zero Mathlib)**.
4. **15,000-Vector 3-Way Differential Testing** against the French government production engine `@socialgouv/modeles-social` (Publicodes) establishes **15,000 / 15,000 (100.00%)** exact rational parity between Prolog and Lean (`INTERNAL_DRIFT = 0`, `MODEL_BUG = 0`), while discovering and mathematically proving two systematic rounding artifacts in Publicodes: **23 / 10,000** IEEE-754 floating-point `-1`-cent errors on `.5`-cent midpoints (Slice 1) and **775 / 2,697** `+/-1`-cent discrepancies caused by Publicodes rounding single severance to 2 decimals *before* doubling for `L. 1226-14` (`766` pure pre-rounding + `9` compound midpoint float errors, Slice 2).
5. **14 Universal Zero-`sorryAx` Theorems** verified inside the Lean 4 kernel depending strictly on `[propext, Quot.sound]` prove conflict-freedom, exhaustiveness, monotonicity, 10-year continuity, universal **non-regression of the September 2017 Macron labor reform** across all employees, and `L. 1226-14` dominance (`>= 2x` ordinary severance).

---

## 1. Introduction & Epistemic Separation

Software systems modeling legislation combine problems of fundamentally different mathematical character:

- **Macro Legal Graph Auditing** asks structural questions over hundreds of thousands of articles: *Which regulatory rules still cite abrogated statutes? Which proposed repeals break cross-code invariants? Where do XML cross-reference tables disagree with plain prose?* This domain tolerates high-recall heuristics so long as deterministic graph facts and statistical classifiers remain cleanly isolated.
- **Micro Statutory Calculation** asks arithmetic and normative-precedence questions over individual citizens' rights: *Does any legal configuration fail to resolve or trigger two conflicting defaults? Can a labor reform leave any employee worse off? Does a software calculator match exact statutory rationals?* Here, silent floating-point drift or conflated heuristics invalidates legal guarantees.

Codes-FR enforces **strict physical, methodological, and epistemic separation** between Workspace A (`fr-law-linker`) and Workspace B (`fr-law-semantics`), tagging every artifact with its verification tier:

| Tier Tag | Verification Mechanism | Claim Permitted | Workspace / Phase |
| --- | --- | --- | --- |
| `DETERMINISTIC_DATALOG` | Closed-world fixed-point Soufflé Datalog over normalized DILA XML snapshot | Exact structural findings modulo upstream DILA XML fidelity | `fr-law-linker` (`A1`, `A2`, `A4`) |
| `AUTOMATED_SILVER` | DuckDB T0 cross-checks + 3-round independent read-only subagent sampling (`seed=20261212`) | Empirical precision estimate; explicitly **not** a human French-lawyer gold review (`human_expert_verified: false`) | `fr-law-linker` (`A3`) |
| `HUMAN_CHECKPOINT_2` | Statutory slice & scope-exclusion sign-off (`Lulgabc`) against exact `contenu_text` anchors | Audited provenance between French text and formal model | `fr-law-semantics` (`B0`) |
| `KERNEL_VERIFIED_LEAN4` | Lean 4 `4.35.0` kernel proof checking (`[propext, Quot.sound]`; zero `sorryAx`, zero `native_decide`) + `15,000`-vector 3-way diff | Universal `forall` theorems over closed formal semantics | `fr-law-semantics` (`B1`–`B5`) |

To eliminate subtle cross-engine drift and anti-reward-hacking failures, neither workspace permits "smoothing over" disagreements: differences between our formal models and the external Publicodes production oracle are investigated mathematically and logged in `audit/diff_audit.md` rather than mimicked.

---

## 2. Corpus Construction & Normalization (`T0 = 2026-11-08`)

Phase `A0` verifies integrity (`shasum -a 256`) of the 1.26 GB DILA LEGI tarball (`1,260,809,118` bytes) and streams XML records directly via C `libarchive` into SQLite (`fr-law-linker/data/legi_raw.sqlite`) without unpacking hundreds of thousands of small XML files onto APFS. Upstream DILA structural anomalies (duplicate `LEGIARTI` IDs and orphan containers) are isolated in `audit/upstream_dila_anomalies.txt`.

Phase `A1` (`etl/normalize.py`, `etl/build_snapshot.py`) deterministically projects a locked T0 snapshot (`fr-law-linker/data/snapshot.duckdb`) filtering active articles (`date_debut <= 2026-11-08 < date_fin` and `etat IN ('VIGUEUR', 'ABROGE_DIFF')`):

- **Texts (`codes`)**: **77** (76 active codified bodies + *Constitution du 4 octobre 1958*).
- **T0-active articles (`articles`)**: **165,470** (`160,127` `VIGUEUR` + `5,343` `ABROGE_DIFF`).
- **Structured XML links (`xml_links`)**: **1,050,212**.
- **Article Canonicalization**: Every article identifier undergoes 3-key normalization `(code_cid, norm_level, canon_num)` mapping Roman/prefixed variants (`art. L. 1234-9`, `L1234-9`, `LO 111-3`) into canonical `(L, 1234-9)`, `(LO, 111-3)`, and classifying HTML `<table>` / overseas applicability matrix links separately via `in_table` and `is_overseas_table`.

---

## 3. Whole-Corpus Datalog Static Analysis (`Workspace A`)

Phase `A2` (`datalog/export_facts.py`, `datalog/audit.dl`) evaluates closed-world graph invariants across all 77 texts in **1.047 seconds** using Soufflé 2.5.

### 3.1 Whole-Corpus Defect Taxonomy

| Relation | Total Count | Breakdown / Scope | Interpretation |
| --- | ---: | --- | --- |
| `internal_dangling` | **45,013** | `43,179` prose / `1,834` table | T0-active articles citing an internal code target (`LEGITEXT...`) missing from both active `articles` and historical `target_article_meta` |
| `abrogated_targets` | **4,287** | `4,266` prose / `21` table | Active articles pointing to an article whose DILA `etat = 'ABROGE'` at `T0` |
| `hierarchy_debt` | **1,074** | `1,014` `REG_CITES_ABROGATED_STATUTE` / `60` `STATUTE_CITES_LOWER_REG` | Normative hierarchy inversion (statutory `L`/`LO` citing regulatory `R`/`D`/`A`, or decree `R`/`D`/`A` citing repealed `L`) |
| `external_missing` | **1,185** | `339` `UNCONSOLIDATED_JORF` / `846` `UNKNOWN` | Structured cross-links whose external `dst_id` is absent from LEGI consolidated texts |
| `citation_cycles` | **174** nodes | **75** non-trivial SCCs | Strongly connected mutual citation components (`size >= 2`) |
| `fault_blame` | **49,693** | `45,522` `INTERNAL_DANGLING` / `4,171` `ABROGATED_TARGET` | Blame attribution linking broken citations to modifying text metadata |

### 3.2 Most Affected French Codes

Across all 77 texts, broken internal references cluster heavily in rapidly amended regulatory-heavy codes:

| Code (`LEGITEXT`) | Active Articles | Internal Dangling | Dangling / 1k | Abrogated Targets | Hierarchy Debt |
| --- | ---: | ---: | ---: | ---: | ---: |
| *Code du travail* | 11,595 | **5,178** | 446.57 | 132 | 68 |
| *Code des transports* | 9,273 | **4,610** | 497.14 | 136 | 32 |
| *Code monétaire et financier* | 5,313 | **3,428** | 645.21 | 150 | 45 |
| *Code de la santé publique* | 13,668 | **2,707** | 198.05 | 443 | 140 |
| *Code de la sécurité sociale.* | 7,417 | **2,125** | 286.50 | 490 | **170** |
| *Code général de la fonction publique* | 4,246 | **2,077** | 489.17 | 42 | 2 |
| *Code de l'environnement* | 7,276 | **2,012** | 276.53 | 272 | 55 |
| *Code de la consommation* | 2,106 | **1,814** | **861.35** | 42 | 12 |
| *Code rural et de la pêche maritime* | 9,826 | **1,793** | 182.48 | **492** | 146 |
| *Code pénitentiaire* | 1,868 | **1,425** | 762.85 | 17 | 3 |

---

## 4. Plain-Text Citation Recovery & `AUTOMATED_SILVER` Audit (Phase A3)

Because DILA `xml_links` omits many prose citations (ranges, anaphora, unlinked lists), Phase `A3` runs deterministic finite-state extractors (`analyzers/f1_plaintext.py`) and external link classifiers (`analyzers/f2_classify_ext.py`):

- **F1 Plain-Text Extractions (`251,764` total; `132,495` uncovered by `xml_links`)**:
  - `SINGLE_EXPLICIT`: `193,194` (`87,502` uncovered)
  - `ANAPHORA` (`du même code`, 1,500-char lookback + `dudit article`): `24,491` (`19,400` uncovered)
  - `COMPOUND_LIST` (`R. 2333-105 et 106` stem carry): `23,365` (`14,905` uncovered)
  - `RANGE_EXPANSION` (`à` / `et` endpoint spans): `10,714` (`10,688` uncovered)
- **F2 External Missing Classification (`1,185` total)**:
  - `UNCONSOLIDATED_JORF`: `497` · `UNLINKED_KNOWN_CODE`: `447` · `UNCLASSIFIED`: `136` · `EU_LAW`: `65` · `INTERNATIONAL_TREATY`: `38` · `REPEALED_OLD_CODE`: `2`.

**Epistemic Disclosure (`AUTOMATED_SILVER`)**: The non-lawyer project owner explicitly selected `AUTOMATED_SILVER` (`human_expert_verified: false`). Three adversarial verification rounds using DuckDB T0 cross-checks (`audit/samples/silver_db_checks.json`) and independent read-only verifier subagents on `140` frozen stratified samples (`seed=20261212`) yielded:

- **F1 Precision**: **80 / 80 (100.00%)** (`20/20` across all 4 strata; passed `>= 95%` gate).
- **F2 Precision**: **55 / 60 (91.67%)** (`100%` across `EU_LAW` `7/7`, `INTERNATIONAL_TREATY` `6/6`, `REPEALED_OLD_CODE` `2/2`, `UNCONSOLIDATED_JORF` `19/19`, `UNLINKED_KNOWN_CODE` `17/17`), with **`UNCLASSIFIED` (`4/9 = 44.44%`)** explicitly disclosed as `weak_class` (`results/heuristics/precision_report.json`).

---

## 5. Article-Level Legislative CI on Pending Sénat Bill *PJL 26-192*

Phase `A4` introduces static legislative CI (`bills/`) mapping French bill clauses to a strict 4-variant AST (`RepealArticle`, `InsertArticle`, `ReplaceArticle`, `UnparsedClause`) and compiling incremental impact checks to Soufflé Datalog (`bills/patch_ci.dl`).

We archived **Sénat *Projet de loi n° 192* (`pjl26-192.html`)** (DDADUE bill tabled `2026-11-25`, SHA-256 `047430c609611da4e895c8ad7a3d6af071219661b5ffd9fd7827590ec84b66c5`) and executed CI in two modes:

| Run Scope | Total Clauses | Whole-Article Ops | L1 Target Defects | L2 Citations Valid | L3 Impacted Articles | Soufflé CI Runtime |
| --- | ---: | ---: | --- | --- | ---: | ---: |
| **Audited 5-Article Slice** (`Art. 10, 26, 28, 34, 51`) | 65 | 16 (`5R, 6I, 5P`) | **1** (`L. 624-,6`) | 15 / 15 `VALID_ACTIVE` | **33** across 5 codes (`29` reg debts) | **0.4926 s** |
| **Full 52-Article CLI** (`Art. 1er..52`) | 426 | 29 (`8R, 13I, 8P`) | **1** (`L. 624-,6`) | 22 / 24 (`2` Art. 48 structural) | **34** across 6 codes (`29` reg debts) | **0.5577 s** |

### Two Real-World Discoveries

1. **Real Sénat Drafting Defect (`L1 ANCHOR_NOT_FOUND`)**: In `Article 34 II. 3°` (*Code de l'environnement*), the archived legislative text reads literally: `Après l'article L. 624-,6 est inséré un article L. 624-7`. Rather than silently normalizing away the stray comma, the parser preserves `L. 624-,6` verbatim and `L1` flags the broken anchor while suggesting `L. 624-6` (`LEGIARTI000037201782`).
2. **Historical LEGI Version-Alias Cross-Code Cascade (`L3`)**: DILA `xml_links` frequently target older `LEGIARTI` version identifiers absent from active `articles`. By resolving `(dst_parent_cid, dst_norm_level, dst_canon_num)` via `LOGICAL_ARTICLE_ALIAS` inside `patch_ci.dl`, repealing *Code de la santé publique* `L. 1111-24` (`LEGIARTI000051288322`) immediately uncovers **32** active citing articles across **4** codes (*Santé publique*: 25, *Sécurité sociale*: 5, *Action sociale*: 1, *Travail*: 1), creating **29** new regulatory hierarchy debts (`D`/`R` articles citing a newly abrogated `L` statute). Full 52-article CI also captures *Code des douanes* `L. 542-1 -> L. 222-2` (`DIRECT_LEGI_ID`, Art. 17).

---

## 6. Closed-Domain Formal Verification of *Code du travail* (`Workspace B`)

Workspace B models two high-stakes statutory calculation slices from *Code du travail* (`LEGITEXT000006072050`), anchored character-for-character to `T0` spans in `audit/slice_mapping.json` (`HUMAN_CHECKPOINT_2`, SHA-256 `16b56a65...`) and `audit/slice2_mapping.json`:

- **Slice 1 (Ordinary Statutory Severance)**: `L. 1234-9` (`LEGIARTI000035644154`), `R. 1234-1` (`LEGIARTI000035644687`), `R. 1234-2` (`LEGIARTI000035644692`), `R. 1234-4` (`LEGIARTI000035644695`); plus historical 2008 references (`LEGIARTI000019071120`, `LEGIARTI000019225838`) and repealed `R. 1234-3` (`LEGIARTI000018537566`).
- **Slice 2 (Occupational Inaptitude Double Indemnity & Notice)**: `L. 1226-14` (`LEGIARTI000006900981`), `L. 1234-1` (`LEGIARTI000006901112`), `L. 1234-5` (`LEGIARTI000006901118`).

### 6.1 Dual-Engine Architecture (SWI-Prolog + Lean 4)

- **SWI-Prolog (`s(CASP)` + `CLP(Q)`)**: Separates defeasible justification trees (`prolog/severance_slice.pl`) from exact rational constraint arithmetic (`prolog/severance_clpq.pl`, `prolog/inaptitude_clpq.pl`) without floating point.
- **Lean 4 (`v4.35.0`, zero Mathlib)**: Implements Catala-style explicit default logic (`FrLaw.DefaultLogic`) over total exact non-negative rationals `QRat` (normalized positive denominators) with integer `roundHalfUp` (`(2*num + den) / (2*den)`) compiled to native binaries `severance-eval` and `inaptitude-eval`.

### 6.2 15,000-Vector 3-Way Differential Testing vs `@socialgouv/modeles-social`

We evaluated `10,000` stratified + Hypothesis-generated vectors on Slice 1 (`diff/three_way_diff.py`, `seed=20261209`) and `5,000` vectors on Slice 2 (`diff/three_way_inaptitude.py`, `seed=20261209`) across SWI-Prolog, Lean 4, and the official French Social Ministry Publicodes package `@socialgouv/modeles-social`:

| Verification Metric | Slice 1 (`L. 1234-9`) | Slice 2 (`L. 1226-14` + `L. 1234-1`) |
| --- | ---: | ---: |
| Total Test Vectors | **10,000** | **5,000** |
| **Prolog `CLP(Q)` == Lean 4 `QRat` Exact Match** | **10,000 / 10,000 (100.00%)** | **5,000 / 5,000 (100.00%)** |
| `INTERNAL_DRIFT` / `MODEL_BUG` | **0 / 0** | **0 / 0** |
| Status / Eligibility Parity vs Publicodes | **10,000 / 10,000** (`0` diffs) | **2,697 / 2,697** in-scope + **3,377 / 3,377** notice (`0` diffs) |
| Cent-Level Oracle Rounding Discrepancies | **23 / 10,000** (`-1` cent) | **775 / 2,697** (`406` `-1c`, `369` `+1c`) |

#### Mathematical Root-Cause Proof of Two Oracle Artifacts

1. **IEEE-754 Binary Float Drift on Exact `.5`-Cent Midpoints (`23 / 10,000` in Slice 1)**: Every single cent difference (`23/23`) has reduced rational denominator `exact_den = 2` and odd `exact_num` (e.g., `15/2 = 7.5` cents; `638515/2 = 319257.5` cents). Exact half-up yields `3192.58 EUR`, whereas Publicodes evaluates JS `Number` floats (`ref_sal_euros = 9577.725`, `Math.round` / ULP loss) to `3192.57 EUR`.
2. **Pre-Rounding Before Doubling in `L. 1226-14` (`775 / 2,697` in Slice 2)**: Inside `@socialgouv/modeles-social`, `résultat légal` carries `"arrondi": "2 décimales"` *before* `"résultat légal si inaptitude"` doubles it (`facteur: 2`). For example, at `121` months and `3,000.00 EUR/mo`, exact `L. 1226-14` statute specifies `2 * (3000 * (120/48 + 1/36)) = 15,166.666... EUR` (`1516667` cents), whereas Publicodes computes `2 * round_2dec(7583.333...) = 2 * 7583.33 = 15,166.66 EUR` (`-1` cent). **100% (`766 + 9 = 775 / 775`)** of Slice 2 diffs are mathematically accounted for by this pre-rounding rule (`766` pure `2 * round(base)` + `9` compound `.5`-cent midpoint float cases). Per anti-reward-hacking discipline, Prolog and Lean preserve exact `L. 1226-14` statutory math rather than imitating Publicodes' intermediate rounding artifact.

### 6.3 14 Universal Kernel-Verified Lean 4 Theorems

Checked cleanly by `lean env lean scripts/check_axioms.lean` — every theorem depends **exclusively** on `[propext, Quot.sound]` (zero `sorryAx`, zero `Lean.ofReduceBool` / `native_decide`):

| ID | Lean 4 Symbol | Formal Statement Summary |
| --- | --- | --- |
| `T1` | `FrLaw.severance_conflict_free` | `∀ e, evalSeverance e ≠ .conflict` |
| `T2` | `FrLaw.severance_exhaustive` | `∀ e, evalSeverance e ≠ .empty` |
| `T3a` | `FrLaw.severance_monotone_exact` | `m1 ≤ m2 → QRat.le (amt m1 refSal) (amt m2 refSal)` |
| `T3b` | `FrLaw.severance_monotone_cents` | `m1 ≤ m2 → roundHalfUp(m1) ≤ roundHalfUp(m2)` |
| `T3c` | `FrLaw.ten_year_boundary_continuous` | `119m ≤ 120m ≤ 121m ∧ factor(120) = 5/2` |
| `T3d` | `FrLaw.cliff_7_to_8_witness` | `amt(cliff7m) = 0 ∧ amt(cliff8m) = 50000` cents |
| `T4` | `FrLaw.macron_2017_reform_non_regressive` | `∀ e, QRat.le (pre2017 e) (post2017 e)` (Universal non-regression) |
| `T4w1` | `FrLaw.macron_2017_strict_gain_9m` | `pre2017(9m) = 0 ∧ post2017(9m) = 56250` cents |
| `T4w2` | `FrLaw.macron_2017_strict_gain_60m` | `pre2017(60m) = 300000 ∧ post2017(60m) = 375000` cents |
| `T5` | `FrLaw.inaptitude_conflict_free` | `∀ c, evalInaptitudePro c ≠ .conflict` |
| `T6` | `FrLaw.inaptitude_exhaustive` | `∀ c, evalInaptitudePro c ≠ .empty` |
| `T7` | `FrLaw.inaptitude_dominates_double_standard` | `2 * standardAmount c.base ≤ inaptitudeAmount c` |
| `T8` | `FrLaw.inaptitude_waives_8m_cliff_witness` | `standard(5m) = 0 ∧ inaptitude(5m) = 62500` cents |
| `T9` | `FrLaw.notice_monotone_in_seniority` | `m1 ≤ m2 → statutoryNotice m1 ≤ statutoryNotice m2` |

---

## 7. Limitations & Future Work

1. **Silver vs. Expert Legal Gold Validation (`Phase A3`)**: While F1 plain-text extraction achieved `80/80` and F2 concrete classes achieved `100%`, `UNCLASSIFIED` remains a disclosed weak class (`4/9`), and final gold sign-off (`HUMAN_CHECKPOINT_1.json`) awaits domain-expert legal review.
2. **Sub-Article Legislative Patch Parsing (`Phase A4`)**: In *PJL 26-192*, `29 / 426` (`6.81%`) clauses represent whole-article `Repeal`/`Insert`/`Replace` operations, while `317` represent fine-grained word/phrase substitutions (`SUB_ARTICLE_EDIT`). Synthesizing AST patches inside paragraph-level edits is natural future work.
3. **Collective Agreements & Disabled-Worker Doubling (`Workspace B`)**: Our formalization strictly models statutory *Code du travail* floors (`L. 1234-9`, `L. 1226-14`, `L. 1234-1/5`), intentionally excluding branch *conventions collectives* and disabled-worker `L. 5213-9` notice doubling.

---

## 8. Reproducibility

The entire dual-workspace pipeline, local web dashboard, and verification gates run natively on macOS `arm64` via the root `Makefile`:

```sh
make check-env    # Verify Soufflé 2.5, SWI-Prolog 11, Lean 4.35, Node 22, DuckDB 2.0, uv/Python 3.12
make verify-all   # End-to-end verification: A0-A4 (incl. full52) + B0-B5 + Live Dashboard API tests
make dashboard    # Launch interactive web UI & live 3-engine API at http://127.0.0.1:8765
```
