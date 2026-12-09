/-!
Closed-domain types and exact non-negative rational arithmetic (`QRat`)
for French statutory severance pay (`Code du travail`). Zero `Float` usage.
-/

namespace FrLaw

inductive ContractType where
  | cdi
  | cdd
  deriving Repr, DecidableEq

inductive FaultLevel where
  | none
  | fauteSimple
  | fauteGrave
  | fauteLourde
  deriving Repr, DecidableEq

inductive IneligibilityReason where
  | nonCdi
  | fauteLourde
  | fauteGrave
  | insufficientSeniority
  deriving Repr, DecidableEq

def IneligibilityReason.toApiString : IneligibilityReason → String
  | .nonCdi => "NON_CDI"
  | .fauteLourde => "FAUTE_LOURDE"
  | .fauteGrave => "FAUTE_GRAVE"
  | .insufficientSeniority => "INSUFFICIENT_SENIORITY"

/-- Exact non-negative rational number with positive denominator (no Float). -/
structure QRat where
  num : Nat
  den : Nat
  den_pos : 0 < den
  deriving Repr

namespace QRat

def zero : QRat := ⟨0, 1, by omega⟩

def ofNat (n : Nat) : QRat := ⟨n, 1, by omega⟩

def mkPos (num den : Nat) (h : 0 < den) : QRat := ⟨num, den, h⟩

def reduce (q : QRat) : QRat :=
  if q.num == 0 then
    zero
  else
    let g := Nat.gcd q.num q.den
    have hg : 0 < g := Nat.gcd_pos_of_pos_right q.num q.den_pos
    have hd : 0 < q.den / g := Nat.div_pos (Nat.le_of_dvd q.den_pos (Nat.gcd_dvd_right q.num q.den)) hg
    ⟨q.num / g, q.den / g, hd⟩

def add (a b : QRat) : QRat :=
  ⟨a.num * b.den + b.num * a.den, a.den * b.den, Nat.mul_pos a.den_pos b.den_pos⟩

def mul (a b : QRat) : QRat :=
  ⟨a.num * b.num, a.den * b.den, Nat.mul_pos a.den_pos b.den_pos⟩

def divNat (a : QRat) (d : Nat) (hd : 0 < d) : QRat :=
  ⟨a.num, a.den * d, Nat.mul_pos a.den_pos hd⟩

def le (a b : QRat) : Prop :=
  a.num * b.den ≤ b.num * a.den

def leBool (a b : QRat) : Bool :=
  decide (a.num * b.den ≤ b.num * a.den)

def max (a b : QRat) : QRat :=
  if leBool a b then b else a

/-- Deterministic round-half-up to nearest integer euro-cent. -/
def roundHalfUp (q : QRat) : Nat :=
  (2 * q.num + q.den) / (2 * q.den)

end QRat

/-- Input employee dismissal record aligned across Prolog, Lean 4, and Publicodes. -/
structure EmployeeCase where
  contractType : ContractType
  faultLevel : FaultLevel
  eligibilityMonths : Nat
  calculationMonths : Nat
  serviceMonthsCount : Nat
  lastNMonthsTotalCents : Nat
  last3mRegularCents : Nat
  last3mAnnualBonusCents : Nat
  deriving Repr, DecidableEq

inductive SeveranceOutcome where
  | eligible (refSalary : QRat) (amount : QRat)
  | ineligible (reason : IneligibilityReason)
  deriving Repr

def SeveranceOutcome.amount : SeveranceOutcome → QRat
  | .eligible _ amt => amt
  | .ineligible _ => QRat.zero

end FrLaw
