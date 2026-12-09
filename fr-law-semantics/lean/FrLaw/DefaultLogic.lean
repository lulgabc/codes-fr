/-!
Catala-style defeasible default logic kernel (`empty | val | conflict`).
Rules are evaluated as an explicit rule set with hierarchical exceptions,
ensuring conflict-freedom and exhaustiveness are genuine semantic properties.
-/

namespace FrLaw

/-- Result of evaluating a default-logic rule set. -/
inductive DefaultRes (α : Type) where
  | empty
  | val (v : α)
  | conflict
  deriving Repr, DecidableEq

/-- A statutory or jurisprudential rule with provenance and overriding exceptions. -/
structure DefaultRule (Ctx α : Type) where
  ruleId : String
  legiId : String
  guard : Ctx → Bool
  value : Ctx → α
  exceptions : List (DefaultRule Ctx α) := []

mutual
  /-- Evaluate a list of sibling default rules on `ctx`, reporting `.conflict` if >1 fire. -/
  def evalDefault {Ctx α : Type} (rules : List (DefaultRule Ctx α)) (ctx : Ctx) : DefaultRes α :=
    match rules with
    | [] => .empty
    | r :: rs =>
      let rest := evalDefault rs ctx
      if r.guard ctx then
        match rest with
        | .empty => evalSingle r ctx
        | .val _ => .conflict
        | .conflict => .conflict
      else
        rest
  termination_by sizeOf rules

  /-- Evaluate a single active rule, allowing its exceptions to override its default value. -/
  def evalSingle {Ctx α : Type} (r : DefaultRule Ctx α) (ctx : Ctx) : DefaultRes α :=
    match r with
    | ⟨_, _, _, value, exceptions⟩ =>
      match evalDefault exceptions ctx with
      | .empty => .val (value ctx)
      | .val v => .val v
      | .conflict => .conflict
  termination_by sizeOf r
end

end FrLaw
