# Workspace B (`fr-law-semantics`) — Executive Summary

## 1. Audited Statutory Slice & Provenance (`T0 = 2026-11-08`)

- **Code**: *Code du travail* (`LEGITEXT000006072050`) — *Indemnité légale de licenciement*
- **In-Force Articles (`VIGUEUR`)**:
  - `art. L. 1234-9` (`LEGIARTI000035644154`): https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000035644154
  - `art. R. 1234-1` (`LEGIARTI000035644687`): https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000035644687
  - `art. R. 1234-2` (`LEGIARTI000035644692`): https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000035644692
  - `art. R. 1234-4` (`LEGIARTI000035644695`): https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000035644695
- **Repealed Article in Range**: `art. R. 1234-3` (`LEGIARTI000018537566`, `ABROGE` on `2008-07-20`)
- **Historical Pre-September 2017 Reference (Theorem 4)**:
  - `art. L. 1234-9` (`LEGIARTI000019071120`, `2008-06-27..2017-09-24`, 1-year threshold)
  - `art. R. 1234-2` (`LEGIARTI000019225838`, `2008-07-20..2017-09-27`, `1/5` + `2/15` rates)
- **Human Checkpoint**: `HUMAN_CHECKPOINT_2` signed by `Lulgabc` against `audit/slice_mapping.json` (`sha256: 16b56a65d6cbf585f763d245b2c3778a924572f95f2c4d145f0301bc50345a72`).

---

## 2. Phase B1 — SWI-Prolog (`s(CASP)` + `CLP(Q)`) Prototype

- Layered architecture separates defeasible `s(CASP)` eligibility & natural-language justification trees (`prolog/severance_slice.pl`) from exact rational `library(clpq)` arithmetic (`prolog/severance_clpq.pl`), avoiding solver incompatibility while preserving zero floating-point drift.
- `11 / 11` `plunit` boundary tests pass (`0m`, `7m`, `8m`, `10m` `< 12m` average rule, `120m`, `125m`, `faute grave`, `faute lourde`, `CDD`, `3m` annual bonus `3/12` prorata, dual seniority dates).
- `prolog/cliff_finder.pl` confirms the `7m -> 8m` statutory cliff, verifies continuity across `119m -> 120m -> 121m` and zero inversions across `[8..240]` months, and exports 5 `s(CASP)` justification trees to `results/semantics/prolog_justifications.txt`.

---

## 3. Phase B2 & B3 — 10,000-Vector Three-Way Differential Verification

- **Internal Dual-Model Consistency (SWI-Prolog `CLP(Q)` vs Lean 4 `QRat`)**:
  - **`10,000 / 10,000` (100.00%)** exact agreement on `status`, `reason`, reduced `ref_salary_num/den`, reduced `exact_num/den`, and `cents_half_up`.
  - **`INTERNAL_DRIFT` = `0`**.
- **External Oracle (`@socialgouv/modeles-social` / Publicodes)**:
  - Eligibility/status agreement: **`10,000 / 10,000` (`0` status divergences)**.
  - Cent-level agreement: `9,977 / 10,000` exact matches; `23 / 10,000` `-1` cent differences.
  - All `23 / 23` differences were verified to have `exact_den == 2` with odd `exact_num` (exact `.5`-cent midpoints rounded down by IEEE-754 float imprecision inside JavaScript/Publicodes) and recorded as `ORACLE_FLOAT_ROUNDING` in `audit/diff_audit.md`. **`MODEL_BUG` = `0`**.

---

## 4. Phase B4 — Lean 4 Universal Theorems & Zero-Axiom Verification

All theorems are proved in `lean/FrLaw/Theorems.lean` using only `[propext, Quot.sound]` (zero `sorryAx`, zero `Lean.ofReduceBool` / `native_decide`, zero custom axioms, zero Mathlib):

1. **Conflict-Freedom (`FrLaw.severance_conflict_free`)**:
   - *Legal meaning*: Under the Catala-style explicit default-rule set (`severanceRules` with `faultExemptions`), no employee input can ever trigger two unprioritized conflicting rules simultaneously (`evalSeverance e ≠ .conflict`).
2. **Exhaustiveness (`FrLaw.severance_exhaustive`)**:
   - *Legal meaning*: Every valid employee record in the closed domain is deterministically classified as either `eligible` or `ineligible` (`evalSeverance e ≠ .empty`), leaving zero unhandled legal gaps.
3. **Piecewise Monotonicity, 10-Year Continuity & 7→8 Month Cliff (`FrLaw.severance_monotone_exact`, `severance_monotone_cents`, `ten_year_boundary_continuous`, `cliff_7_to_8_witness`)**:
   - *Legal meaning*: Fixing reference salary, longer seniority (`calculationMonths`) never decreases statutory severance—both in exact rationals and after integer `roundHalfUp` to euro-cents. At the 10-year (`120`-month) boundary, the entitlement equals `2.5 × ref_salary` and increases smoothly (`1/48` -> `1/36` per month) with no downward cliff. Conversely, `cliffCase7` vs `cliffCase8` constructively exhibits the `0 -> 500.00 EUR` cliff at `8` months (`3,000.00 EUR/mo`).
4. **2017 Macron Labor Reform Differential Theorem (`FrLaw.macron_2017_reform_non_regressive`, `macron_2017_strict_gain_9m`, `macron_2017_strict_gain_60m`)**:
   - *Legal meaning*: Comparing the pre-September 2017 regime (`LEGIARTI000019071120` `>= 12m`, `LEGIARTI000019225838` `1/5` + `2/15`) against *Ordonnance n° 2017-1387* & *Décret n° 2017-1398* (`>= 8m`, `1/4` + `1/3`), **every** employee receives at least as much under current law (`∀ e, post2017(e) ≥ pre2017(e)`), with zero hidden penalized groups. Constructive witnesses verify a `9`-month employee goes from `0` to `562.50 EUR` (`3,000.00 EUR/mo`) and a `5`-year (`60`-month) employee goes from `3,000.00 EUR` to `3,750.00 EUR`.

---

## 5. Extension Slice 2 — Occupational Inaptitude (`L. 1226-14`) & Statutory Notice (`L. 1234-1`, `L. 1234-5`)

- **Anchoring**: `audit/slice2_mapping.json` (`3` articles `LEGIARTI000006900981`, `LEGIARTI000006901112`, `LEGIARTI000006901118`; `8` character-verified spans).
- **SWI-Prolog (`prolog/inaptitude_clpq.pl`)**: `8 / 8` `plunit` tests pass (`0m`, `3m`, `5m`, `7m`, `8m`, `12m`, `23m`, `24m`, `120m`, `132m`, `CDD`, `abusive_refusal`, `faute_grave`, `<12m` + `3/12` prorata).
- **5,000-Vector 3-Way Differential Check (`diff/three_way_inaptitude.py`)**:
  - **Prolog `CLP(Q)` vs Lean 4 `QRat`**: **`5,000 / 5,000` (`100.00%`)** exact match (`INTERNAL_DRIFT = 0`).
  - **Eligibility & Notice vs `@socialgouv/modeles-social`**: `2,697 / 2,697` status parity and `3,377 / 3,377` notice-month (`0 / 1 / 2`) parity; `0` `MODEL_BUG`; `775` +/-1-cent differences (`766` `ORACLE_PRE_ROUNDING_BEFORE_DOUBLE` where Publicodes rounds `résultat légal` to 2 decimals before multiplying by `2`, plus `9` compound `.5`-cent IEEE-754 midpoints) documented in `audit/diff_audit.md`.
- **Lean 4 Slice 2 Theorems (`lean/FrLaw/InaptitudeTheorems.lean`, all `14 / 14` theorems depend only on `[propext, Quot.sound]`)**:
  5. `FrLaw.inaptitude_conflict_free` & 6. `FrLaw.inaptitude_exhaustive`: Determinism & completeness over `abusiveRefusal` + `ContractType`.
  7. `FrLaw.inaptitude_dominates_double_standard`: Universally `∀ c, 2 * standardAmount(c) ≤ inaptitudeAmount(c)` for non-abusive `CDI` without serious fault.
  8. `FrLaw.inaptitude_waives_8m_cliff_witness`: Constructive 5-month (`3,000 EUR/mo`) witness showing ordinary severance = `0 EUR` while occupational inaptitude = `625.00 EUR` (`62,500` cents).
  9. `FrLaw.notice_monotone_in_seniority`: Statutory `L. 1234-1` notice (`0 / 1 / 2` months) is universally monotone non-decreasing in continuous seniority.
