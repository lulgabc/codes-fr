-- Auto-generated from snapshot.duckdb (T0 = 2026-11-08). Do not edit by hand.
-- Code disciplinaire et pénal de la marine marchande. (LEGITEXT000006071188)
import FrLawCorpus.Basic
import FrLawCorpus.Index

set_option maxRecDepth 8192
set_option maxHeartbeats 0

namespace FrLawCorpus.Gen.C30_CodeDisciplinaireEtPenalDeLaMarineMarchande

def codeCid : String := "LEGITEXT000006071188"
def codeTitre : String := "Code disciplinaire et pénal de la marine marchande."
def activeArticleCount : Nat := 7
def knownArticleCount : Nat := 37

def localDefs : List String := []

private def knownTree : NatTree := (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6523808) (NatTree.leaf 18604799)) (NatTree.leaf 6523896)) (NatTree.node (NatTree.leaf 6523855) (NatTree.leaf 6523938))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6523842) (NatTree.leaf 34886866)) (NatTree.leaf 6523921)) (NatTree.node (NatTree.leaf 6523883) (NatTree.leaf 6523949)))) (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6523818) (NatTree.leaf 34886854)) (NatTree.leaf 6523905)) (NatTree.node (NatTree.leaf 6523869) (NatTree.leaf 6523944))) (NatTree.node (NatTree.node (NatTree.leaf 6523850) (NatTree.leaf 6523932)) (NatTree.node (NatTree.leaf 6523888) (NatTree.leaf 6523964))))) (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6523816) (NatTree.leaf 19294063)) (NatTree.leaf 6523899)) (NatTree.node (NatTree.leaf 6523865) (NatTree.leaf 6523940))) (NatTree.node (NatTree.node (NatTree.leaf 6523848) (NatTree.leaf 6523930)) (NatTree.node (NatTree.leaf 6523887) (NatTree.leaf 6523952)))) (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6523835) (NatTree.leaf 34886860)) (NatTree.leaf 6523913)) (NatTree.node (NatTree.leaf 6523875) (NatTree.leaf 6523946))) (NatTree.node (NatTree.node (NatTree.leaf 6523852) (NatTree.leaf 6523935)) (NatTree.node (NatTree.leaf 6523893) (NatTree.leaf 6523967))))))

private def sameRefs_0 : List RefHint := []
private def crossRefs_0 : List CrossRefHint := [{ srcId := 6523850, dstCid := 20000006070721, dstId := 6420974, cidHint := 22, targetHint := 3106 }, { srcId := 6523850, dstCid := 20000006070721, dstId := 6421035, cidHint := 22, targetHint := 3109 }, { srcId := 6523850, dstCid := 20000006070721, dstId := 6421314, cidHint := 22, targetHint := 3119 }, { srcId := 6523850, dstCid := 20000006070721, dstId := 6421325, cidHint := 22, targetHint := 3120 }, { srcId := 6523850, dstCid := 20000006070721, dstId := 6434330, cidHint := 22, targetHint := 3394 }, { srcId := 6523850, dstCid := 20000006070721, dstId := 6434344, cidHint := 22, targetHint := 3395 }]
private def abrogRefs_0 : List RefHint := []
private def extRefs_0 : List ExtRef := [{ srcId := 6523850, dstId := 90000000000000, inLegi := false }]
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

end FrLawCorpus.Gen.C30_CodeDisciplinaireEtPenalDeLaMarineMarchande
