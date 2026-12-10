import FrLawCorpus.Basic

/-!
# FrLawCorpus.Taxonomy: Lexifina 5-Family Statutory Fault Taxonomy & Epistemic Tiers

Aligns `codes-fr`'s empirical findings (Datalog, Lean 4 kernel, Differential Oracles, Silver Audit)
into the 5-family taxonomy popularized by `lexifina/lean-us-law`:
`reference` · `numbering` · `wording` · `logic` · `outdated`.

Crucially, every entry carries an explicit `EvidenceTier` so `notYetAutomated` classes
(e.g., typo/wording slips not yet audited across 165,470 French articles) are reported transparently
instead of silently omitted or overclaimed.
-/

namespace FrLawCorpus.Taxonomy

/-- Lexifina-aligned 5-family legal defect classification. -/
inductive FaultFamily
  | reference
  | numbering
  | wording
  | logic
  | outdated
  deriving DecidableEq, Repr

/-- Epistemic provenance tier for each finding count. -/
inductive EvidenceTier
  | kernelProved
  | datalogMechanical
  | differentialOracle
  | automatedSilver
  | notYetAutomated
  deriving DecidableEq, Repr

/-- Machine-checkable entry in the codes-fr fault taxonomy catalog. -/
structure TaxonomyEntry where
  id : String
  family : FaultFamily
  kind : String
  count : Nat
  tier : EvidenceTier
  note : String
  deriving DecidableEq, Repr

/-- Audited `T0 = 2026-11-08` French codified law catalog across all 5 defect families. -/
def codesFrTaxonomy : List TaxonomyEntry :=
  [ { id := "REF_INTERNAL_DANGLING"
    , family := .reference
    , kind := "Unresolved internal XML/structured citations across 77 active texts"
    , count := 45013
    , tier := .kernelProved
    , note := "100% parity between Soufflé audit.dl and FrLawCorpus Lean 4 kernel (`38,275` same-family + `6,738` cross-code)."
    }
  , { id := "REF_EXTERNAL_MISSING"
    , family := .reference
    , kind := "External statutory/decree citations absent from LEGI consolidated corpus"
    , count := 1185
    , tier := .kernelProved
    , note := "Verified in both Soufflé external_missing.csv and Lean 4 FrLawCorpus.externalMissingCount (`91.67%` automated-silver precision)."
    }
  , { id := "REF_DEF_SCOPE_FAULT"
    , family := .reference
    , kind := "Cross-code statutory definition citations outside local code scope"
    , count := 132
    , tier := .kernelProved
    , note := "Extracted across 376 statutory terms in 26 codes (`692` total definition links; `132` outside citing code scope)."
    }
  , { id := "NUM_DUPLICATE_GROUPS"
    , family := .numbering
    , kind := "Duplicate canonical article number groups active at T0"
    , count := 3
    , tier := .datalogMechanical
    , note := "Deterministic DuckDB T0 duplicate canonical numbering check across 165,470 active articles."
    }
  , { id := "WORD_TYPO_AUDIT"
    , family := .wording
    , kind := "Typographical, agreement, or numeric-in-words slips"
    , count := 0
    , tier := .notYetAutomated
    , note := "Honest boundary: prose wording/typo audit across all 165,470 active French articles is not yet automated."
    }
  , { id := "LOG_CITATION_SCCS"
    , family := .logic
    , kind := "Mutual cross-reference strongly connected components (cycles >= 2)"
    , count := 75
    , tier := .datalogMechanical
    , note := "Computed deterministically by Soufflé strongly-connected-component pass across internal article links."
    }
  , { id := "LOG_STATUTE_TO_REG_INV"
    , family := .logic
    , kind := "Normative hierarchy inversions: Loi (`L`) delegating down to Reglement (`R`/`D`/`A`)"
    , count := 60
    , tier := .datalogMechanical
    , note := "Statutory articles whose active structure cites lower-norm regulatory dispositions or vice versa inversion."
    }
  , { id := "LOG_ORACLE_SLICE1_ROUND"
    , family := .logic
    , kind := "IEEE-754 float half-cent rounding divergences in Publicodes oracle (Slice 1)"
    , count := 23
    , tier := .differentialOracle
    , note := "10,000-vector differential campaign: Prolog == Lean 4 exact rationals (`10,000/10,000`), Publicodes off by `-1` cent on 23 half-cent witnesses."
    }
  , { id := "LOG_ORACLE_SLICE2_PRE_ROUND"
    , family := .logic
    , kind := "Pre-rounding / IEEE-754 compound doubling divergences in Publicodes oracle (Slice 2)"
    , count := 775
    , tier := .differentialOracle
    , note := "5,000-vector inaptitude campaign: `766` pre-rounding-before-doubling + `9` compound float cases where Publicodes diverges from exact rational statutory rule."
    }
  , { id := "OUT_ABROGATED_TARGETS"
    , family := .outdated
    , kind := "Active articles citing repealed (`ABROGE` / `PERIME`) articles"
    , count := 4287
    , tier := .kernelProved
    , note := "Verified bit-for-bit across Soufflé `abrogated_targets.csv` (`4,266` prose + `21` table) and Lean 4 `FrLawCorpus.abrogatedHitCount`."
    }
  , { id := "OUT_REG_TO_ABROGATED"
    , family := .outdated
    , kind := "Regulatory articles (`R`/`D`/`A`) still pointing at abrogated statutory anchors"
    , count := 1014
    , tier := .datalogMechanical
    , note := "Subset of regulatory hierarchy maintenance debt where secondary legislation was never updated after repeal of parent law."
    }
  ]

/-- Aggregate finding count for one `FaultFamily`. -/
def familyTotal (f : FaultFamily) : Nat :=
  codesFrTaxonomy.foldl (fun acc e => if e.family == f then acc + e.count else acc) 0

/-- Total count across all 5 families. -/
def taxonomyGrandTotal : Nat :=
  codesFrTaxonomy.foldl (fun acc e => acc + e.count) 0

theorem taxonomy_reference_count : familyTotal .reference = 46330 := by decide +kernel
theorem taxonomy_numbering_count : familyTotal .numbering = 3 := by decide +kernel
theorem taxonomy_wording_not_yet_automated :
    familyTotal .wording = 0 := by decide +kernel
theorem taxonomy_logic_count : familyTotal .logic = 933 := by decide +kernel
theorem taxonomy_outdated_count : familyTotal .outdated = 5301 := by decide +kernel
theorem taxonomy_grand_total_exact : taxonomyGrandTotal = 52567 := by decide +kernel

/-- Verify all 5 Lexifina families are explicitly represented in `codesFrTaxonomy`. -/
theorem taxonomy_all_five_families_covered :
    [FaultFamily.reference, .numbering, .wording, .logic, .outdated].all
      (fun f => codesFrTaxonomy.any (fun e => e.family == f)) = true := by decide +kernel

end FrLawCorpus.Taxonomy
