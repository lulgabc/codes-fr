-- Auto-generated from snapshot.duckdb (T0 = 2026-11-08). Do not edit by hand.
-- Code du travail maritime (LEGITEXT000006072051)
import FrLawCorpus.Basic
import FrLawCorpus.Index

set_option maxRecDepth 8192
set_option maxHeartbeats 0

namespace FrLawCorpus.Gen.C43_CodeDuTravailMaritime

def codeCid : String := "LEGITEXT000006072051"
def codeTitre : String := "Code du travail maritime"
def activeArticleCount : Nat := 4
def knownArticleCount : Nat := 109

def localDefs : List String := []

private def knownTree : NatTree := (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6652360) (NatTree.leaf 6652507)) (NatTree.node (NatTree.leaf 6652444) (NatTree.leaf 20763065))) (NatTree.node (NatTree.node (NatTree.leaf 6652410) (NatTree.leaf 6652604)) (NatTree.leaf 6652476))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6652384) (NatTree.leaf 6652553)) (NatTree.node (NatTree.leaf 6652458) (NatTree.leaf 21986248))) (NatTree.node (NatTree.node (NatTree.leaf 6652429) (NatTree.leaf 6652621)) (NatTree.leaf 6652485)))) (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6652377) (NatTree.leaf 6652535)) (NatTree.node (NatTree.leaf 6652453) (NatTree.leaf 20763092))) (NatTree.node (NatTree.node (NatTree.leaf 6652416) (NatTree.leaf 6652615)) (NatTree.leaf 6652481))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6652389) (NatTree.leaf 6652593)) (NatTree.node (NatTree.leaf 6652466) (NatTree.leaf 27725002))) (NatTree.node (NatTree.node (NatTree.leaf 6652435) (NatTree.leaf 20631225)) (NatTree.leaf 6652498))))) (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6652372) (NatTree.leaf 6652529)) (NatTree.node (NatTree.leaf 6652449) (NatTree.leaf 20763072))) (NatTree.node (NatTree.node (NatTree.leaf 6652413) (NatTree.leaf 6652610)) (NatTree.leaf 6652479))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6652386) (NatTree.leaf 6652584)) (NatTree.node (NatTree.leaf 6652463) (NatTree.leaf 22234268))) (NatTree.node (NatTree.node (NatTree.leaf 6652433) (NatTree.leaf 6652635)) (NatTree.leaf 6652493)))) (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6652381) (NatTree.leaf 6652539)) (NatTree.node (NatTree.leaf 6652456) (NatTree.leaf 20763096))) (NatTree.node (NatTree.node (NatTree.leaf 6652419) (NatTree.leaf 6652617)) (NatTree.leaf 6652483))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6652404) (NatTree.leaf 6652597)) (NatTree.leaf 6652473)) (NatTree.node (NatTree.node (NatTree.leaf 6652441) (NatTree.leaf 20763056)) (NatTree.leaf 6652504)))))) (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6652361) (NatTree.leaf 6652520)) (NatTree.node (NatTree.leaf 6652446) (NatTree.leaf 20763068))) (NatTree.node (NatTree.node (NatTree.leaf 6652412) (NatTree.leaf 6652608)) (NatTree.leaf 6652478))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6652385) (NatTree.leaf 6652577)) (NatTree.node (NatTree.leaf 6652459) (NatTree.leaf 21986415))) (NatTree.node (NatTree.node (NatTree.leaf 6652430) (NatTree.leaf 6652625)) (NatTree.leaf 6652489)))) (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6652380) (NatTree.leaf 6652537)) (NatTree.node (NatTree.leaf 6652454) (NatTree.leaf 20763094))) (NatTree.node (NatTree.node (NatTree.leaf 6652418) (NatTree.leaf 6652616)) (NatTree.leaf 6652482))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6652391) (NatTree.leaf 6652595)) (NatTree.leaf 6652472)) (NatTree.node (NatTree.node (NatTree.leaf 6652439) (NatTree.leaf 20763053)) (NatTree.leaf 6652501))))) (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6652374) (NatTree.leaf 6652533)) (NatTree.node (NatTree.leaf 6652452) (NatTree.leaf 20763077))) (NatTree.node (NatTree.node (NatTree.leaf 6652414) (NatTree.leaf 6652612)) (NatTree.leaf 6652480))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6652387) (NatTree.leaf 6652590)) (NatTree.node (NatTree.leaf 6652464) (NatTree.leaf 22234275))) (NatTree.node (NatTree.node (NatTree.leaf 6652434) (NatTree.leaf 18608795)) (NatTree.leaf 6652495)))) (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6652383) (NatTree.leaf 6652544)) (NatTree.node (NatTree.leaf 6652457) (NatTree.leaf 20763099))) (NatTree.node (NatTree.node (NatTree.leaf 6652422) (NatTree.leaf 6652620)) (NatTree.leaf 6652484))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6652405) (NatTree.leaf 6652600)) (NatTree.leaf 6652475)) (NatTree.node (NatTree.node (NatTree.leaf 6652443) (NatTree.leaf 20763059)) (NatTree.leaf 6652505)))))))

private def sameRefs_0 : List RefHint := [{ srcId := 27725002, dstId := 6652380, hintIdx := 5 }, { srcId := 27725002, dstId := 6652418, hintIdx := 21 }, { srcId := 27725002, dstId := 6652505, hintIdx := 63 }]
private def crossRefs_0 : List CrossRefHint := []
private def abrogRefs_0 : List RefHint := [{ srcId := 27725002, dstId := 6652418, hintIdx := 953 }]
private def extRefs_0 : List ExtRef := []
private def defRefs_0 : List DefRef := []

def sameCodeDanglingCount : Nat :=
  sumNat [danglingCount knownTree 7 sameRefs_0]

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

end FrLawCorpus.Gen.C43_CodeDuTravailMaritime
