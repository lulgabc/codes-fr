# Three-Way Differential Verification Audit (`audit/diff_audit.md`)

- **Run Seed**: `20261209`
- **Total Vectors**: `10,000` (stratified statutory boundary seeds + Hypothesis random fill)
- **Internal Consistency (SWI-Prolog `CLP(Q)` vs Lean 4 `QRat`)**:
  - `10,000 / 10,000` (**100.00%**) exact match across `status`, `reason`, reduced `ref_salary_num/den`, reduced `exact_num/den`, and `cents_half_up`.
  - `INTERNAL_DRIFT`: `0`.

## External Oracle Comparison (`@socialgouv/modeles-social` / Publicodes)

- **Eligibility / Status Agreement**: `10,000 / 10,000` (`0` status divergences).
- **Cent-Level Agreement**: `9,977 / 10,000` exact cent match; `23 / 10,000` differ by exactly `-1` euro-cent.

### Divergence Classification (Anti-Reward-Hacking Audit)

| Category | Count | Statutory Reference (`snapshot.duckdb`) | Root Cause & Disposition |
| --- | ---: | --- | --- |
| `MODEL_BUG` | `0` | — | None. |
| `EXTERNAL_ADMIN_RULE` / `CASE_LAW_RULE` | `0` | — | None on this closed statutory slice. |
| `ORACLE_FLOAT_ROUNDING` | `23` | `R. 1234-1` (`LEGIARTI000035644687`), `R. 1234-2` (`LEGIARTI000035644692`), `R. 1234-4` (`LEGIARTI000035644695`) | **Verified 23/23 have exact reduced denominator `exact_den = 2` and odd `exact_num` (`exact_num % 2 == 1`)**—i.e., exact midpoint `...5` cents (e.g., index `2616`: `15/2 = 7.5` cents; index `2241`: `7130445/2 = 3565222.5` cents where JS float `ref_sal_euros` prints `10876.949999999999`). IEEE-754 floating-point arithmetic inside `@socialgouv/modeles-social` / Publicodes loses ~1 ULP on `.5`-cent midpoints and rounds down by 1 cent (`Math.round`), whereas Prolog `CLP(Q)` and Lean 4 `QRat` preserve exact rationals and apply exact `round-half-up`. **Disposition**: No code change permitted or needed; statutory semantics preserved verbatim. |

---

## Slice 2 Differential Audit (`L. 1226-14` + `L. 1234-1` / `L. 1234-5`, `5,000` Vectors)

- **Run Seed**: `20261209` (`diff/three_way_inaptitude.py`)
- **Internal Consistency (SWI-Prolog `CLP(Q)` vs Lean 4 `QRat`)**: **`5,000 / 5,000` (`100.00%`)**, `INTERNAL_DRIFT = 0`.
- **Status & Notice Period Agreement vs `@socialgouv/modeles-social`**:
  - In-scope `L. 1226-14` eligibility agreement: **`2,697 / 2,697` (`0` divergences)**.
  - In-scope `L. 1234-1` notice period (`0 / 1 / 2` months): **`3,377 / 3,377` (`0` divergences)**.

| Category | Count | Statutory Reference (`snapshot.duckdb`) | Root Cause & Disposition |
| --- | ---: | --- | --- |
| `MODEL_BUG` | `0` | — | None. |
| `ORACLE_PRE_ROUNDING_BEFORE_DOUBLE` | `766` | `L. 1226-14` (`LEGIARTI000006900981`) | Inside `@socialgouv/modeles-social`, `résultat légal` has `"arrondi": "2 décimales"` applied *before* `"résultat légal si inaptitude"` replaces it with `produit: {assiette: "résultat légal", facteur: 2}`. For `121` months at `3,000.00 EUR/mo`, exact statutory `2 * (3000 * 121/12...) = 15,166.666... EUR` (`1516667` cents), whereas Publicodes computes `2 * round_2dec(7583.333...) = 2 * 7583.33 = 15166.66 EUR` (`-1` cent), symmetrically shifting `+1` or `-1` cent on 766 vectors. **Disposition (Anti-Reward-Hacking)**: Preserve exact rational `2 * BaseAmt` verbatim per `L. 1226-14`; do not mimic Publicodes' intermediate rounding artifact. |
| `ORACLE_PRE_ROUNDING + FLOAT` | `9` | `L. 1226-14`, `R. 1234-2` | Base `L. 1234-9` amount lands on an exact `.5`-cent midpoint before doubling, triggering both Publicodes' pre-rounding and IEEE-754 down-rounding (`766 + 9 = 775 / 775` cent diffs explained `100.00%`). |
