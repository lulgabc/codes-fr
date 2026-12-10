/-!
# FrLawCorpus.Basic: Core Kernel Types & Decidable Checkers for French Codified Law

Zero Mathlib, zero `sorryAx`, zero `native_decide`.
Every structural fault check across all 77 active French texts (`T0 = 2026-11-08`)
is a total decidable function verified purely by `by decide` in Lean 4's kernel.
-/

namespace FrLawCorpus

/-- Balanced binary tree of packed DILA `Nat` identifiers for $O(\log N)$ kernel lookup. -/
inductive NatTree where
  | empty : NatTree
  | leaf (val : Nat) : NatTree
  | node (left right : NatTree) : NatTree
  deriving DecidableEq, Repr

/-- Deterministic bounded-depth binary-tree lookup (`idx` parity routes bit-by-bit). -/
def NatTree.get : NatTree → Nat → Nat → Option Nat
  | .empty, _, _ => none
  | .leaf v, _, _ => some v
  | .node _ _, 0, _ => none
  | .node l r, fuel + 1, idx =>
      if idx % 2 == 0 then l.get fuel (idx / 2) else r.get fuel (idx / 2)

/-- Zero-pad a natural number to `width` decimal digits. -/
def padNat12 (n : Nat) : String :=
  let s := toString n
  let pad := 12 - s.length
  String.ofList (List.replicate pad '0') ++ s

/-- Decode packed `prefixCode * 10^13 + num` back to a 20-char DILA identifier string. -/
def decodeDilaId (packed : Nat) : String :=
  let stride : Nat := 10000000000000
  let pfx := packed / stride
  let num := packed % stride
  let tag :=
    match pfx with
    | 0 => "LEGIARTI"
    | 1 => "JORFARTI"
    | 2 => "LEGITEXT"
    | 3 => "JORFTEXT"
    | 4 => "LEGISCTA"
    | 5 => "JORFSCTA"
    | 6 => "JORFCONT"
    | _ => "OTHER"
  tag ++ padNat12 num

/-- Catalog metadata for one French codified text (76 active codes + 1958 Constitution). -/
structure CodeEntry where
  slug : String
  cid : Nat
  cidStr : String
  titre : String
  activeCount : Nat
  knownCount : Nat
  defCount : Nat
  deriving DecidableEq, Repr

/-- Internal or abrogated citation with $O(\log N)$ target-tree lookup hint `hintIdx`. -/
structure RefHint where
  srcId : Nat
  dstId : Nat
  hintIdx : Nat
  deriving DecidableEq, Repr

/-- Cross-code citation checking both target code CID (`codesTree`) and target article (`crossKnownTree`). -/
structure CrossRefHint where
  srcId : Nat
  dstCid : Nat
  dstId : Nat
  cidHint : Nat
  targetHint : Nat
  deriving DecidableEq, Repr

/-- External reference edge (`inLegi = false` denotes an unindexed external citation). -/
structure ExtRef where
  srcId : Nat
  dstId : Nat
  inLegi : Bool
  deriving DecidableEq, Repr

/-- Statutory defined-term reference checked at single-code scope (`defIdx` into `defs`). -/
structure DefRef where
  srcId : Nat
  term : String
  defIdx : Nat
  deriving DecidableEq, Repr

/-- Tail-recursive list sum. -/
def sumNat (xs : List Nat) : Nat :=
  xs.foldl (· + ·) 0

/-- Return all `(srcId, dstId)` pairs whose target fails lookup at `(depth, hintIdx)`. -/
def danglingList (t : NatTree) (depth : Nat) (refs : List RefHint) : List (Nat × Nat) :=
  refs.filterMap fun r =>
    if t.get depth r.hintIdx == some r.dstId then none else some (r.srcId, r.dstId)

/-- Count unresolved citations in `refs` against `t` in $O(|refs| \log |t|)$ kernel steps. -/
def danglingCount (t : NatTree) (depth : Nat) (refs : List RefHint) : Nat :=
  refs.foldl (fun acc r =>
    if t.get depth r.hintIdx == some r.dstId then acc else acc + 1) 0

/-- Check cross-code citations whose `dstCid` is missing from the 77-code `codesTree`. -/
def crossCidFaults (codesTree : NatTree) (codeDepth : Nat) (refs : List CrossRefHint) : List (Nat × Nat) :=
  refs.filterMap fun r =>
    if codesTree.get codeDepth r.cidHint == some r.dstCid then none else some (r.srcId, r.dstCid)

/-- Count cross-code citations whose target article fails resolution in `targetTree`. -/
def crossDanglingCount (targetTree : NatTree) (targetDepth : Nat) (refs : List CrossRefHint) : Nat :=
  refs.foldl (fun acc r =>
    if targetTree.get targetDepth r.targetHint == some r.dstId then acc else acc + 1) 0

/-- Count citations verified to point to an `ABROGE` or `PERIME` article in `abrogTree`. -/
def abrogatedHitCount (abrogTree : NatTree) (depth : Nat) (refs : List RefHint) : Nat :=
  refs.foldl (fun acc r =>
    if abrogTree.get depth r.hintIdx == some r.dstId then acc + 1 else acc) 0

/-- Count external references absent from LEGI consolidated texts (`!r.inLegi`). -/
def externalMissingCount (refs : List ExtRef) : Nat :=
  refs.foldl (fun acc r => if r.inLegi then acc else acc + 1) 0

/-- Local-scope definition references whose `term` is absent at `r.defIdx` in `defs`. -/
def defRefFaults (defs : List String) (refs : List DefRef) : List (Nat × String) :=
  refs.filterMap fun r =>
    if defs[r.defIdx]? == some r.term then none else some (r.srcId, r.term)

end FrLawCorpus
