# Audit & ETL Corrections Ledger (`fr-law-linker`)

## Phase A2 Baseline Audit (`T0 = 2026-11-08`)

- **Snapshot**: `mode = all` (`77` texts: `76` active codes + 1958 Constitution), `165,470` T0-active articles, `1,050,212` `xml_links`, `301,930` `external_index` entities, `229,252` `target_article_meta` rows.
- **Soufflé Runtime**: `1.047s` (Gate `< 30s` passed).
- **Datalog Optimization Note (pre-baseline)**: Reordered `cite_edge(x, y)` in `datalog/audit.dl` to evaluate `citation_link(x, y, ...)` before `active_id(x)` / `active_id(y)` and pre-grounded `scc_member_ord(x, ord(y))`, preventing a Cartesian join over `165,470 × 165,470` active articles and bringing runtime from `>120s` down to `1.047s`.

### Deterministic Report Counts (`results/datalog/`)

| Report | Total Rows | Key Splits |
| --- | ---: | --- |
| `internal_dangling.csv` | `45,013` | `prose = 43,179`, `table = 1,834` |
| `abrogated_targets.csv` | `4,287` | `prose = 4,266`, `table = 21` |
| `hierarchy_debt.csv` | `1,074` | `REG_CITES_ABROGATED_STATUTE = 1,014`, `STATUTE_CITES_LOWER_REG = 60` |
| `external_missing.csv` | `1,185` | `UNCONSOLIDATED_JORF = 339`, `UNKNOWN = 846` |
| `citation_cycles.csv` | `174` | `75` nontrivial SCCs |
| `fault_blame.csv` | `49,693` | `INTERNAL_DANGLING = 45,522`, `ABROGATED_TARGET = 4,171` |

### Independent `[VERIFIER]` 50-Record Check

- **Scope**: `25` rows from `internal_dangling.csv` (`5` `in_table=true`, `20` `in_table=false`) + `25` rows from `abrogated_targets.csv` (`5` `in_table=true`, `20` `in_table=false`), deterministically sampled with `seed = 20261108` and verified directly against `data/legi_raw.sqlite`.
- **Result**: `50 / 50` passed (`0 / 50` = `0.0%` ETL-induced false positives). No ETL corrections required.

## Phase A3 F1 Code-Title Qualifier Fix (`seed = 20261209` -> `seed = 20261210`)

- **Root Cause**: Greedy `{0,3}` word patterns in `_CODE_QUAL` in `analyzers/f1_plaintext.py` caused trailing-verb over-capture (e.g., `"du code des assurances est remplacée par"`) and multi-word truncation (e.g., `"du code de la construction et de"`).
- **Fix**: Replaced greedy code-name heuristics with `load_code_qualifier_regex()` built dynamically from all `77` distinct `codes.titre` rows in `data/snapshot.duckdb` (longest-first, strict word-boundary suffix matching via `_match_trailing_qualifier()`), plus exact regression unit tests.

### Old vs. New F1 Counts

| Metric | Old (`seed = 20261209`) | New (`seed = 20261210`) | Delta |
| --- | ---: | ---: | ---: |
| `total_extractions` | `251,884` | `251,904` | `+20` |
| `SINGLE_EXPLICIT` | `193,051` | `193,070` | `+19` |
| `COMPOUND_LIST` | `23,495` | `23,495` | `0` |
| `ANAPHORA` | `24,624` | `24,625` | `+1` |
| `RANGE_EXPANSION` | `10,714` | `10,714` | `0` |
| Uncovered by `xml_links` | `132,143` | `132,146` | `+3` |

## Phase A3 F1 Precision Fixes After Round-1 Silver Audit (`seed = 20261210` -> `seed = 20261211`)

- **Round-1 Finding**: Independent read-only `[VERIFIER]` (`3ca68ee8-5d62-43ec-97f5-4d918604308e`) audited `140` samples (`seed = 20261210`) and scored **F1 = `73 / 80` (`91.25%` `< 95%` gate)** and **F2 = `51 / 60` (`85.00%`)**, uncovering 5 distinct regex defects across 7 F1 `FALSE` rows:
  1. Hyphenated uppercase discriminator (`L. 511-41-1-A`) missing optional `-` in `_DISC` (`F1-016`);
  2. Incomplete statute date on `loi n° YYYY-NNNN` qualifiers (`F1-019`);
  3. Blind mapping of `"du même code"` anaphora to `SELF_CODE` even when a different code preceded it in the paragraph (`F1-035`, `F1-054`, `F1-070`);
  4. `_ANAPHORA_ART_RE` matching `"dudit article L. 2151-9"` before explicit `_SINGLE_RE` (`F1-049`);
  5. `_COMPOUND_RE` truncating compound lists that end with a range such as `"articles L. 5422-14 et R. 5422-5 à R. 5422-8"` (`F1-063`).
- **Fix & Re-sample**: Fixed all 5 patterns in `analyzers/f1_plaintext.py` (with regression tests in `analyzers/test_analyzers.py`), re-ran `f1_plaintext` (`10.703s`), and generated a fresh frozen 140-sample set with **`seed = 20261211`** (`sha256: cf209097cc4a13c25cd0111f8938662beed978971f4b23251c999e4e349c384e`).

| Metric | Round 1 (`seed = 20261210`) | Round 2 (`seed = 20261211`) | Delta |
| --- | ---: | ---: | ---: |
| `total_extractions` | `251,904` | `251,764` | `-140` |
| `SINGLE_EXPLICIT` | `193,070` | `193,194` | `+124` |
| `COMPOUND_LIST` | `23,495` | `23,365` | `-130` |
| `ANAPHORA` | `24,625` | `24,491` | `-134` |
| `RANGE_EXPANSION` | `10,714` | `10,714` | `0` |
| Uncovered by `xml_links` | `132,146` | `132,496` | `+350` |

## Phase A3 Round-3 Hardening (F1 + F2 Weak-Class Reduction, `seed = 20261211` -> `seed = 20261212`)

- **Fixes**:
  - `F1`: Carried hyphenated stem + level across consecutive bare integers in `COMPOUND_LIST` (`R. 2333-105 et 106` -> `R 2333-105; R 2333-106`), and widened `"du même code"` anaphora lookback to 1,500 chars across enumerations.
  - `F2`: Excluded domestic Nouméa accords from `INTERNATIONAL_TREATY` and Alsace-Moselle `Code civil local` from `UNLINKED_KNOWN_CODE`, rescued historical French statutes/ordinances/decree-laws without `n°` into `UNCONSOLIDATED_JORF`, and checked active `(nouveau)` codes before `REPEALED_OLD_CODE` substring matching.
- **Silver Audit Evolution (`140` samples)**:
  - **F1**: `73/80 (91.25%)` -> `78/80 (97.50%)` -> **`80/80 (100.00%)`**
  - **F2**: `51/60 (85.00%)` -> `50/60 (83.33%)` -> **`55/60 (91.67%)`** (`REPEALED_OLD_CODE` rose from `66.67%` to `100.00%`; `UNCLASSIFIED` pool dropped from `274` to `136`, precision `4/9 = 44.44%`, still disclosed as weak class).

| F2 Category | Old (`seed = 20261211`) | New (`seed = 20261212`) | Delta |
| --- | ---: | ---: | ---: |
| `EU_LAW` | `65` | `65` | `0` |
| `INTERNATIONAL_TREATY` | `39` | `38` | `-1` |
| `REPEALED_OLD_CODE` | `3` | `2` | `-1` |
| `UNCLASSIFIED` | `274` | `136` | `-138` |
| `UNCONSOLIDATED_JORF` | `355` | `497` | `+142` |
| `UNLINKED_KNOWN_CODE` | `449` | `447` | `-2` |
