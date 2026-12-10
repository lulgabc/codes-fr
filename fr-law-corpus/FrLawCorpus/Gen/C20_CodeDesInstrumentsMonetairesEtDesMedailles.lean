-- Auto-generated from snapshot.duckdb (T0 = 2026-11-08). Do not edit by hand.
-- Code des instruments monétaires et des médailles (LEGITEXT000006070666)
import FrLawCorpus.Basic
import FrLawCorpus.Index

set_option maxRecDepth 8192
set_option maxHeartbeats 0

namespace FrLawCorpus.Gen.C20_CodeDesInstrumentsMonetairesEtDesMedailles

def codeCid : String := "LEGITEXT000006070666"
def codeTitre : String := "Code des instruments monétaires et des médailles"
def activeArticleCount : Nat := 6
def knownArticleCount : Nat := 16

def localDefs : List String := []

private def knownTree : NatTree := (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6398122) (NatTree.leaf 6398305)) (NatTree.node (NatTree.leaf 6398201) (NatTree.leaf 6398349))) (NatTree.node (NatTree.node (NatTree.leaf 6398191) (NatTree.leaf 6398344)) (NatTree.node (NatTree.leaf 6398239) (NatTree.leaf 6398351)))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6398130) (NatTree.leaf 6398331)) (NatTree.node (NatTree.leaf 6398225) (NatTree.leaf 6398350))) (NatTree.node (NatTree.node (NatTree.leaf 6398192) (NatTree.leaf 6398346)) (NatTree.node (NatTree.leaf 6398298) (NatTree.leaf 20630534)))))

private def sameRefs_0 : List RefHint := [{ srcId := 20630534, dstId := 6398191, hintIdx := 2 }]
private def crossRefs_0 : List CrossRefHint := [{ srcId := 6398239, dstCid := 20000006070719, dstId := 6417256, cidHint := 21, targetHint := 2589 }]
private def abrogRefs_0 : List RefHint := []
private def extRefs_0 : List ExtRef := [{ srcId := 6398351, dstId := 10000001680949, inLegi := false }, { srcId := 6398351, dstId := 10000002077666, inLegi := true }, { srcId := 6398351, dstId := 30000000335766, inLegi := false }, { srcId := 6398351, dstId := 30000000501734, inLegi := false }, { srcId := 6398351, dstId := 30000000511672, inLegi := true }, { srcId := 6398351, dstId := 30000000512613, inLegi := false }, { srcId := 6398351, dstId := 30000000516419, inLegi := false }, { srcId := 6398351, dstId := 30000000523274, inLegi := false }, { srcId := 6398351, dstId := 30000000685268, inLegi := false }, { srcId := 6398351, dstId := 30000000692681, inLegi := false }, { srcId := 6398351, dstId := 30000000869648, inLegi := false }, { srcId := 6398351, dstId := 30000000877827, inLegi := false }, { srcId := 6398351, dstId := 30000000882585, inLegi := true }]
private def defRefs_0 : List DefRef := []

def sameCodeDanglingCount : Nat :=
  sumNat [danglingCount knownTree 4 sameRefs_0]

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
theorem externalMissing_ok : externalMissingCount = 10 := by decide
theorem defRefFaults_ok : defFaultCount = 0 := by decide

end FrLawCorpus.Gen.C20_CodeDesInstrumentsMonetairesEtDesMedailles
