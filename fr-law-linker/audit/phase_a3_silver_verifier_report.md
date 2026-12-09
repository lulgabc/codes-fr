# Phase A3 Silver-Standard Audit Report (`AUTOMATED_SILVER`, Round 3)

- **Audit Tier**: `AUTOMATED_SILVER` (`human_expert_verified: false`)
- **Verifier Conversation**: `a94e05bd-a530-4cc0-a3c1-666ba8bcd5b7` (Round 3, `seed = 20261212`, strict read-only isolation; earlier rounds `3ca68ee8-5d62-43ec-97f5-4d918604308e` and `b0af2627-1c45-49b5-8792-4e9abb672b6d` drove iterative F1/F2 hardening)
- **Gold Sample CSV**: `audit/samples/gold_to_review.csv` (`SHA-256: 7be9ab2509627df1ce54e9fa416224f2d425e276e33b5d25620d9ee8e919a181`)
- **Silver Verdicts CSV**: `audit/samples/silver_audit_140.csv` (`140` samples: `80` F1 + `60` F2)

> **Epistemic Disclaimer**: Per explicit request from the non-lawyer project owner, Phase A3 precision was audited using deterministic DuckDB `T0` cross-checks (`analyzers/silver_audit.py`) combined with an independent read-only `[VERIFIER]` subagent reviewing all 140 frozen samples verbatim. This establishes an `AUTOMATED_SILVER` evaluation and is **not** a substitute for a French legal expert gold-standard sign-off (`HUMAN_CHECKPOINT_1`).

## Summary Precision Metrics (`seed = 20261212`)

- **F1 Plain-Text Citation Extraction**: **`80 / 80` (`100.00%`)** — **PASSES `>= 95.00%` Gate**
  - `SINGLE_EXPLICIT`: `20 / 20` (`100.00%`)
  - `RANGE_EXPANSION`: `20 / 20` (`100.00%`)
  - `ANAPHORA`: `20 / 20` (`100.00%`)
  - `COMPOUND_LIST`: `20 / 20` (`100.00%`)
- **F2 External Citation Classification**: **`55 / 60` (`91.67%`)**
  - `EU_LAW`: `7 / 7` (`100.00%`)
  - `INTERNATIONAL_TREATY`: `6 / 6` (`100.00%`)
  - `REPEALED_OLD_CODE`: `2 / 2` (`100.00%`)
  - `UNCONSOLIDATED_JORF`: `19 / 19` (`100.00%`)
  - `UNLINKED_KNOWN_CODE`: `17 / 17` (`100.00%`)
  - `UNCLASSIFIED` (**weak class `< 80%`**): `4 / 9` (`44.44%`)

## Disclosed `FALSE` Cases

### F1 (`0 / 80`)
- None.

### F2 (`5 / 60`, all inside `UNCLASSIFIED`)
1. `F2-016`: 1958 Constitution (`JORFTEXT000000571356` present in `codes`) fell into `UNCLASSIFIED`.
2. `F2-018`: Explicit `CGI Annexe IV` citation fell into `UNCLASSIFIED` instead of `UNLINKED_KNOWN_CODE`.
3. `F2-019`: Explicit `CCH` citation fell into `UNCLASSIFIED` instead of `UNLINKED_KNOWN_CODE`.
4. `F2-020`: Domestic `arrêté du 3 mai 2007` fell into `UNCLASSIFIED` instead of `UNCONSOLIDATED_JORF`.
5. `F2-021`: Explicit `CGI` citation fell into `UNCLASSIFIED` instead of `UNLINKED_KNOWN_CODE`.
