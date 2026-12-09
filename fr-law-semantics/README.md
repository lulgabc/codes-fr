# Workspace B (`fr-law-semantics`): Dual-Engine Formal Verification of *Code du travail*

Exact-rational deductive modeling, 3-way differential verification against French government production code (`@socialgouv/modeles-social`), and zero-`sorryAx` Lean 4 universal theorem proving over two *Code du travail* slices locked at `T0 = 2026-11-08`.

---

## Audited Statutory Provenance

- **Slice 1 — Statutory Severance (`L. 1234-9`, `R. 1234-1..4`)** (`audit/slice_mapping.json`, `HUMAN_CHECKPOINT_2` signed by `Lulgabc`):
  - `L. 1234-9` (`LEGIARTI000035644154`), `R. 1234-1` (`LEGIARTI000035644687`), `R. 1234-2` (`LEGIARTI000035644692`), `R. 1234-4` (`LEGIARTI000035644695`); repealed `R. 1234-3` (`LEGIARTI000018537566`); historical pre-2017 references (`LEGIARTI000019071120`, `LEGIARTI000019225838`).
- **Slice 2 — Occupational Inaptitude & Notice (`L. 1226-14`, `L. 1234-1`, `L. 1234-5`)** (`audit/slice2_mapping.json`):
  - `L. 1226-14` (`LEGIARTI000006900981`), `L. 1234-1` (`LEGIARTI000006901112`), `L. 1234-5` (`LEGIARTI000006901118`).

---

## Pipeline Gates (`Makefile`)

| Gate | Command | Scope & Verified Outcome |
| --- | --- | --- |
| **B0** | `make -C fr-law-semantics b0-verify` | Verifies verbatim extraction of Slice 1 texts from `snapshot.duckdb` + `HUMAN_CHECKPOINT_2` signature. |
| **B1** | `make -C fr-law-semantics b1-verify` | SWI-Prolog (`s(CASP)` + `CLP(Q)`) `11/11` `plunit` tests + `cliff_finder.pl` continuity & justification trees. |
| **B2** | `make -C fr-law-semantics b2-verify` | Compiles Lean 4 binaries (`severance-eval`, `inaptitude-eval`) + boundary parity tests. |
| **B3** | `make -C fr-law-semantics b3-verify` | `10,000`-vector 3-way diff: **`10,000/10,000` Prolog == Lean** (`INTERNAL_DRIFT = 0`), **`23`** IEEE-754 `.5`-cent diffs in Publicodes (`MODEL_BUG = 0`). |
| **B4** | `make -C fr-law-semantics b4-verify` | Axiom check (`lean env lean scripts/check_axioms.lean`) -> all Lean 4 theorems depend strictly on `[propext, Quot.sound]`. |
| **B5** | `make -C fr-law-semantics b5-verify` | Slice 2 (`L. 1226-14` + `L. 1234-1/5`): `8/8` Prolog `plunit` tests, **`5,000/5,000` Prolog == Lean** exact match, `775` Publicodes pre-rounding diffs (`766 + 9`), and `14/14` Lean theorems verified. |

---

## Differential Oracle Findings (`audit/diff_audit.md`)

1. **IEEE-754 Midpoint Rounding (`23 / 10,000` in Slice 1)**: JavaScript floats in Publicodes round down exact `.5`-cent rationals (`exact_den = 2`, odd `exact_num`) by 1 cent (`-1c`).
2. **Pre-Rounding Before Doubling (`775 / 2,697` in Slice 2)**: Publicodes rounds base `résultat légal` to 2 decimals *before* applying `facteur: 2` under `L. 1226-14`, shifting payouts by `+/-1` cent (`766` pure pre-rounding + `9` compound `.5`-cent midpoint float cases). Prolog and Lean preserve exact `L. 1226-14` rational semantics without mimicking oracle artifacts.
