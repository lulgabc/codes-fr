-- Auto-generated from snapshot.duckdb (T0 = 2026-11-08). Do not edit by hand.
-- Code des pensions de retraite des marins français du commerce, de pêche ou de plaisance (LEGITEXT000006074066)
import FrLawCorpus.Basic
import FrLawCorpus.Index

set_option maxRecDepth 8192
set_option maxHeartbeats 0

namespace FrLawCorpus.Gen.C48_CodeDesPensionsDeRetraiteDesMarinsFrancaisDu

def codeCid : String := "LEGITEXT000006074066"
def codeTitre : String := "Code des pensions de retraite des marins français du commerce, de pêche ou de plaisance"
def activeArticleCount : Nat := 32
def knownArticleCount : Nat := 78

def localDefs : List String := []

private def knownTree : NatTree := (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6791880) (NatTree.leaf 6792007)) (NatTree.leaf 6791936)) (NatTree.node (NatTree.leaf 6791910) (NatTree.leaf 6791973))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6791894) (NatTree.leaf 6792028)) (NatTree.leaf 6791955)) (NatTree.node (NatTree.leaf 6791922) (NatTree.leaf 6791990)))) (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6791888) (NatTree.leaf 6792024)) (NatTree.leaf 6791949)) (NatTree.node (NatTree.leaf 6791914) (NatTree.leaf 6791985))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6791902) (NatTree.leaf 45087841)) (NatTree.leaf 6791965)) (NatTree.node (NatTree.leaf 6791928) (NatTree.leaf 6792000))))) (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6791882) (NatTree.leaf 6792019)) (NatTree.leaf 6791941)) (NatTree.node (NatTree.leaf 6791912) (NatTree.leaf 6791976))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6791896) (NatTree.leaf 34730258)) (NatTree.leaf 6791962)) (NatTree.node (NatTree.leaf 6791925) (NatTree.leaf 6791995)))) (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6791891) (NatTree.leaf 6792026)) (NatTree.leaf 6791953)) (NatTree.node (NatTree.leaf 6791916) (NatTree.leaf 6791987))) (NatTree.node (NatTree.node (NatTree.leaf 6791908) (NatTree.leaf 6791971)) (NatTree.node (NatTree.leaf 6791934) (NatTree.leaf 6792004)))))) (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6791881) (NatTree.leaf 6792008)) (NatTree.leaf 6791940)) (NatTree.node (NatTree.leaf 6791911) (NatTree.leaf 6791974))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6791895) (NatTree.leaf 28171501)) (NatTree.leaf 6791956)) (NatTree.node (NatTree.leaf 6791923) (NatTree.leaf 6791991)))) (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6791889) (NatTree.leaf 6792025)) (NatTree.leaf 6791952)) (NatTree.node (NatTree.leaf 6791915) (NatTree.leaf 6791986))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6791903) (NatTree.leaf 54978160)) (NatTree.leaf 6791966)) (NatTree.node (NatTree.leaf 6791933) (NatTree.leaf 6792003))))) (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6791883) (NatTree.leaf 6792023)) (NatTree.leaf 6791948)) (NatTree.node (NatTree.leaf 6791913) (NatTree.leaf 6791978))) (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6791897) (NatTree.leaf 41395011)) (NatTree.leaf 6791963)) (NatTree.node (NatTree.leaf 6791926) (NatTree.leaf 6791996)))) (NatTree.node (NatTree.node (NatTree.node (NatTree.node (NatTree.leaf 6791893) (NatTree.leaf 6792027)) (NatTree.leaf 6791954)) (NatTree.node (NatTree.leaf 6791921) (NatTree.leaf 6791988))) (NatTree.node (NatTree.node (NatTree.leaf 6791909) (NatTree.leaf 6791972)) (NatTree.node (NatTree.leaf 6791935) (NatTree.leaf 6792006)))))))

private def sameRefs_0 : List RefHint := []
private def crossRefs_0 : List CrossRefHint := [{ srcId := 6792006, dstCid := 20000006070721, dstId := 6422648, cidHint := 22, targetHint := 3133 }, { srcId := 6792006, dstCid := 20000006070721, dstId := 6422659, cidHint := 22, targetHint := 3134 }, { srcId := 6792006, dstCid := 20000006070721, dstId := 6422668, cidHint := 22, targetHint := 3135 }, { srcId := 6792006, dstCid := 20000006070721, dstId := 6422675, cidHint := 22, targetHint := 3136 }, { srcId := 6792006, dstCid := 20000006070721, dstId := 6422754, cidHint := 22, targetHint := 3139 }, { srcId := 6792006, dstCid := 20000006070721, dstId := 6448624, cidHint := 22, targetHint := 3587 }, { srcId := 28171501, dstCid := 20000023086525, dstId := 23074598, cidHint := 64, targetHint := 0 }, { srcId := 54978160, dstCid := 20000023086525, dstId := 23074544, cidHint := 64, targetHint := 0 }, { srcId := 54978160, dstCid := 20000006073189, dstId := 47451322, cidHint := 44, targetHint := 12330 }, { srcId := 54978160, dstCid := 20000006073189, dstId := 53146362, cidHint := 44, targetHint := 12675 }, { srcId := 54978160, dstCid := 20000006073189, dstId := 53389660, cidHint := 44, targetHint := 0 }]
private def abrogRefs_0 : List RefHint := [{ srcId := 6792025, dstId := 6768240, hintIdx := 1247 }, { srcId := 6792025, dstId := 6768242, hintIdx := 1248 }]
private def extRefs_0 : List ExtRef := [{ srcId := 6791972, dstId := 90000000000000, inLegi := false }, { srcId := 6791973, dstId := 90000000000000, inLegi := false }, { srcId := 6791974, dstId := 90000000000000, inLegi := false }, { srcId := 6791976, dstId := 90000000000000, inLegi := false }, { srcId := 6791986, dstId := 90000000000000, inLegi := false }, { srcId := 6791987, dstId := 90000000000000, inLegi := false }, { srcId := 6791990, dstId := 90000000000000, inLegi := false }, { srcId := 6791991, dstId := 90000000000000, inLegi := false }, { srcId := 6791991, dstId := 30000000866621, inLegi := true }, { srcId := 6791995, dstId := 90000000000000, inLegi := false }, { srcId := 6791996, dstId := 90000000000000, inLegi := false }, { srcId := 6792000, dstId := 90000000000000, inLegi := false }, { srcId := 6792003, dstId := 90000000000000, inLegi := false }, { srcId := 6792004, dstId := 90000000000000, inLegi := false }, { srcId := 6792008, dstId := 90000000000000, inLegi := false }, { srcId := 6792019, dstId := 90000000000000, inLegi := false }, { srcId := 6792023, dstId := 90000000000000, inLegi := false }, { srcId := 6792023, dstId := 30000000317282, inLegi := true }, { srcId := 6792025, dstId := 90000000000000, inLegi := false }, { srcId := 6792025, dstId := 6768238, inLegi := true }, { srcId := 6792025, dstId := 6768240, inLegi := true }, { srcId := 6792025, dstId := 6768242, inLegi := true }, { srcId := 6792028, dstId := 90000000000000, inLegi := false }, { srcId := 28171501, dstId := 30000000571944, inLegi := false }, { srcId := 34730258, dstId := 90000000000000, inLegi := false }, { srcId := 45087841, dstId := 30000000673479, inLegi := false }]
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
theorem crossCodeDangling_ok : crossCodeDanglingCount = 3 := by decide
theorem crossCodeCids_valid : (crossCidFaults Index.codesTree 7 crossRefs_0) = [] := by decide
theorem internalDangling_ok : internalDanglingCount = 3 := by decide
theorem abrogatedTargets_ok : abrogatedTargetCount = 2 := by decide
theorem externalMissing_ok : externalMissingCount = 21 := by decide
theorem defRefFaults_ok : defFaultCount = 0 := by decide

end FrLawCorpus.Gen.C48_CodeDesPensionsDeRetraiteDesMarinsFrancaisDu
