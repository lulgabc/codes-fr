-- Auto-generated from snapshot.duckdb (T0 = 2026-11-08). Do not edit by hand.
-- Code du domaine public fluvial et de la navigation intérieure (LEGITEXT000006074237)
import FrLawCorpus.Basic
import FrLawCorpus.Index

set_option maxRecDepth 8192
set_option maxHeartbeats 0

namespace FrLawCorpus.Gen.C63_CodeDuDomainePublicFluvialEtDeLaNavigationIn

def codeCid : String := "LEGITEXT000006074237"
def codeTitre : String := "Code du domaine public fluvial et de la navigation intérieure"
def activeArticleCount : Nat := 1
def knownArticleCount : Nat := 113

def localDefs : List String := []

private def knownTree : NatTree := (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6845990) (NatTree.leaf 6846199)) (NatTree.node (NatTree.leaf 6846083) (NatTree.leaf 6846390))) (NatTree.node (NatTree.node (NatTree.leaf 6846033) (NatTree.leaf 6846318)) (NatTree.node (NatTree.leaf 6846144) (NatTree.leaf 23567006)))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6846017) (NatTree.leaf 6846268)) (NatTree.node (NatTree.leaf 6846136) (NatTree.leaf 23276377))) (NatTree.node (NatTree.node (NatTree.leaf 6846053) (NatTree.leaf 6846372)) (NatTree.leaf 6846179)))) (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6846006) (NatTree.leaf 6846241)) (NatTree.node (NatTree.leaf 6846104) (NatTree.leaf 22494302))) (NatTree.node (NatTree.node (NatTree.leaf 6846039) (NatTree.leaf 6846346)) (NatTree.leaf 6846154))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6846023) (NatTree.leaf 6846304)) (NatTree.node (NatTree.leaf 6846140) (NatTree.leaf 23276427))) (NatTree.node (NatTree.node (NatTree.leaf 6846074) (NatTree.leaf 6846386)) (NatTree.leaf 6846184))))) (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6845999) (NatTree.leaf 6846223)) (NatTree.node (NatTree.leaf 6846097) (NatTree.leaf 20631894))) (NatTree.node (NatTree.node (NatTree.leaf 6846035) (NatTree.leaf 6846338)) (NatTree.leaf 6846150))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6846021) (NatTree.leaf 6846297)) (NatTree.node (NatTree.leaf 6846138) (NatTree.leaf 23276390))) (NatTree.node (NatTree.node (NatTree.leaf 6846058) (NatTree.leaf 6846380)) (NatTree.leaf 6846182)))) (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6846011) (NatTree.leaf 6846256)) (NatTree.node (NatTree.leaf 6846121) (NatTree.leaf 23276362))) (NatTree.node (NatTree.node (NatTree.leaf 6846047) (NatTree.leaf 6846364)) (NatTree.leaf 6846167))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6846026) (NatTree.leaf 6846308)) (NatTree.node (NatTree.leaf 6846142) (NatTree.leaf 23480446))) (NatTree.node (NatTree.node (NatTree.leaf 6846078) (NatTree.leaf 6846388)) (NatTree.leaf 6846192)))))) (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6845997) (NatTree.leaf 6846201)) (NatTree.node (NatTree.leaf 6846084) (NatTree.leaf 20630555))) (NatTree.node (NatTree.node (NatTree.leaf 6846034) (NatTree.leaf 6846321)) (NatTree.leaf 6846147))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6846020) (NatTree.leaf 6846275)) (NatTree.node (NatTree.leaf 6846137) (NatTree.leaf 23276383))) (NatTree.node (NatTree.node (NatTree.leaf 6846056) (NatTree.leaf 6846375)) (NatTree.leaf 6846180)))) (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6846010) (NatTree.leaf 6846247)) (NatTree.node (NatTree.leaf 6846107) (NatTree.leaf 23276355))) (NatTree.node (NatTree.node (NatTree.leaf 6846042) (NatTree.leaf 6846363)) (NatTree.leaf 6846160))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6846024) (NatTree.leaf 6846307)) (NatTree.node (NatTree.leaf 6846141) (NatTree.leaf 23480433))) (NatTree.node (NatTree.node (NatTree.leaf 6846076) (NatTree.leaf 6846387)) (NatTree.leaf 6846185))))) (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6846002) (NatTree.leaf 6846231)) (NatTree.node (NatTree.leaf 6846101) (NatTree.leaf 20631903))) (NatTree.node (NatTree.node (NatTree.leaf 6846036) (NatTree.leaf 6846341)) (NatTree.leaf 6846151))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6846022) (NatTree.leaf 6846301)) (NatTree.node (NatTree.leaf 6846139) (NatTree.leaf 23276397))) (NatTree.node (NatTree.node (NatTree.leaf 6846068) (NatTree.leaf 6846381)) (NatTree.leaf 6846183)))) (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6846015) (NatTree.leaf 6846257)) (NatTree.node (NatTree.leaf 6846131) (NatTree.leaf 23276370))) (NatTree.node (NatTree.node (NatTree.leaf 6846050) (NatTree.leaf 6846370)) (NatTree.leaf 6846175))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6846031) (NatTree.leaf 6846310)) (NatTree.node (NatTree.leaf 6846143) (NatTree.leaf 23566976))) (NatTree.node (NatTree.node (NatTree.leaf 6846079) (NatTree.leaf 6846389)) (NatTree.leaf 6846195)))))))

private def sameRefs_0 : List RefHint := []
private def crossRefs_0 : List CrossRefHint := []
private def abrogRefs_0 : List RefHint := []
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
theorem abrogatedTargets_ok : abrogatedTargetCount = 0 := by decide
theorem externalMissing_ok : externalMissingCount = 0 := by decide
theorem defRefFaults_ok : defFaultCount = 0 := by decide

end FrLawCorpus.Gen.C63_CodeDuDomainePublicFluvialEtDeLaNavigationIn
