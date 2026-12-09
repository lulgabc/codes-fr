# Workspace A (`fr-law-linker`): Whole-Corpus Static Analysis & Legislative CI

Audits all **77 French codified texts** (76 active codes + 1958 Constitution) locked to DILA LEGI snapshot `T0 = 2026-11-08` (**165,470** active articles, **1,050,212** XML links), recovers plain-text citations (`AUTOMATED_SILVER`), and executes sub-second static CI on real pending French parliamentary bills.

---

## Pipeline Gates (`Makefile`)

| Gate | Command | Scope & Output |
| --- | --- | --- |
| **A0** | `make -C fr-law-linker a0-verify` | SHA-256 tarball verification + streaming XML extraction to `data/legi_raw.sqlite` + `audit/upstream_dila_anomalies.txt`. |
| **A1** | `make -C fr-law-linker a1-verify` | T0 normalization & canonical `(code_cid, norm_level, canon_num)` indexing in `data/snapshot.duckdb` (`etl/`). |
| **A2** | `make -C fr-law-linker a2-verify` | Soufflé `2.5` audit (`1.047s`) producing 6 deterministic CSVs in `results/datalog/`: `45,013` dangling, `4,287` abrogated, `1,074` hierarchy debt, `1,185` external missing, `174` cycle nodes (`75` SCCs), `49,693` fault blame. |
| **A3** | `make -C fr-law-linker a3-verify` | Deterministic F1 (`251,764` citations) & F2 (`1,185` external classifications) verified under `--mode silver` (`AUTOMATED_SILVER`, `human_expert_verified: false`: F1 `80/80`, F2 `55/60`). |
| **A4** | `make -C fr-law-linker a4-verify` | Audited 5-article slice (`Article 10, 26, 28, 34, 51`) of Sénat bill `pjl26-192.html` (`65` clauses, `16` whole-article ops, `0.4926s`). |
| **Full 52** | `make -C fr-law-linker a4-full52` | Generic Bill CI CLI across all 52 articles (`426` clauses, `29` whole-article ops, `0.5577s`, `34` impacted articles across `6` codes). |

---

## Bill CI CLI Usage

Run incremental Datalog CI on any Sénat HTML bill against the locked 77-text corpus:

```sh
cd fr-law-linker
uv run python -m bills.cli \
  --html bills/raw/pjl26-192.html \
  --bill-id SENAT-PJL-26-192-FULL52 \
  --all-articles \
  --out-dir results/bills/full52
```

### Key Epistemic Notes
- `results/heuristics/precision_report.json` carries `"audit_tier": "AUTOMATED_SILVER"` and `"human_expert_verified": false` (disclosing `UNCLASSIFIED` `4/9` as `weak_class`).
- `audit/approvals/HUMAN_CHECKPOINT_1.json` remains unapproved until reviewed by a qualified French legal expert (`make -C fr-law-linker a3-verify-gold`).
