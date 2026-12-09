import FrLaw.DefaultLogic
import FrLaw.Domain

/-!
Formal encoding of French *Code du travail* statutory severance pay
(*Indemnité légale de licenciement*), anchored verbatim to `snapshot.duckdb` @ `T0 = 2026-11-08`.
Also encodes the pre-September 2017 statutory regime for Theorem 4 (Macron reform comparison).
-/

namespace FrLaw

/--
`Code du travail` — Article `L. 1234-9` (`LEGIARTI000035644154`, `VIGUEUR` since `2017-09-24`):
"Le salarié titulaire d'un contrat de travail à durée indéterminée, licencié alors qu'il compte
8 mois d'ancienneté ininterrompus au service du même employeur, a droit, sauf en cas de faute
grave, à une indemnité de licenciement. Les modalités de calcul de cette indemnité sont fonction
de la rémunération brute dont le salarié bénéficiait antérieurement à la rupture du contrat de
travail. Ce taux et ces modalités sont déterminés par voie réglementaire."

Pre-2017 historical text (`LEGIARTI000019071120`, `2008-06-27..2017-09-24`):
"...lorsqu'il compte une année d'ancienneté ininterrompue au service du même employeur..."
-/
def legiL1234_9 : String := "LEGIARTI000035644154"

/--
`Code du travail` — Article `R. 1234-1` (`LEGIARTI000035644687`, `VIGUEUR` since `2017-09-27`):
"L'indemnité de licenciement prévue à l'article L. 1234-9 ne peut être inférieure à une somme
calculée par année de service dans l'entreprise et tenant compte des mois de service accomplis
au-delà des années pleines. En cas d'année incomplète, l'indemnité est calculée
proportionnellement au nombre de mois complets."
-/
def legiR1234_1 : String := "LEGIARTI000035644687"

/--
`Code du travail` — Article `R. 1234-2` (`LEGIARTI000035644692`, `VIGUEUR` since `2017-09-27`):
"L'indemnité de licenciement ne peut être inférieure aux montants suivants :
1° Un quart de mois de salaire par année d'ancienneté pour les années jusqu'à dix ans ;
2° Un tiers de mois de salaire par année d'ancienneté pour les années à partir de dix ans."

Pre-2017 historical text (`LEGIARTI000019225838`, `2008-07-20..2017-09-27`):
"L'indemnité de licenciement ne peut être inférieure à un cinquième de mois de salaire par année
d'ancienneté, auquel s'ajoutent deux quinzièmes de mois par année au-delà de dix ans d'ancienneté."
-/
def legiR1234_2 : String := "LEGIARTI000035644692"

/--
`Code du travail` — Article `R. 1234-4` (`LEGIARTI000035644695`, `VIGUEUR` since `2017-09-27`):
"Le salaire à prendre en considération pour le calcul de l'indemnité de licenciement est, selon
la formule la plus avantageuse pour le salarié :
1° Soit la moyenne mensuelle des douze derniers mois précédant le licenciement, ou lorsque la
durée de service du salarié est inférieure à douze mois, la moyenne mensuelle de la rémunération
de l'ensemble des mois précédant le licenciement ;
2° Soit le tiers des trois derniers mois. Dans ce cas, toute prime ou gratification de caractère
annuel ou exceptionnel, versée au salarié pendant cette période, n'est prise en compte que dans
la limite d'un montant calculé à due proportion."
-/
def legiR1234_4 : String := "LEGIARTI000035644695"

/-- Exact reference salary under `R. 1234-4` (`1°` and `2°`), returning exact `QRat` euro-cents. -/
def refSalary (e : EmployeeCase) : QRat :=
  let nMonths := Nat.max e.serviceMonthsCount 1
  have hn : 0 < nMonths := Nat.lt_of_lt_of_le (by decide : 0 < 1) (Nat.le_max_right _ _)
  let avgN := (QRat.ofNat e.lastNMonthsTotalCents).divNat nMonths hn
  let proratedBonus := (QRat.ofNat e.last3mAnnualBonusCents).mul (QRat.mkPos 3 12 (by omega))
  let avg3 := ((QRat.ofNat e.last3mRegularCents).add proratedBonus).divNat 3 (by omega)
  QRat.max avgN avg3

/-- Post-September 2017 statutory severance factor: `m1 / 48 + m2 / 36` (`R. 1234-1` & `R. 1234-2`). -/
def severanceFactorCurrent (calcMonths : Nat) : QRat :=
  let m1 := Nat.min calcMonths 120
  let m2 := calcMonths - 120
  (QRat.mkPos m1 48 (by omega)).add (QRat.mkPos m2 36 (by omega))

def severanceAmountCurrent (calcMonths : Nat) (refSal : QRat) : QRat :=
  refSal.mul (severanceFactorCurrent calcMonths)

/-- Pre-September 2017 statutory severance factor: `m1 / 60 + m2 / 36` (`LEGIARTI000019225838`). -/
def severanceFactorPre2017 (calcMonths : Nat) : QRat :=
  let m1 := Nat.min calcMonths 120
  let m2 := calcMonths - 120
  (QRat.mkPos m1 60 (by omega)).add (QRat.mkPos m2 36 (by omega))

def severanceAmountPre2017 (calcMonths : Nat) (refSal : QRat) : QRat :=
  refSal.mul (severanceFactorPre2017 calcMonths)

/-- Defeasible misconduct exemptions under `L. 1234-9` (`faute lourde` subsumed a fortiori). -/
def faultExemptions : List (DefaultRule EmployeeCase SeveranceOutcome) :=
  [ { ruleId := "EXEMPT_FAUTE_LOURDE"
      legiId := legiL1234_9
      guard := fun e => e.faultLevel == .fauteLourde
      value := fun _ => .ineligible .fauteLourde }
  , { ruleId := "EXEMPT_FAUTE_GRAVE"
      legiId := legiL1234_9
      guard := fun e => e.faultLevel == .fauteGrave
      value := fun _ => .ineligible .fauteGrave }
  ]

/-- Current statutory default-logic rule set (`L. 1234-9`, `R. 1234-1..4`). -/
def severanceRules : List (DefaultRule EmployeeCase SeveranceOutcome) :=
  [ { ruleId := "ELIG_CDI_GE_8M"
      legiId := legiL1234_9
      guard := fun e => e.contractType == .cdi && decide (e.eligibilityMonths ≥ 8)
      value := fun e =>
        let r := refSalary e
        .eligible r (severanceAmountCurrent e.calculationMonths r)
      exceptions := faultExemptions }
  , { ruleId := "INELIG_NON_CDI"
      legiId := legiL1234_9
      guard := fun e => e.contractType == .cdd
      value := fun _ => .ineligible .nonCdi }
  , { ruleId := "INELIG_CDI_LT_8M"
      legiId := legiL1234_9
      guard := fun e => e.contractType == .cdi && decide (e.eligibilityMonths < 8)
      value := fun _ => .ineligible .insufficientSeniority
      exceptions := faultExemptions }
  ]

def evalSeverance (e : EmployeeCase) : DefaultRes SeveranceOutcome :=
  evalDefault severanceRules e

/-- Pre-September 2017 statutory default-logic rule set (`LEGIARTI000019071120` + `LEGIARTI000019225838`). -/
def severanceRulesPre2017 : List (DefaultRule EmployeeCase SeveranceOutcome) :=
  [ { ruleId := "PRE2017_ELIG_CDI_GE_12M"
      legiId := "LEGIARTI000019071120"
      guard := fun e => e.contractType == .cdi && decide (e.eligibilityMonths ≥ 12)
      value := fun e =>
        let r := refSalary e
        .eligible r (severanceAmountPre2017 e.calculationMonths r)
      exceptions := faultExemptions }
  , { ruleId := "PRE2017_INELIG_NON_CDI"
      legiId := "LEGIARTI000019071120"
      guard := fun e => e.contractType == .cdd
      value := fun _ => .ineligible .nonCdi }
  , { ruleId := "PRE2017_INELIG_CDI_LT_12M"
      legiId := "LEGIARTI000019071120"
      guard := fun e => e.contractType == .cdi && decide (e.eligibilityMonths < 12)
      value := fun _ => .ineligible .insufficientSeniority
      exceptions := faultExemptions }
  ]

def evalSeverancePre2017 (e : EmployeeCase) : DefaultRes SeveranceOutcome :=
  evalDefault severanceRulesPre2017 e

end FrLaw
