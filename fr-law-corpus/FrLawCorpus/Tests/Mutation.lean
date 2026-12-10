import FrLawCorpus.Basic
import FrLawCorpus.Cite
import FrLawCorpus.Bill
import FrLawCorpus.Taxonomy

/-!
# FrLawCorpus.Tests.Mutation: Zero-Survivor Kernel Mutation Testing (`leanvidhan`-aligned)

Inspired by `leanvidhan/Leanvidhan/Tests/Mutation.lean`: a proof checker that accepts
corrupted inputs cannot be trusted on valid ones.

We inject controlled faults across all four structural & textual verification kernels in `FrLawCorpus`:
1. **`NatTree` internal citation checker (`danglingCount`)**: shift `hintIdx`, corrupt `dstId`, drop leaves.
2. **Cross-code citation checker (`crossCidFaults` / `crossDanglingCount`)**: corrupt `dstCid`, corrupt `dstId`.
3. **Statutory definition scope checker (`defRefFaults`)**: shift `defIdx`, corrupt `term`.
4. **Verbatim `Cite.canonicalQuotes` byte checker (`hasBytesAt`)**: `spoilFirstByte` (`typoFirstByte`) and
   `shiftBytePos` across all 10 anchored French statutory & constitutional texts.

Every theorem below is verified purely in Lean 4's kernel (`by decide +kernel`) with zero survivors,
zero `sorryAx`, and zero `native_decide`.
-/

namespace FrLawCorpus.Tests.Mutation

open FrLawCorpus.Cite

/-- Balanced 8-leaf `NatTree` (depth 3) of packed Constitution 1958 `LEGIARTI` IDs. -/
def sampleTree : NatTree :=
  .node
    (.node (.node (.leaf 6527466) (.leaf 6527532))
           (.node (.leaf 6527483) (.leaf 19240997)))
    (.node (.node (.leaf 6527470) (.leaf 19240655))
           (.node (.leaf 6527528) (.leaf 19241026)))

/-- Balanced 8-leaf `NatTree` of French text CIDs (`LEGITEXT`/`JORFTEXT`). -/
def sampleCodesTree : NatTree :=
  .node
    (.node (.node (.leaf 1001) (.leaf 1005))
           (.node (.leaf 1003) (.leaf 1007)))
    (.node (.node (.leaf 1002) (.leaf 1006))
           (.node (.leaf 1004) (.leaf 1008)))

/-- Clean internal reference fixtures into `sampleTree`. -/
def sampleRefs : List RefHint :=
  [ { srcId := 6527466, dstId := 6527470, hintIdx := 1 }
  , { srcId := 6527483, dstId := 6527528, hintIdx := 3 }
  , { srcId := 6527532, dstId := 19240997, hintIdx := 6 }
  , { srcId := 19240655, dstId := 19241026, hintIdx := 7 }
  ]

/-- Clean cross-code reference fixtures into `sampleCodesTree` x `sampleTree`. -/
def sampleCrossRefs : List CrossRefHint :=
  [ { srcId := 6527466, dstCid := 1002, dstId := 6527470, cidHint := 1, targetHint := 1 }
  , { srcId := 6527483, dstCid := 1004, dstId := 6527528, cidHint := 3, targetHint := 3 }
  , { srcId := 19240655, dstCid := 1007, dstId := 19240997, cidHint := 6, targetHint := 6 }
  ]

/-- Clean local statutory definition catalog + scope-valid `DefRef` fixtures. -/
def sampleDefs : List String := ["salaire de référence", "faute grave", "ancienneté"]

def sampleDefRefs : List DefRef :=
  [ { srcId := 35644154, term := "faute grave", defIdx := 1 }
  , { srcId := 35644695, term := "salaire de référence", defIdx := 0 }
  , { srcId := 6900981, term := "ancienneté", defIdx := 2 }
  ]

/-- Baseline check: clean fixtures produce zero faults across all checkers. -/
theorem clean_fixtures_zero_faults :
    danglingCount sampleTree 3 sampleRefs = 0 &&
    (crossCidFaults sampleCodesTree 3 sampleCrossRefs).isEmpty &&
    crossDanglingCount sampleTree 3 sampleCrossRefs = 0 &&
    (defRefFaults sampleDefs sampleDefRefs).isEmpty = true := by decide +kernel

/-- Mutant family 1: shift lookup hint index modulo 8 (`4` mutants). -/
def treeShiftMutants : List RefHint :=
  sampleRefs.map fun r => { r with hintIdx := (r.hintIdx + 1) % 8 }

/-- Mutant family 2: corrupt destination ID by `+ 1` (`4` mutants). -/
def treeCorruptDstMutants : List RefHint :=
  sampleRefs.map fun r => { r with dstId := r.dstId + 1 }

/-- Mutant family 3: replace one target leaf (`6527528` at R-R-L, `hintIdx = 3`) by `.empty` (`1` mutant). -/
def sampleTreeDroppedLeaf : NatTree :=
  .node
    (.node (.node (.leaf 6527466) (.leaf 6527532))
           (.node (.leaf 6527483) (.leaf 19240997)))
    (.node (.node (.leaf 6527470) (.leaf 19240655))
           (.node .empty (.leaf 19241026)))

/-- Every single-reference mutant in `treeShiftMutants` fails individually (`0` survivors). -/
theorem mutation_tree_shift_zero_survivors :
    treeShiftMutants.all (fun r => danglingCount sampleTree 3 [r] == 1) = true := by decide +kernel

/-- Every destination-corrupted mutant fails individually (`0` survivors). -/
theorem mutation_tree_dst_zero_survivors :
    treeCorruptDstMutants.all (fun r => danglingCount sampleTree 3 [r] == 1) = true := by decide +kernel

/-- Dropping a single referenced leaf raises dangling count cleanly (`1` fault). -/
theorem mutation_tree_drop_leaf_caught :
    danglingCount sampleTreeDroppedLeaf 3 sampleRefs = 1 := by decide +kernel

/-- Cross-code mutants: corrupt `dstCid` (`3`) or `dstId` (`3`) -> `0` survivors. -/
def crossCidMutants : List CrossRefHint :=
  sampleCrossRefs.map fun r => { r with dstCid := r.dstCid + 99 }

def crossDstMutants : List CrossRefHint :=
  sampleCrossRefs.map fun r => { r with dstId := r.dstId + 1 }

theorem mutation_cross_zero_survivors :
    crossCidMutants.all (fun r => !(crossCidFaults sampleCodesTree 3 [r]).isEmpty) &&
    crossDstMutants.all (fun r => crossDanglingCount sampleTree 3 [r] == 1) = true := by decide +kernel

/-- Definition scope mutants: shift `defIdx` (`3`) or corrupt `term` (`3`) -> `0` survivors. -/
def defIdxMutants : List DefRef :=
  sampleDefRefs.map fun r => { r with defIdx := (r.defIdx + 1) % 3 }

def defTermMutants : List DefRef :=
  sampleDefRefs.map fun r => { r with term := r.term ++ "!" }

theorem mutation_defs_zero_survivors :
    defIdxMutants.all (fun r => !(defRefFaults sampleDefs [r]).isEmpty) &&
    defTermMutants.all (fun r => !(defRefFaults sampleDefs [r]).isEmpty) = true := by decide +kernel

/-- Mirror `leanvidhan`'s first-byte spoiler on base-256 `EncodedText`. -/
def spoilFirstByte (t : EncodedText) : EncodedText :=
  if t.byteLen == 0 then t
  else if t.code % 256 == 120 then { t with code := t.code + 1 }
  else { t with code := t.code - t.code % 256 + 120 }

/-- Check all 20 quote mutants (`10` typoFirstByte + `10` shiftBytePos across `canonicalQuotes`). -/
def quoteMutantSurvivors : List (String × String) :=
  canonicalQuotes.foldl (fun acc (art, pos, q) =>
    let typoHit := if hasBytesAt art.encoded pos (spoilFirstByte q) then [(art.legiId, "typoFirstByte")] else []
    let shiftHit := if hasBytesAt art.encoded (pos + 1) q then [(art.legiId, "shiftBytePos")] else []
    acc ++ typoHit ++ shiftHit) []

/-- Kernel proof that all 20 mutants across the 10 verbatim French legal anchors are rejected (`0` survivors). -/
theorem mutation_quotes_zero_survivors :
    quoteMutantSurvivors = [] := by decide +kernel

/-- Total mutant checks verified across all 4 kernel checker families (`4 + 4 + 1 + 3 + 3 + 3 + 3 + 20 = 41`). -/
def totalMutantsChecked : Nat :=
  treeShiftMutants.length +
  treeCorruptDstMutants.length +
  1 +
  crossCidMutants.length +
  crossDstMutants.length +
  defIdxMutants.length +
  defTermMutants.length +
  2 * canonicalQuotes.length

theorem mutation_total_checked :
    totalMutantsChecked = 41 := by decide +kernel

end FrLawCorpus.Tests.Mutation
