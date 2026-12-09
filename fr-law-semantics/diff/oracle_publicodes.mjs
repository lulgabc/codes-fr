import readline from "node:readline";
import pkg from "@socialgouv/modeles-social";

const {
  IndemniteLicenciementPublicodes,
  ReferenceSalaryFactory,
  SupportedCc,
  indemniteLicenciementModeles,
} = pkg;

// Silence noisy Publicodes internal unit-warning logs so stdout remains strict NDJSON.
console.warn = () => {};
console.info = () => {};

const publicodes = new IndemniteLicenciementPublicodes(indemniteLicenciementModeles);
const salaryHelper = new ReferenceSalaryFactory().create(SupportedCc.default);

const FRENCH_MONTHS = [
  "novembre 2026",
  "octobre 2026",
  "septembre 2026",
  "août 2026",
  "juillet 2026",
  "juin 2026",
  "mai 2026",
  "avril 2026",
  "mars 2026",
  "février 2026",
  "janvier 2026",
  "décembre 2025",
];

function buildSalaryPeriods(c) {
  const n = Math.max(1, Math.min(12, c.service_months_count));
  const last3Total = c.last_3m_regular_cents + c.last_3m_annual_bonus_cents;
  const priorMonths = Math.max(0, c.last_n_months_total_cents - last3Total);

  const periods = [];
  for (let i = 0; i < n; i++) {
    let valCents = 0;
    let primeCents = 0;
    if (i === 0) {
      valCents = last3Total;
      primeCents = c.last_3m_annual_bonus_cents;
    } else if (i === 3) {
      valCents = priorMonths;
    }
    const row = {
      month: FRENCH_MONTHS[i],
      value: valCents / 100,
    };
    if (primeCents > 0) {
      row.prime = primeCents / 100;
    }
    periods.push(row);
  }
  return periods;
}

function evalCase(c) {
  const salaires = buildSalaryPeriods(c);
  const refSalEuros = salaryHelper.computeReferenceSalary({ salaires });
  const isFauteGrave =
    c.fault_level === "FAUTE_GRAVE" || c.fault_level === "FAUTE_LOURDE";

  const args = {
    typeContratTravail: c.contract_type.toLowerCase(),
    licenciementFauteGrave: isFauteGrave ? "oui" : "non",
    "contrat salarié . indemnité de licenciement . inaptitude suite à un accident ou maladie professionnelle":
      "non",
    "contrat salarié . indemnité de licenciement . ancienneté requise en année":
      String(c.eligibility_months / 12),
    "contrat salarié . indemnité de licenciement . ancienneté en année":
      String(c.calculation_months / 12),
    salaryPeriods: JSON.stringify(salaires),
    licenciement: "oui",
  };

  // Work around mapLegalSalaryArgs `if (value)` skipping 0-euro salary
  if (refSalEuros === 0) {
    args["contrat salarié . indemnité de licenciement . salaire de référence"] = "0";
  }

  const res = publicodes.calculate(args);
  if (res.type === "ineligibility") {
    return {
      status: "ineligible",
      ineligibility: res.ineligibility,
      cents_float_round: 0,
      raw_euros: 0,
      ref_sal_euros: 0,
    };
  }
  if (res.type === "result") {
    const euros = Number(res.result?.value ?? 0);
    return {
      status: "eligible",
      ineligibility: "",
      cents_float_round: Math.round(euros * 100),
      raw_euros: euros,
      ref_sal_euros: refSalEuros,
    };
  }
  return {
    status: "error",
    ineligibility: JSON.stringify(res),
    cents_float_round: 0,
    raw_euros: 0,
    ref_sal_euros: refSalEuros,
  };
}

const rl = readline.createInterface({
  input: process.stdin,
  crlfDelay: Infinity,
});

for await (const line of rl) {
  const trimmed = line.trim();
  if (!trimmed) continue;
  const c = JSON.parse(trimmed);
  process.stdout.write(JSON.stringify(evalCase(c)) + "\n");
}
