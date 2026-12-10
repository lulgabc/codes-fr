-- Auto-generated from snapshot.duckdb (T0 = 2026-11-08). Do not edit by hand.
-- Code général des impôts annexe I, CGIANI. (LEGITEXT000006069568)
import FrLawCorpus.Basic
import FrLawCorpus.Index

set_option maxRecDepth 8192
set_option maxHeartbeats 0

namespace FrLawCorpus.Gen.C05_CodeGeneralDesImpotsAnnexeICgiani

def codeCid : String := "LEGITEXT000006069568"
def codeTitre : String := "Code général des impôts annexe I, CGIANI."
def activeArticleCount : Nat := 71
def knownArticleCount : Nat := 106

def localDefs : List String := []

private def knownTree : NatTree := (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6293290) (NatTree.leaf 6293596)) (NatTree.node (NatTree.leaf 6293494) (NatTree.leaf 51821218))) (NatTree.node (NatTree.node (NatTree.leaf 6293425) (NatTree.leaf 6307718)) (NatTree.leaf 6293544))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6293324) (NatTree.leaf 6293632)) (NatTree.node (NatTree.leaf 6293528) (NatTree.leaf 51830681))) (NatTree.node (NatTree.node (NatTree.leaf 6293471) (NatTree.leaf 32881242)) (NatTree.leaf 6293564)))) (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6293307) (NatTree.leaf 6293619)) (NatTree.node (NatTree.leaf 6293512) (NatTree.leaf 51821241))) (NatTree.node (NatTree.node (NatTree.leaf 6293465) (NatTree.leaf 32881220)) (NatTree.leaf 6293553))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6293353) (NatTree.leaf 6303491)) (NatTree.leaf 6293534)) (NatTree.node (NatTree.node (NatTree.leaf 6293485) (NatTree.leaf 32881261)) (NatTree.leaf 6293585))))) (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6293297) (NatTree.leaf 6293601)) (NatTree.node (NatTree.leaf 6293500) (NatTree.leaf 51821227))) (NatTree.node (NatTree.node (NatTree.leaf 6293461) (NatTree.leaf 32881207)) (NatTree.leaf 6293546))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6293344) (NatTree.leaf 6293639)) (NatTree.leaf 6293531)) (NatTree.node (NatTree.node (NatTree.leaf 6293482) (NatTree.leaf 32881249)) (NatTree.leaf 6293577)))) (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6293315) (NatTree.leaf 6293626)) (NatTree.node (NatTree.leaf 6293520) (NatTree.leaf 51821259))) (NatTree.node (NatTree.node (NatTree.leaf 6293468) (NatTree.leaf 32881231)) (NatTree.leaf 6293557))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6293370) (NatTree.leaf 6304984)) (NatTree.leaf 6293537)) (NatTree.node (NatTree.node (NatTree.leaf 6293492) (NatTree.leaf 51821197)) (NatTree.leaf 6293591)))))) (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6293294) (NatTree.leaf 6293598)) (NatTree.node (NatTree.leaf 6293496) (NatTree.leaf 51821225))) (NatTree.node (NatTree.node (NatTree.leaf 6293458) (NatTree.leaf 6307749)) (NatTree.leaf 6293545))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6293328) (NatTree.leaf 6293634)) (NatTree.node (NatTree.leaf 6293529) (NatTree.leaf 54363080))) (NatTree.node (NatTree.node (NatTree.leaf 6293481) (NatTree.leaf 32881246)) (NatTree.leaf 6293572)))) (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6293313) (NatTree.leaf 6293623)) (NatTree.node (NatTree.leaf 6293516) (NatTree.leaf 51821246))) (NatTree.node (NatTree.node (NatTree.leaf 6293466) (NatTree.leaf 32881225)) (NatTree.leaf 6293556))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6293356) (NatTree.leaf 6304689)) (NatTree.leaf 6293536)) (NatTree.node (NatTree.node (NatTree.leaf 6293487) (NatTree.leaf 32881280)) (NatTree.leaf 6293588))))) (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6293304) (NatTree.leaf 6293604)) (NatTree.node (NatTree.leaf 6293503) (NatTree.leaf 51821232))) (NatTree.node (NatTree.node (NatTree.leaf 6293464) (NatTree.leaf 32881214)) (NatTree.leaf 6293548))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6293349) (NatTree.leaf 6293640)) (NatTree.leaf 6293532)) (NatTree.node (NatTree.node (NatTree.leaf 6293483) (NatTree.leaf 32881253)) (NatTree.leaf 6293583)))) (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6293318) (NatTree.leaf 6293629)) (NatTree.node (NatTree.leaf 6293525) (NatTree.leaf 51830671))) (NatTree.node (NatTree.node (NatTree.leaf 6293470) (NatTree.leaf 32881236)) (NatTree.leaf 6293559))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6293374) (NatTree.leaf 6307530)) (NatTree.leaf 6293538)) (NatTree.node (NatTree.node (NatTree.leaf 6293493) (NatTree.leaf 51821205)) (NatTree.leaf 6293594)))))))

private def sameRefs_0 : List RefHint := [{ srcId := 6293313, dstId := 6307749, hintIdx := 81 }, { srcId := 6293344, dstId := 6293572, hintIdx := 57 }, { srcId := 6293344, dstId := 6293583, hintIdx := 59 }, { srcId := 6293468, dstId := 6307530, hintIdx := 79 }, { srcId := 6293468, dstId := 6307718, hintIdx := 80 }, { srcId := 6293471, dstId := 6293294, hintIdx := 1 }, { srcId := 6293487, dstId := 6307530, hintIdx := 79 }, { srcId := 6293503, dstId := 6307749, hintIdx := 81 }, { srcId := 6293516, dstId := 6307749, hintIdx := 81 }, { srcId := 6293520, dstId := 6307749, hintIdx := 81 }, { srcId := 6293548, dstId := 6293545, hintIdx := 49 }, { srcId := 6293553, dstId := 6293304, hintIdx := 3 }, { srcId := 6293559, dstId := 6293529, hintIdx := 41 }, { srcId := 6293598, dstId := 6293596, hintIdx := 64 }, { srcId := 6293623, dstId := 6293349, hintIdx := 11 }, { srcId := 32881207, dstId := 6293349, hintIdx := 11 }, { srcId := 32881207, dstId := 6293639, hintIdx := 74 }, { srcId := 32881214, dstId := 32881220, hintIdx := 84 }, { srcId := 32881225, dstId := 32881253, hintIdx := 91 }, { srcId := 32881253, dstId := 6304984, hintIdx := 78 }, { srcId := 32881261, dstId := 6293496, hintIdx := 33 }, { srcId := 32881261, dstId := 6293500, hintIdx := 34 }, { srcId := 32881261, dstId := 6293525, hintIdx := 39 }, { srcId := 32881261, dstId := 6293532, hintIdx := 43 }, { srcId := 32881261, dstId := 6293538, hintIdx := 47 }, { srcId := 32881261, dstId := 6293544, hintIdx := 48 }, { srcId := 32881261, dstId := 6293557, hintIdx := 54 }, { srcId := 51821218, dstId := 51821227, hintIdx := 98 }, { srcId := 51821232, dstId := 6293465, hintIdx := 20 }, { srcId := 51821232, dstId := 6293482, hintIdx := 26 }, { srcId := 51821232, dstId := 6304689, hintIdx := 77 }, { srcId := 51821241, dstId := 6304689, hintIdx := 77 }, { srcId := 51821246, dstId := 6293465, hintIdx := 20 }, { srcId := 51821246, dstId := 6293470, hintIdx := 23 }, { srcId := 51821246, dstId := 6293496, hintIdx := 33 }, { srcId := 51821246, dstId := 6304689, hintIdx := 77 }, { srcId := 51830671, dstId := 6303491, hintIdx := 76 }]
private def crossRefs_0 : List CrossRefHint := [{ srcId := 6293313, dstCid := 20000006069583, dstId := 6316164, cidHint := 8, targetHint := 1320 }, { srcId := 6293632, dstCid := 20000006070666, dstId := 6398191, cidHint := 18, targetHint := 2401 }, { srcId := 32881231, dstCid := 20000006072050, dstId := 6647634, cidHint := 40, targetHint := 5401 }, { srcId := 32881261, dstCid := 20000006069583, dstId := 6316583, cidHint := 8, targetHint := 1335 }, { srcId := 51821197, dstCid := 20000044595989, dstId := 44598677, cidHint := 74, targetHint := 0 }, { srcId := 51821205, dstCid := 20000044595989, dstId := 44598315, cidHint := 74, targetHint := 0 }, { srcId := 51821205, dstCid := 20000044595989, dstId := 44598677, cidHint := 74, targetHint := 0 }, { srcId := 51821205, dstCid := 20000006071367, dstId := 48636891, cidHint := 36, targetHint := 0 }, { srcId := 51821218, dstCid := 20000006071367, dstId := 48636899, cidHint := 36, targetHint := 0 }, { srcId := 51821246, dstCid := 20000006069583, dstId := 6316162, cidHint := 8, targetHint := 1319 }, { srcId := 51830671, dstCid := 20000005634379, dstId := 48633765, cidHint := 0, targetHint := 0 }, { srcId := 51830681, dstCid := 20000005634379, dstId := 48633735, cidHint := 0, targetHint := 0 }, { srcId := 51830681, dstCid := 20000005634379, dstId := 48633765, cidHint := 0, targetHint := 0 }]
private def abrogRefs_0 : List RefHint := [{ srcId := 6293553, dstId := 6293304, hintIdx := 102 }]
private def extRefs_0 : List ExtRef := [{ srcId := 51821197, dstId := 30000000579193, inLegi := true }]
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
theorem crossCodeDangling_ok : crossCodeDanglingCount = 8 := by decide
theorem crossCodeCids_valid : (crossCidFaults Index.codesTree 7 crossRefs_0) = [] := by decide
theorem internalDangling_ok : internalDanglingCount = 8 := by decide
theorem abrogatedTargets_ok : abrogatedTargetCount = 1 := by decide
theorem externalMissing_ok : externalMissingCount = 0 := by decide
theorem defRefFaults_ok : defFaultCount = 0 := by decide

end FrLawCorpus.Gen.C05_CodeGeneralDesImpotsAnnexeICgiani
