import FrLaw.SeveranceSlice

/-!
Universal mathematical theorems (`∀`) over the Lean 4 formal semantics of
French statutory severance pay (*Code du travail* art. `L. 1234-9`, `R. 1234-1..4`),
proved without `sorry`, `native_decide`, or custom axioms.
-/

namespace FrLaw

namespace QRat

theorem zero_le (a : QRat) : QRat.le QRat.zero a := by
  simp [QRat.le, QRat.zero]

theorem le_refl (a : QRat) : QRat.le a a := by
  simp [QRat.le]

theorem add_le_add {a1 b1 a2 b2 : QRat} (h1 : QRat.le a1 b1) (h2 : QRat.le a2 b2) :
    QRat.le (a1.add a2) (b1.add b2) := by
  unfold QRat.le QRat.add at *
  dsimp only
  have h1' : a1.num * b1.den * (a2.den * b2.den) ≤ b1.num * a1.den * (a2.den * b2.den) :=
    Nat.mul_le_mul_right _ h1
  have h2' : a2.num * b2.den * (a1.den * b1.den) ≤ b2.num * a2.den * (a1.den * b1.den) :=
    Nat.mul_le_mul_right _ h2
  have lhs_eq :
      (a1.num * a2.den + a2.num * a1.den) * (b1.den * b2.den) =
      a1.num * b1.den * (a2.den * b2.den) + a2.num * b2.den * (a1.den * b1.den) := by
    calc
      (a1.num * a2.den + a2.num * a1.den) * (b1.den * b2.den)
        = a1.num * a2.den * (b1.den * b2.den) + a2.num * a1.den * (b1.den * b2.den) := Nat.add_mul _ _ _
      _ = a1.num * b1.den * (a2.den * b2.den) + a2.num * b2.den * (a1.den * b1.den) := by
        congr 1 <;> ac_rfl
  have rhs_eq :
      (b1.num * b2.den + b2.num * b1.den) * (a1.den * a2.den) =
      b1.num * a1.den * (a2.den * b2.den) + b2.num * a2.den * (a1.den * b1.den) := by
    calc
      (b1.num * b2.den + b2.num * b1.den) * (a1.den * a2.den)
        = b1.num * b2.den * (a1.den * a2.den) + b2.num * b1.den * (a1.den * a2.den) := Nat.add_mul _ _ _
      _ = b1.num * a1.den * (a2.den * b2.den) + b2.num * a2.den * (a1.den * b1.den) := by
        congr 1 <;> ac_rfl
  rw [lhs_eq, rhs_eq]
  exact Nat.add_le_add h1' h2'

theorem mul_le_mul_left (c : QRat) {a b : QRat} (h : QRat.le a b) :
    QRat.le (c.mul a) (c.mul b) := by
  unfold QRat.le QRat.mul at *
  dsimp only
  have h1 : (a.num * b.den) * (c.num * c.den) ≤ (b.num * a.den) * (c.num * c.den) :=
    Nat.mul_le_mul_right _ h
  have lhs_eq : c.num * a.num * (c.den * b.den) = (a.num * b.den) * (c.num * c.den) := by ac_rfl
  have rhs_eq : c.num * b.num * (c.den * a.den) = (b.num * a.den) * (c.num * c.den) := by ac_rfl
  rw [lhs_eq, rhs_eq]
  exact h1

/-- Exact rational monotonicity implies monotonicity of integer `roundHalfUp` euro-cents. -/
theorem roundHalfUp_mono {a b : QRat} (h : QRat.le a b) :
    a.roundHalfUp ≤ b.roundHalfUp := by
  unfold QRat.roundHalfUp
  have hden_b : 0 < 2 * b.den := Nat.mul_pos (by decide) b.den_pos
  rw [Nat.le_div_iff_mul_le hden_b]
  have ha_mul : a.roundHalfUp * (2 * a.den) ≤ 2 * a.num + a.den := by
    unfold QRat.roundHalfUp
    exact Nat.div_mul_le_self _ _
  have hscaled : a.roundHalfUp * (2 * a.den) * b.den ≤ (2 * a.num + a.den) * b.den :=
    Nat.mul_le_mul_right b.den ha_mul
  have hcross : (2 * a.num + a.den) * b.den ≤ (2 * b.num + b.den) * a.den := by
    unfold QRat.le at h
    have hcomm : a.den * b.den = b.den * a.den := Nat.mul_comm a.den b.den
    calc
      (2 * a.num + a.den) * b.den
        = 2 * (a.num * b.den) + a.den * b.den := by
          rw [Nat.add_mul]; congr 1; ac_rfl
      _ ≤ 2 * (b.num * a.den) + a.den * b.den :=
          Nat.add_le_add_right (Nat.mul_le_mul_left 2 h) _
      _ = (2 * b.num + b.den) * a.den := by
          rw [Nat.add_mul, hcomm]; congr 1; ac_rfl
  have hcomb : a.roundHalfUp * (2 * b.den) * a.den ≤ (2 * b.num + b.den) * a.den := by
    have eq_lhs : a.roundHalfUp * (2 * b.den) * a.den = a.roundHalfUp * (2 * a.den) * b.den := by ac_rfl
    rw [eq_lhs]
    exact Nat.le_trans hscaled hcross
  exact Nat.le_of_mul_le_mul_right hcomb a.den_pos

end QRat

private theorem evalSeverance_exists_val (e : EmployeeCase) :
    ∃ o, evalSeverance e = DefaultRes.val o := by
  unfold evalSeverance evalDefault evalSingle severanceRules faultExemptions
  cases hc : e.contractType <;> cases hf : e.faultLevel <;> by_cases h8 : e.eligibilityMonths ≥ 8
  all_goals
    try (have hlt : ¬(e.eligibilityMonths < 8) := by omega)
    try (have hlt : e.eligibilityMonths < 8 := by omega)
    simp [hc, hf, h8, hlt, evalDefault, evalSingle]

/--
**Theorem 1 (Conflict-Freedom)**:
For every employee case `e`, the Catala-style default-logic evaluation of `severanceRules`
never produces `DefaultRes.conflict`.
-/
theorem severance_conflict_free (e : EmployeeCase) :
    evalSeverance e ≠ DefaultRes.conflict := by
  rcases evalSeverance_exists_val e with ⟨o, ho⟩
  rw [ho]
  intro h
  cases h

/--
**Theorem 2 (Exhaustiveness)**:
For every employee case `e` in the closed domain, `evalSeverance e` never returns `DefaultRes.empty`.
-/
theorem severance_exhaustive (e : EmployeeCase) :
    evalSeverance e ≠ DefaultRes.empty := by
  rcases evalSeverance_exists_val e with ⟨o, ho⟩
  rw [ho]
  intro h
  cases h

theorem severanceFactorCurrent_mono {m1 m2 : Nat} (h : m1 ≤ m2) :
    QRat.le (severanceFactorCurrent m1) (severanceFactorCurrent m2) := by
  unfold severanceFactorCurrent
  apply QRat.add_le_add
  · unfold QRat.le QRat.mkPos
    dsimp only
    have hmin : Nat.min m1 120 ≤ Nat.min m2 120 := by
      simp only [Nat.min_def]
      split <;> split <;> omega
    exact Nat.mul_le_mul_right 48 hmin
  · unfold QRat.le QRat.mkPos
    dsimp only
    exact Nat.mul_le_mul_right 36 (by omega)

/--
**Theorem 3a (Exact Rational Monotonicity)**:
Holding reference salary fixed, `severanceAmountCurrent` is monotonically non-decreasing
in complete months of seniority (`calculationMonths`).
-/
theorem severance_monotone_exact (m1 m2 : Nat) (refSal : QRat) (h : m1 ≤ m2) :
    QRat.le (severanceAmountCurrent m1 refSal) (severanceAmountCurrent m2 refSal) := by
  unfold severanceAmountCurrent
  exact QRat.mul_le_mul_left refSal (severanceFactorCurrent_mono h)

/--
**Theorem 3b (Euro-Cent Rounding Monotonicity)**:
Monotonicity is preserved after deterministic `roundHalfUp` to integer euro-cents.
-/
theorem severance_monotone_cents (m1 m2 : Nat) (refSal : QRat) (h : m1 ≤ m2) :
    (severanceAmountCurrent m1 refSal).roundHalfUp ≤
    (severanceAmountCurrent m2 refSal).roundHalfUp :=
  QRat.roundHalfUp_mono (severance_monotone_exact m1 m2 refSal h)

/--
**Theorem 3c (10-Year Boundary Continuity at `120` Months)**:
At the `10`-year transition (`119 -> 120 -> 121` months), there is no downward cliff,
and at `120` months the multiplier equals exactly `5/2` (`2.5` months of reference salary).
-/
theorem ten_year_boundary_continuous (refSal : QRat) :
    QRat.le (severanceAmountCurrent 119 refSal) (severanceAmountCurrent 120 refSal) ∧
    QRat.le (severanceAmountCurrent 120 refSal) (severanceAmountCurrent 121 refSal) ∧
    (severanceFactorCurrent 120).num * 2 = 5 * (severanceFactorCurrent 120).den := by
  refine ⟨severance_monotone_exact 119 120 refSal (by omega),
          severance_monotone_exact 120 121 refSal (by omega), ?_⟩
  decide

def cliffCase7 : EmployeeCase :=
  { contractType := .cdi
    faultLevel := .none
    eligibilityMonths := 7
    calculationMonths := 7
    serviceMonthsCount := 7
    lastNMonthsTotalCents := 2100000
    last3mRegularCents := 900000
    last3mAnnualBonusCents := 0 }

def cliffCase8 : EmployeeCase :=
  { contractType := .cdi
    faultLevel := .none
    eligibilityMonths := 8
    calculationMonths := 8
    serviceMonthsCount := 8
    lastNMonthsTotalCents := 2400000
    last3mRegularCents := 900000
    last3mAnnualBonusCents := 0 }

def outcomeAmount : DefaultRes SeveranceOutcome → QRat
  | .val o => o.amount
  | _ => QRat.zero

/--
**Theorem 3d (Constructive 7→8 Month Statutory Cliff Witness)**:
Moving from `7` months (`cliffCase7`) to `8` months (`cliffCase8`) at `3,000.00 EUR/mo`
jumps from `ineligible` (`0` cents) to `50,000` cents (`500.00 EUR`).
-/
theorem cliff_7_to_8_witness :
    evalSeverance cliffCase7 = DefaultRes.val (SeveranceOutcome.ineligible .insufficientSeniority) ∧
    (outcomeAmount (evalSeverance cliffCase8)).roundHalfUp = 50000 := by
  constructor
  · simp [evalSeverance, evalDefault, evalSingle, severanceRules, faultExemptions, cliffCase7]
  · simp [evalSeverance, evalDefault, evalSingle, severanceRules, faultExemptions, cliffCase8,
          outcomeAmount, SeveranceOutcome.amount, refSalary, severanceAmountCurrent,
          severanceFactorCurrent, QRat.add, QRat.mul, QRat.divNat, QRat.max, QRat.leBool,
          QRat.ofNat, QRat.mkPos, QRat.roundHalfUp]

theorem severanceFactor_pre2017_le_current (m : Nat) :
    QRat.le (severanceFactorPre2017 m) (severanceFactorCurrent m) := by
  unfold severanceFactorPre2017 severanceFactorCurrent
  apply QRat.add_le_add
  · unfold QRat.le QRat.mkPos
    dsimp only
    omega
  · exact QRat.le_refl _

private theorem outcomeAmount_current (e : EmployeeCase) :
    outcomeAmount (evalSeverance e) =
      if e.contractType == .cdi && (e.faultLevel == .none || e.faultLevel == .fauteSimple) &&
         decide (e.eligibilityMonths ≥ 8)
      then severanceAmountCurrent e.calculationMonths (refSalary e)
      else QRat.zero := by
  unfold evalSeverance evalDefault evalSingle severanceRules faultExemptions
  cases hc : e.contractType <;> cases hf : e.faultLevel <;> by_cases h8 : e.eligibilityMonths ≥ 8
  all_goals
    try (have hlt : ¬(e.eligibilityMonths < 8) := by omega)
    try (have hlt : e.eligibilityMonths < 8 := by omega)
    simp [hc, hf, h8, hlt, evalDefault, evalSingle, outcomeAmount, SeveranceOutcome.amount]

private theorem outcomeAmount_pre2017 (e : EmployeeCase) :
    outcomeAmount (evalSeverancePre2017 e) =
      if e.contractType == .cdi && (e.faultLevel == .none || e.faultLevel == .fauteSimple) &&
         decide (e.eligibilityMonths ≥ 12)
      then severanceAmountPre2017 e.calculationMonths (refSalary e)
      else QRat.zero := by
  unfold evalSeverancePre2017 evalDefault evalSingle severanceRulesPre2017 faultExemptions
  cases hc : e.contractType <;> cases hf : e.faultLevel <;> by_cases h12 : e.eligibilityMonths ≥ 12
  all_goals
    try (have hlt : ¬(e.eligibilityMonths < 12) := by omega)
    try (have hlt : e.eligibilityMonths < 12 := by omega)
    simp [hc, hf, h12, hlt, evalDefault, evalSingle, outcomeAmount, SeveranceOutcome.amount]

/--
**Theorem 4a (2017 Macron Labor Reform Differential Theorem — Universal Non-Regression)**:
Comparing pre-September 2017 statutory rules (`LEGIARTI000019071120` `>= 12m`,
`LEGIARTI000019225838` `1/5` + `2/15`) against current law (`Ordonnance n° 2017-1387` &
`Décret n° 2017-1398`: `>= 8m`, `1/4` + `1/3`), for EVERY employee `e`, the post-2017
statutory entitlement is greater than or equal to the pre-2017 entitlement.
-/
theorem macron_2017_reform_non_regressive (e : EmployeeCase) :
    QRat.le (outcomeAmount (evalSeverancePre2017 e)) (outcomeAmount (evalSeverance e)) := by
  rw [outcomeAmount_pre2017, outcomeAmount_current]
  by_cases hbase : e.contractType == .cdi && (e.faultLevel == .none || e.faultLevel == .fauteSimple)
  · by_cases h8 : e.eligibilityMonths ≥ 8
    · by_cases h12 : e.eligibilityMonths ≥ 12
      · simp [hbase, h8, h12]
        unfold severanceAmountPre2017 severanceAmountCurrent
        exact QRat.mul_le_mul_left (refSalary e) (severanceFactor_pre2017_le_current e.calculationMonths)
      · simp [hbase, h8, h12]
        exact QRat.zero_le _
    · have h12 : ¬(e.eligibilityMonths ≥ 12) := by omega
      simp [hbase, h8, h12]
      exact QRat.zero_le _
  · simp [hbase]
    exact QRat.zero_le _

def reformCase9m : EmployeeCase :=
  { contractType := .cdi
    faultLevel := .none
    eligibilityMonths := 9
    calculationMonths := 9
    serviceMonthsCount := 9
    lastNMonthsTotalCents := 2700000
    last3mRegularCents := 900000
    last3mAnnualBonusCents := 0 }

def reformCase60m : EmployeeCase :=
  { contractType := .cdi
    faultLevel := .none
    eligibilityMonths := 60
    calculationMonths := 60
    serviceMonthsCount := 12
    lastNMonthsTotalCents := 3600000
    last3mRegularCents := 900000
    last3mAnnualBonusCents := 0 }

/--
**Theorem 4b (Strict Improvement Witness — 9-Month Seniority)**:
A `9`-month employee gained entitlement (`0` cents pre-2017 -> `56,250` cents post-2017).
-/
theorem macron_2017_strict_gain_9m :
    (outcomeAmount (evalSeverancePre2017 reformCase9m)).roundHalfUp = 0 ∧
    (outcomeAmount (evalSeverance reformCase9m)).roundHalfUp = 56250 := by
  constructor
  · simp [evalSeverancePre2017, evalDefault, evalSingle, severanceRulesPre2017, faultExemptions,
          reformCase9m, outcomeAmount, SeveranceOutcome.amount, QRat.zero, QRat.roundHalfUp]
  · simp [evalSeverance, evalDefault, evalSingle, severanceRules, faultExemptions, reformCase9m,
          outcomeAmount, SeveranceOutcome.amount, refSalary, severanceAmountCurrent,
          severanceFactorCurrent, QRat.add, QRat.mul, QRat.divNat, QRat.max, QRat.leBool,
          QRat.ofNat, QRat.mkPos, QRat.roundHalfUp]

/--
**Theorem 4c (Strict Improvement Witness — 5-Year / 60-Month Seniority)**:
A `5`-year employee at `3,000.00 EUR/mo` increased from `300,000` cents (`1.0` mo)
to `375,000` cents (`1.25` mo).
-/
theorem macron_2017_strict_gain_60m :
    (outcomeAmount (evalSeverancePre2017 reformCase60m)).roundHalfUp = 300000 ∧
    (outcomeAmount (evalSeverance reformCase60m)).roundHalfUp = 375000 := by
  constructor
  · simp [evalSeverancePre2017, evalDefault, evalSingle, severanceRulesPre2017, faultExemptions,
          reformCase60m, outcomeAmount, SeveranceOutcome.amount, refSalary, severanceAmountPre2017,
          severanceFactorPre2017, QRat.add, QRat.mul, QRat.divNat, QRat.max, QRat.leBool,
          QRat.ofNat, QRat.mkPos, QRat.roundHalfUp]
  · simp [evalSeverance, evalDefault, evalSingle, severanceRules, faultExemptions, reformCase60m,
          outcomeAmount, SeveranceOutcome.amount, refSalary, severanceAmountCurrent,
          severanceFactorCurrent, QRat.add, QRat.mul, QRat.divNat, QRat.max, QRat.leBool,
          QRat.ofNat, QRat.mkPos, QRat.roundHalfUp]

end FrLaw
