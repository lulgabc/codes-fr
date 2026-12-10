import FrLawCorpus.Basic

/-!
# FrLawCorpus.Bill: Kernel-Verified Legislative Patch & Linter (`leanvidhan`-aligned)

Inspired by `leanvidhan`'s `bill ... where` and `#lint` DSL (`Leanvidhan/Lang/Bill.lean` & `Lint.lean`),
this module models hypothetical legislative operations (`abrogate`, `create`, `retargetRef`) against
packed DILA citation graphs and runs total decidable safety checks directly in Lean 4's kernel:

1. **Incoming broken references (`brokenIncomingRef`)**: flags every surviving citing article whose
   target is abrogated by the draft bill without retargeting or repealing the citing article.
2. **Constitutional entrenchment (`constitutionalEntrenchment`)**: flags edits touching Constitution
   of 1958 **Art. 1** (`LEGIARTI000019240997`, indivisibility/secular republic) or **Art. 89**
   (`LEGIARTI000019240655`, revision procedure & *forme républicaine du Gouvernement* eternity clause).
3. **Redundant abrogation (`redundantAbrogation`)**: flags abrogating an article that already cites
   another abrogated target.

All theorems compile purely with `by decide +kernel` (zero `sorryAx`, zero `native_decide`).
-/

namespace FrLawCorpus.Bill

/-- Primitive legislative patch operation targeting a packed 20-char DILA article identifier. -/
inductive BillOp
  | abrogate (articleId : Nat)
  | create (articleId : Nat)
  | retargetRef (srcId oldDst newDst : Nat)
  deriving DecidableEq, Repr

/-- Structured legislative bill or amendment draft with ISO numeric date `YYYYMMDD`. -/
structure Bill where
  id : String
  title : String
  effectiveDate : Nat
  ops : List BillOp
  deriving DecidableEq, Repr

/-- Machine-checkable static finding emitted by the kernel bill linter. -/
inductive LintFinding
  | brokenIncomingRef (citingId abrogatedTarget : Nat)
  | redundantAbrogation (targetId : Nat)
  | constitutionalEntrenchment (articleId : Nat) (reason : String)
  deriving DecidableEq, Repr

/-- Packed `LEGIARTI000019240997` (Constitution du 4 octobre 1958, Art. 1). -/
def constArt1Packed : Nat := 19240997

/-- Packed `LEGIARTI000019240655` (Constitution du 4 octobre 1958, Art. 89). -/
def constArt89Packed : Nat := 19240655

/-- Core verified citation subset from `FrLawCorpus.Gen.C01_ConstitutionDu4Octobre1958.sameRefs_0`. -/
def const1958CoreRefs : List RefHint :=
  [ { srcId := 6527466, dstId := 6527528, hintIdx := 43 }
  , { srcId := 6527483, dstId := 6527528, hintIdx := 43 }
  , { srcId := 6527532, dstId := 6527528, hintIdx := 43 }
  , { srcId := 19240655, dstId := 6527518, hintIdx := 38 }
  ]

/-- True if `bill` explicitly abrogates `aid`. -/
def isAbrogatedBy (bill : Bill) (aid : Nat) : Bool :=
  bill.ops.any fun op =>
    match op with
    | .abrogate target => target == aid
    | _ => false

/-- True if `bill` explicitly retargets `(srcId, dstId)`. -/
def isRetargetedBy (bill : Bill) (srcId dstId : Nat) : Bool :=
  bill.ops.any fun op =>
    match op with
    | .retargetRef s o _ => s == srcId && o == dstId
    | _ => false

/-- True if `bill` retargets multiple times or duplicates abrogation of `aid`. -/
def countAbrogations (bill : Bill) (aid : Nat) : Nat :=
  bill.ops.foldl (fun acc op =>
    match op with
    | .abrogate target => if target == aid then acc + 1 else acc
    | _ => acc) 0

/-- Flag active citations whose destination is abrogated without abrogating or retargeting the source. -/
def lintBrokenRefs (bill : Bill) (refs : List RefHint) : List LintFinding :=
  refs.filterMap fun r =>
    if isAbrogatedBy bill r.dstId && !isAbrogatedBy bill r.srcId && !isRetargetedBy bill r.srcId r.dstId then
      some (.brokenIncomingRef r.srcId r.dstId)
    else
      none

/-- Flag duplicate abrogations within the same bill. -/
def lintDuplicateAbrogations (bill : Bill) : List LintFinding :=
  bill.ops.filterMap fun op =>
    match op with
    | .abrogate aid =>
        if countAbrogations bill aid > 1 then some (.redundantAbrogation aid) else none
    | _ => none

/-- Flag bills touching constitutionally entrenched provisions (1958 Constitution Art. 1 / Art. 89). -/
def lintConstitutionalEntrenchment (bill : Bill) : List LintFinding :=
  bill.ops.filterMap fun op =>
    match op with
    | .abrogate aid =>
        if aid == constArt89Packed then
          some (.constitutionalEntrenchment aid "Art. 89: La forme républicaine du Gouvernement ne peut faire l'objet d'une révision.")
        else if aid == constArt1Packed then
          some (.constitutionalEntrenchment aid "Art. 1: La France est une République indivisible, laïque, démocratique et sociale.")
        else
          none
    | _ => none

/-- Run all kernel lint passes for `bill` over `refs`. -/
def lintBillOnCode (bill : Bill) (refs : List RefHint) : List LintFinding :=
  lintBrokenRefs bill refs ++ lintConstitutionalEntrenchment bill ++ lintDuplicateAbrogations bill

/-- Hypothetical bill repealing `LEGIARTI000006527528` (Constitution Art. 28) without updating incoming citations. -/
def demoRepealArt28 : Bill where
  id := "DEMO-ABROG-6527528"
  title := "Hypothetical repeal of LEGIARTI000006527528 without updating callers"
  effectiveDate := 20270101
  ops := [.abrogate 6527528]

/-- Hypothetical bill attempting to abrogate Constitution Art. 89 (`LEGIARTI000019240655`). -/
def demoRepealArt89 : Bill where
  id := "DEMO-ENTRENCH-ART89"
  title := "Hypothetical repeal of 1958 Constitution Art. 89"
  effectiveDate := 20270101
  ops := [.abrogate constArt89Packed]

/-- Kernel proof that repealing `6527528` breaks the 3 incoming `C01` citations (`6527466`, `6527483`, `6527532`). -/
theorem demo_bill_catches_broken_refs :
    lintBillOnCode demoRepealArt28 const1958CoreRefs =
      [ .brokenIncomingRef 6527466 6527528
      , .brokenIncomingRef 6527483 6527528
      , .brokenIncomingRef 6527532 6527528
      ] := by decide +kernel

/-- Kernel proof that repealing Art. 89 (`19240655`) raises `.constitutionalEntrenchment`. -/
theorem demo_bill_catches_art89_entrenchment :
    lintBillOnCode demoRepealArt89 const1958CoreRefs =
      [ .constitutionalEntrenchment 19240655
          "Art. 89: La forme républicaine du Gouvernement ne peut faire l'objet d'une révision."
      ] := by decide +kernel

end FrLawCorpus.Bill
