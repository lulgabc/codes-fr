# `fr-law-corpus`: All 77 French Legal Texts as an Importable Lean 4 Library

Standalone, zero-Mathlib, zero-`sorryAx`, zero-`native_decide` **Lean 4.35.0** structural library encoding the complete French codified corpus locked at `T0 = 2026-11-08` (**76 active codes + 1958 Constitution**, **165,470** T0-active articles, **220,355** XML citation edges, and statutory definition scope checks).

Inspired by [`richardsondx/lean-canadian-law`](https://github.com/richardsondx/lean-canadian-law) (`NatTree` balanced binary $O(\log N)$ lookup hints proved inside the Lean 4 kernel with pure `by decide`), **`fr-law-corpus`** achieves **100.00% bit-for-bit parity** with `fr-law-linker`'s Soufflé Datalog audit across all 77 texts:

| Corpus Metric (`T0 = 2026-11-08`) | Lean 4 (`by decide` Kernel) | Soufflé Datalog (`audit.dl`) | Per-Code Parity |
| --- | ---: | ---: | --- |
| Codified texts indexed (`FrLawCorpus.Index`) | **77** | **77** | 77 / 77 (100%) |
| T0-active articles | **165,470** | **165,470** | 77 / 77 (100%) |
| `internal_dangling` (same-family `38,275` + cross-code `6,738`) | **45,013** | **45,013** | 77 / 77 (100%) |
| Invalid `INTERNAL_OTHER_CODE` `dst_cid`s (`crossCodeCids_valid`) | **0** (`[]`) | **0** | 77 / 77 (100%) |
| `abrogated_targets` (`ABROGE` / `PERIME`) | **4,287** | **4,287** | 77 / 77 (100%) |
| `external_missing` | **1,185** | **1,185** | 77 / 77 (100%) |
| Single-code statutory definition faults (`defRefFaults`) | **132** (across `692` refs / `376` terms) | — | Lean kernel proved |

---

## Importing in Lean 4

- Import the entire French legal corpus & aggregate theorems:
  ```lean
  import FrLawCorpus
  #check FrLawCorpus.corpus_internal_dangling_45013
  ```
- Or import a single code shard (e.g., *Code du travail*, *Code civil*, *Constitution du 4 octobre 1958*):
  ```lean
  import FrLawCorpus.Gen.C27_CodeDuTravail
  #check FrLawCorpus.Gen.C27_CodeDuTravail.internalDangling_ok
  ```

---

## Build, Regenerate & Verify

```sh
# Regenerate all 77 Lean shards & Index.lean from fr-law-linker/data/snapshot.duckdb
make corpus-generate

# Compile all 79 Lean modules + verify zero sorryAx / zero native_decide + 77-code Soufflé parity
make corpus-verify
```

All generated proofs depend strictly on **no axioms** (`'FrLawCorpus.corpus_internal_dangling_45013' does not depend on any axioms` when reduced with `by decide`, or standard Lean `propext`/`Quot.sound` where applicable). See [`results/lean_corpus_summary.json`](results/lean_corpus_summary.json) and [`results/def_refs_audit.csv`](results/def_refs_audit.csv).
