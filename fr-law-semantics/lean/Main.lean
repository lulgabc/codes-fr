import Lean.Data.Json
import FrLaw.SeveranceSlice

open Lean (Json)
open FrLaw

private def parseContract (s : String) : Except String ContractType :=
  match s with
  | "CDI" => .ok .cdi
  | "CDD" => .ok .cdd
  | other => .error s!"Unknown contract_type: {other}"

private def parseFault (s : String) : Except String FaultLevel :=
  match s with
  | "NONE" => .ok .none
  | "FAUTE_SIMPLE" => .ok .fauteSimple
  | "FAUTE_GRAVE" => .ok .fauteGrave
  | "FAUTE_LOURDE" => .ok .fauteLourde
  | other => .error s!"Unknown fault_level: {other}"

private def parseCase (j : Json) : Except String EmployeeCase := do
  let contractStr ← j.getObjValAs? String "contract_type"
  let faultStr ← j.getObjValAs? String "fault_level"
  let eligM ← j.getObjValAs? Nat "eligibility_months"
  let calcM ← j.getObjValAs? Nat "calculation_months"
  let svcM ← j.getObjValAs? Nat "service_months_count"
  let lastN ← j.getObjValAs? Nat "last_n_months_total_cents"
  let reg3 ← j.getObjValAs? Nat "last_3m_regular_cents"
  let bonus3 ← j.getObjValAs? Nat "last_3m_annual_bonus_cents"
  let contract ← parseContract contractStr
  let fault ← parseFault faultStr
  return {
    contractType := contract
    faultLevel := fault
    eligibilityMonths := eligM
    calculationMonths := calcM
    serviceMonthsCount := svcM
    lastNMonthsTotalCents := lastN
    last3mRegularCents := reg3
    last3mAnnualBonusCents := bonus3
  }

private def outcomeToJson (res : DefaultRes SeveranceOutcome) : Json :=
  match res with
  | .val (.eligible refSal amt) =>
    let refRed := refSal.reduce
    let amtRed := amt.reduce
    Json.mkObj
      [ ("status", Json.str "eligible")
      , ("reason", Json.str "OK")
      , ("ref_salary_num", Json.num refRed.num)
      , ("ref_salary_den", Json.num refRed.den)
      , ("exact_num", Json.num amtRed.num)
      , ("exact_den", Json.num amtRed.den)
      , ("cents_half_up", Json.num amtRed.roundHalfUp)
      ]
  | .val (.ineligible reason) =>
    Json.mkObj
      [ ("status", Json.str "ineligible")
      , ("reason", Json.str reason.toApiString)
      , ("ref_salary_num", Json.num 0)
      , ("ref_salary_den", Json.num 1)
      , ("exact_num", Json.num 0)
      , ("exact_den", Json.num 1)
      , ("cents_half_up", Json.num 0)
      ]
  | .empty =>
    Json.mkObj [("status", Json.str "error"), ("reason", Json.str "EMPTY")]
  | .conflict =>
    Json.mkObj [("status", Json.str "error"), ("reason", Json.str "CONFLICT")]

private partial def loopLines (stdin : IO.FS.Stream) (stdout : IO.FS.Stream) : IO Unit := do
  let line ← stdin.getLine
  if line.isEmpty then
    return ()
  let trimmed := line.trimAscii.toString
  if !trimmed.isEmpty then
    match Json.parse trimmed >>= parseCase with
    | .ok c =>
      stdout.putStrLn (outcomeToJson (evalSeverance c)).compress
      stdout.flush
    | .error err =>
      throw <| IO.userError s!"JSON error: {err}"
  loopLines stdin stdout

def main : IO Unit := do
  let stdin ← IO.getStdin
  let stdout ← IO.getStdout
  loopLines stdin stdout
