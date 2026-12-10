-- Auto-generated from snapshot.duckdb (T0 = 2026-11-08). Do not edit by hand.
-- Code de déontologie des architectes (LEGITEXT000006074232)
import FrLawCorpus.Basic
import FrLawCorpus.Index

set_option maxRecDepth 8192
set_option maxHeartbeats 0

namespace FrLawCorpus.Gen.C58_CodeDeDeontologieDesArchitectes

def codeCid : String := "LEGITEXT000006074232"
def codeTitre : String := "Code de déontologie des architectes"
def activeArticleCount : Nat := 48
def knownArticleCount : Nat := 49

def localDefs : List String := []

private def knownTree : NatTree := (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6842426) (NatTree.leaf 54359176)) (NatTree.node (NatTree.leaf 54359114) (NatTree.leaf 54359238))) (NatTree.node (NatTree.node (NatTree.leaf 54359086) (NatTree.leaf 54359208)) (NatTree.leaf 54359148))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 54354058) (NatTree.leaf 54359192)) (NatTree.leaf 54359129)) (NatTree.node (NatTree.node (NatTree.leaf 54359102) (NatTree.leaf 54359224)) (NatTree.leaf 54359162)))) (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6842459) (NatTree.leaf 54359182)) (NatTree.leaf 54359120)) (NatTree.node (NatTree.node (NatTree.leaf 54359094) (NatTree.leaf 54359216)) (NatTree.leaf 54359154))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 54359080) (NatTree.leaf 54359202)) (NatTree.leaf 54359141)) (NatTree.node (NatTree.node (NatTree.leaf 54359108) (NatTree.leaf 54359232)) (NatTree.leaf 54359168))))) (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6842455) (NatTree.leaf 54359179)) (NatTree.leaf 54359117)) (NatTree.node (NatTree.node (NatTree.leaf 54359089) (NatTree.leaf 54359213)) (NatTree.leaf 54359151))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 54359075) (NatTree.leaf 54359199)) (NatTree.leaf 54359138)) (NatTree.node (NatTree.node (NatTree.leaf 54359105) (NatTree.leaf 54359229)) (NatTree.leaf 54359165)))) (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6842463) (NatTree.leaf 54359188)) (NatTree.leaf 54359125)) (NatTree.node (NatTree.node (NatTree.leaf 54359099) (NatTree.leaf 54359219)) (NatTree.leaf 54359157))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 54359083) (NatTree.leaf 54359205)) (NatTree.leaf 54359144)) (NatTree.node (NatTree.node (NatTree.leaf 54359111) (NatTree.leaf 54359235)) (NatTree.leaf 54359171))))))

private def sameRefs_0 : List RefHint := [{ srcId := 54359075, dstId := 54359182, hintIdx := 34 }, { srcId := 54359219, dstId := 6842426, hintIdx := 0 }]
private def crossRefs_0 : List CrossRefHint := [{ srcId := 54359125, dstCid := 20000006074075, dstId := 6815975, cidHint := 51, targetHint := 7645 }, { srcId := 54359144, dstCid := 20000006069414, dstId := 6279174, cidHint := 1, targetHint := 633 }]
private def abrogRefs_0 : List RefHint := []
private def extRefs_0 : List ExtRef := [{ srcId := 6842463, dstId := 90000000000000, inLegi := false }, { srcId := 54359138, dstId := 30000000522423, inLegi := true }, { srcId := 54359157, dstId := 30000000519770, inLegi := true }, { srcId := 54359171, dstId := 30000000522423, inLegi := true }, { srcId := 54359182, dstId := 6847420, inLegi := true }, { srcId := 54359188, dstId := 34384815, inLegi := true }, { srcId := 54359192, dstId := 6203025, inLegi := true }, { srcId := 54359192, dstId := 6847425, inLegi := true }, { srcId := 54359208, dstId := 6847407, inLegi := true }, { srcId := 54359224, dstId := 6847392, inLegi := true }]
private def defRefs_0 : List DefRef := []

def sameCodeDanglingCount : Nat :=
  sumNat [danglingCount knownTree 6 sameRefs_0]

def crossCodeDanglingCount : Nat :=
  sumNat [crossDanglingCount Index.crossKnownTree 14 crossRefs_0]

def internalDanglingCount : Nat := sameCodeDanglingCount + crossCodeDanglingCount

def abrogatedTargetCount : Nat :=
  sumNat [abrogatedHitCount Index.abrogCitedTree 12 abrogRefs_0]

def externalMissingCount : Nat :=
  sumNat [FrLawCorpus.externalMissingCount extRefs_0]

def defFaultCount : Nat :=
  sumNat [(defRefFaults localDefs defRefs_0).length]

theorem sameCodeDangling_ok : sameCodeDanglingCount = 0 := by decide
theorem crossCodeDangling_ok : crossCodeDanglingCount = 0 := by decide
theorem crossCodeCids_valid : (crossCidFaults Index.codesTree 7 crossRefs_0) = [] := by decide
theorem internalDangling_ok : internalDanglingCount = 0 := by decide
theorem abrogatedTargets_ok : abrogatedTargetCount = 0 := by decide
theorem externalMissing_ok : externalMissingCount = 1 := by decide
theorem defRefFaults_ok : defFaultCount = 0 := by decide

end FrLawCorpus.Gen.C58_CodeDeDeontologieDesArchitectes
