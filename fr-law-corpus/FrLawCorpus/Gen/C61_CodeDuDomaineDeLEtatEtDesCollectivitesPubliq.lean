-- Auto-generated from snapshot.duckdb (T0 = 2026-11-08). Do not edit by hand.
-- Code du domaine de l'Etat et des collectivités publiques applicable à la collectivité territoriale de Mayotte (LEGITEXT000006074235)
import FrLawCorpus.Basic
import FrLawCorpus.Index

set_option maxRecDepth 8192
set_option maxHeartbeats 0

namespace FrLawCorpus.Gen.C61_CodeDuDomaineDeLEtatEtDesCollectivitesPubliq

def codeCid : String := "LEGITEXT000006074235"
def codeTitre : String := "Code du domaine de l'Etat et des collectivités publiques applicable à la collectivité territoriale de Mayotte"
def activeArticleCount : Nat := 3
def knownArticleCount : Nat := 10

def localDefs : List String := []

private def knownTree : NatTree := (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6845358) (NatTree.leaf 6845441)) (NatTree.leaf 6845421)) (NatTree.node (NatTree.leaf 6845367) (NatTree.leaf 6845425))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6845361) (NatTree.leaf 19419078)) (NatTree.leaf 6845424)) (NatTree.node (NatTree.leaf 6845402) (NatTree.leaf 6845438))))

private def sameRefs_0 : List RefHint := [{ srcId := 6845424, dstId := 6845358, hintIdx := 0 }, { srcId := 6845424, dstId := 6845425, hintIdx := 6 }]
private def crossRefs_0 : List CrossRefHint := []
private def abrogRefs_0 : List RefHint := [{ srcId := 6845424, dstId := 6845358, hintIdx := 1552 }]
private def extRefs_0 : List ExtRef := []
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
theorem abrogatedTargets_ok : abrogatedTargetCount = 1 := by decide
theorem externalMissing_ok : externalMissingCount = 0 := by decide
theorem defRefFaults_ok : defFaultCount = 0 := by decide

end FrLawCorpus.Gen.C61_CodeDuDomaineDeLEtatEtDesCollectivitesPubliq
