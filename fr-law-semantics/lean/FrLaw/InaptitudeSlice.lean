import FrLaw.DefaultLogic
import FrLaw.Domain
import FrLaw.SeveranceSlice

/-!
Formal encoding of French *Code du travail* Slice 2:
1. Occupational inaptitude double special severance (`L. 1226-14`, `LEGIARTI000006900981`)
2. Statutory notice period (`L. 1234-1`, `LEGIARTI000006901112` & `L. 1234-5`, `LEGIARTI000006901118`)
-/

namespace FrLaw

def legiL1226_14 : String := "LEGIARTI000006900981"
def legiL1234_1 : String := "LEGIARTI000006901112"
def legiL1234_5 : String := "LEGIARTI000006901118"

inductive InaptitudeReason where
  | nonCdi
  | abusiveReclassificationRefusal
  deriving Repr, DecidableEq

def InaptitudeReason.toApiString : InaptitudeReason → String
  | .nonCdi => "NON_CDI"
  | .abusiveReclassificationRefusal => "ABUSIVE_RECLASSIFICATION_REFUSAL"

structure InaptitudeCase where
  base : EmployeeCase
  abusiveRefusal : Bool
  deriving Repr, DecidableEq

inductive InaptitudeOutcome where
  | eligible (refSalary : QRat) (amount : QRat)
  | ineligible (reason : InaptitudeReason)
  deriving Repr

def InaptitudeOutcome.amount : InaptitudeOutcome → QRat
  | .eligible _ amt => amt
  | .ineligible _ => QRat.zero

def inaptitudeAmountCurrent (calcMonths : Nat) (refSal : QRat) : QRat :=
  (QRat.ofNat 2).mul (severanceAmountCurrent calcMonths refSal)

def abusiveRefusalExemption : List (DefaultRule InaptitudeCase InaptitudeOutcome) :=
  [ { ruleId := "EXEMPT_ABUSIVE_REFUSAL"
      legiId := legiL1226_14
      guard := fun c => c.abusiveRefusal
      value := fun _ => .ineligible .abusiveReclassificationRefusal }
  ]

/-- Catala-style default rules for `L. 1226-14`: 2x `L. 1234-9` without the 8-month floor. -/
def inaptitudeRules : List (DefaultRule InaptitudeCase InaptitudeOutcome) :=
  [ { ruleId := "INAPT_CDI_DOUBLE"
      legiId := legiL1226_14
      guard := fun c => c.base.contractType == .cdi
      value := fun c =>
        let r := refSalary c.base
        .eligible r (inaptitudeAmountCurrent c.base.calculationMonths r)
      exceptions := abusiveRefusalExemption }
  , { ruleId := "INAPT_NON_CDI"
      legiId := legiL1226_14
      guard := fun c => c.base.contractType == .cdd
      value := fun _ => .ineligible .nonCdi }
  ]

def evalInaptitudePro (c : InaptitudeCase) : DefaultRes InaptitudeOutcome :=
  evalDefault inaptitudeRules c

def faultNoticeExemptions : List (DefaultRule EmployeeCase Nat) :=
  [ { ruleId := "NOTICE_EXEMPT_FAUTE_LOURDE"
      legiId := legiL1234_1
      guard := fun e => e.faultLevel == .fauteLourde
      value := fun _ => 0 }
  , { ruleId := "NOTICE_EXEMPT_FAUTE_GRAVE"
      legiId := legiL1234_1
      guard := fun e => e.faultLevel == .fauteGrave
      value := fun _ => 0 }
  ]

/-- Catala-style default rules for statutory notice period (`L. 1234-1` / `L. 1234-5`). -/
def noticeRules : List (DefaultRule EmployeeCase Nat) :=
  [ { ruleId := "NOTICE_LT_6M"
      legiId := legiL1234_1
      guard := fun e => decide (e.eligibilityMonths < 6)
      value := fun _ => 0
      exceptions := faultNoticeExemptions }
  , { ruleId := "NOTICE_6M_TO_23M"
      legiId := legiL1234_1
      guard := fun e => decide (6 ≤ e.eligibilityMonths ∧ e.eligibilityMonths < 24)
      value := fun _ => 1
      exceptions := faultNoticeExemptions }
  , { ruleId := "NOTICE_GE_24M"
      legiId := legiL1234_1
      guard := fun e => decide (24 ≤ e.eligibilityMonths)
      value := fun _ => 2
      exceptions := faultNoticeExemptions }
  ]

def evalStatutoryNotice (e : EmployeeCase) : DefaultRes Nat :=
  evalDefault noticeRules e

def statutoryNoticeMonths (e : EmployeeCase) : Nat :=
  match evalStatutoryNotice e with
  | .val m => m
  | _ => 0

end FrLaw