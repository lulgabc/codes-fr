import FrLaw.InaptitudeSlice
import FrLaw.Theorems

/-!
Universal mathematical theorems (`∀`) over Slice 2:
*Code du travail* `L. 1226-14` (occupational inaptitude) and `L. 1234-1` / `L. 1234-5` (notice).
Proved with zero `sorryAx` and zero `native_decide`.
-/

namespace FrLaw

def inaptitudeAmount (c : InaptitudeCase) : QRat :=
  match evalInaptitudePro c with
  | .val o => o.amount
  | _ => QRat.zero

def standardAmount (e : EmployeeCase) : QRat :=
  match evalSeverance e with
  | .val o => o.amount
  | _ => QRat.zero

private theorem evalInaptitudePro_exists_val (c : InaptitudeCase) :
    ∃ o, evalInaptitudePro c = .val o := by
  unfold evalInaptitudePro evalDefault evalSingle inaptitudeRules abusiveRefusalExemption
  cases hc : c.base.contractType <;> cases ha : c.abusiveRefusal <;>
    simp [hc, ha, evalDefault, evalSingle]

/--
**Theorem 5 (Inaptitude Conflict-Freedom)**:
Evaluation of `inaptitudeRules` never produces `DefaultRes.conflict`.
-/
theorem inaptitude_conflict_free (c : InaptitudeCase) :
    evalInaptitudePro c ≠ .conflict := by
  rcases evalInaptitudePro_exists_val c with ⟨o, ho⟩
  rw [ho]
  intro h
  cases h

/--
**Theorem 6 (Inaptitude Exhaustiveness)**:
Evaluation of `inaptitudeRules` never produces `DefaultRes.empty`.
-/
theorem inaptitude_exhaustive (c : InaptitudeCase) :
    evalInaptitudePro c ≠ .empty := by
  rcases evalInaptitudePro_exists_val c with ⟨o, ho⟩
  rw [ho]
  intro h
  cases h

private theorem inaptitudeAmount_eq (c : InaptitudeCase) :
    inaptitudeAmount c =
      if c.base.contractType == .cdi && !c.abusiveRefusal
      then inaptitudeAmountCurrent c.base.calculationMonths (refSalary c.base)
      else QRat.zero := by
  unfold inaptitudeAmount evalInaptitudePro evalDefault evalSingle inaptitudeRules abusiveRefusalExemption
  cases hc : c.base.contractType <;> cases ha : c.abusiveRefusal <;>
    simp [hc, ha, evalDefault, evalSingle, InaptitudeOutcome.amount]

private theorem standardAmount_eq (e : EmployeeCase) :
    standardAmount e =
      if e.contractType == .cdi && (e.faultLevel == .none || e.faultLevel == .fauteSimple) &&
         decide (e.eligibilityMonths ≥ 8)
      then severanceAmountCurrent e.calculationMonths (refSalary e)
      else QRat.zero := by
  unfold standardAmount evalSeverance evalDefault evalSingle severanceRules faultExemptions
  cases hc : e.contractType <;> cases hf : e.faultLevel <;> by_cases h8 : e.eligibilityMonths ≥ 8
  all_goals
    try (have hlt : ¬(e.eligibilityMonths < 8) := by omega)
    try (have hlt : e.eligibilityMonths < 8 := by omega)
    simp [hc, hf, h8, hlt, evalDefault, evalSingle, SeveranceOutcome.amount]

/--
**Theorem 7 (Occupational Inaptitude Dominance — `L. 1226-14` vs `2 * L. 1234-9`)**:
For every non-abusive `CDI` dismissal without serious fault, statutory `L. 1226-14` special
indemnity is universally at least `2x` the ordinary `L. 1234-9` severance pay.
-/
theorem inaptitude_dominates_double_standard
    (c : InaptitudeCase)
    (hcdi : c.base.contractType = .cdi)
    (hnoabuse : c.abusiveRefusal = false)
    (hnofault : c.base.faultLevel = .none ∨ c.base.faultLevel = .fauteSimple) :
    QRat.le (QRat.mul (QRat.ofNat 2) (standardAmount c.base)) (inaptitudeAmount c) := by
  rw [standardAmount_eq, inaptitudeAmount_eq]
  have hfault_bool : (c.base.faultLevel == .none || c.base.faultLevel == .fauteSimple) = true := by
    rcases hnofault with h | h <;> simp [h]
  by_cases h8 : c.base.eligibilityMonths ≥ 8
  · simp [hcdi, hnoabuse, hfault_bool, h8, inaptitudeAmountCurrent]
    exact QRat.le_refl _
  · simp [hcdi, hnoabuse, hfault_bool, h8, QRat.mul, QRat.ofNat, QRat.zero]
    exact QRat.zero_le _

def inaptWaive5mCase : InaptitudeCase :=
  { base :=
      { contractType := .cdi
        faultLevel := .none
        eligibilityMonths := 5
        calculationMonths := 5
        serviceMonthsCount := 5
        lastNMonthsTotalCents := 1500000
        last3mRegularCents := 900000
        last3mAnnualBonusCents := 0 }
    abusiveRefusal := false }

/--
**Theorem 8 (8-Month Threshold Waiver Witness)**:
At `5` months seniority (`3,000 EUR/mo`), ordinary severance is `0` cents while
occupational-inaptitude severance is strictly positive (`62,500` cents = `625 EUR`).
-/
theorem inaptitude_waives_8m_cliff_witness :
    (standardAmount inaptWaive5mCase.base).roundHalfUp = 0 ∧
    (inaptitudeAmount inaptWaive5mCase).roundHalfUp = 62500 := by
  constructor
  · simp [standardAmount_eq, inaptWaive5mCase, QRat.zero, QRat.roundHalfUp]
  · simp [inaptitudeAmount_eq, inaptWaive5mCase, inaptitudeAmountCurrent, refSalary,
          severanceAmountCurrent, severanceFactorCurrent, QRat.add, QRat.mul, QRat.divNat,
          QRat.max, QRat.leBool, QRat.ofNat, QRat.mkPos, QRat.roundHalfUp]

private theorem statutoryNoticeMonths_closed (e : EmployeeCase) :
    statutoryNoticeMonths e =
      if e.faultLevel == .fauteGrave || e.faultLevel == .fauteLourde then 0
      else if e.eligibilityMonths < 6 then 0
      else if e.eligibilityMonths < 24 then 1
      else 2 := by
  unfold statutoryNoticeMonths evalStatutoryNotice evalDefault evalSingle noticeRules faultNoticeExemptions
  cases hf : e.faultLevel
  all_goals
    by_cases h6 : 6 ≤ e.eligibilityMonths <;> by_cases h24 : 24 ≤ e.eligibilityMonths
    · have hlt6 : ¬(e.eligibilityMonths < 6) := by omega
      have hlt24 : ¬(e.eligibilityMonths < 24) := by omega
      simp [hf, h6, h24, hlt6, hlt24, evalDefault, evalSingle]
    · have hlt6 : ¬(e.eligibilityMonths < 6) := by omega
      have hlt24 : e.eligibilityMonths < 24 := by omega
      simp [hf, h6, h24, hlt6, hlt24, evalDefault, evalSingle]
    · omega
    · have hlt6 : e.eligibilityMonths < 6 := by omega
      have hlt24 : e.eligibilityMonths < 24 := by omega
      simp [hf, h6, h24, hlt6, hlt24, evalDefault, evalSingle]

/--
**Theorem 9 (Notice Period Seniority Monotonicity under `L. 1234-1`)**:
For any fixed employee record without serious misconduct, statutory notice duration is
monotonically non-decreasing in continuous seniority months.
-/
theorem notice_monotone_in_seniority
    (e : EmployeeCase) (m1 m2 : Nat) (h : m1 ≤ m2) :
    statutoryNoticeMonths { e with eligibilityMonths := m1 } ≤
    statutoryNoticeMonths { e with eligibilityMonths := m2 } := by
  rw [statutoryNoticeMonths_closed, statutoryNoticeMonths_closed]
  dsimp only
  cases hf : e.faultLevel
  all_goals
    try simp
    all_goals
      by_cases hm1_6 : m1 < 6 <;> by_cases hm1_24 : m1 < 24 <;>
        by_cases hm2_6 : m2 < 6 <;> by_cases hm2_24 : m2 < 24 <;>
        simp [hm1_6, hm1_24, hm2_6, hm2_24] <;> omega

end FrLaw