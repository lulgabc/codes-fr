import readline from "node:readline";
import pkg from "@socialgouv/modeles-social";

const {
  IndemniteLicenciementPublicodes,
  PreavisLicenciementPublicodes,
  ReferenceSalaryFactory,
  SupportedCc,
  indemniteLicenciementModeles,
  preavisLicenciementModeles,
} = pkg;

// Keep stdout clean NDJSON.
console.warn = () => {};
console.info = () => {};

const inaptPublicodes = new IndemniteLicenciementPublicodes(indemniteLicenciementModeles);
const preavisPublicodes = new PreavisLicenciementPublicodes(preavisLicenciementModeles);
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

function mapNoticeBucket(months) {
  if (months < 6) return "'Moins de 6 mois'";
  if (months < 24) return "'6 mois à moins de 2 ans'";
  return "'Plus de 2 ans'";
}

function evalCase(c) {
  const isSeriousFault = c.fault_level === "FAUTE_GRAVE" || c.fault_level === "FAUTE_LOURDE";
  const noticeBucket = mapNoticeBucket(c.eligibility_months);
  const preavisRes = preavisPublicodes.calculateLegal({
    "contrat salarié . convention collective . ancienneté légal": noticeBucket,
    "contrat salarié . travailleur handicapé": "non",
  });
  const legalNoticeMonths = Number(preavisRes.result?.value ?? 0);
  const noticeScope = isSeriousFault ? "OUT_OF_ORACLE_SCOPE_FAUTE_GRAVE" : "IN_SCOPE";

  if (c.abusive_refusal === true) {
    return {
      status: "ineligible",
      oracle_scope: "OUT_OF_ORACLE_SCOPE_ABUSIVE_REFUSAL",
      cents_float_round: 0,
      notice_months: isSeriousFault ? 0 : legalNoticeMonths,
      notice_scope: noticeScope,
    };
  }

  const salaires = buildSalaryPeriods(c);
  const refSalEuros = salaryHelper.computeReferenceSalary({ salaires });

  const args = {
    typeContratTravail: c.contract_type.toLowerCase(),
    // L. 1226-14 medical inaptitude is non-disciplinary; Publicodes fault gate is checked separately via oracle_scope
    licenciementFauteGrave: isSeriousFault ? "oui" : "non",
    "contrat salarié . indemnité de licenciement . inaptitude suite à un accident ou maladie professionnelle":
      "oui",
    "contrat salarié . indemnité de licenciement . ancienneté requise en année": String(
      c.eligibility_months / 12
    ),
    "contrat salarié . indemnité de licenciement . ancienneté en année": String(
      c.calculation_months / 12
    ),
    salaryPeriods: JSON.stringify(salaires),
    licenciement: "oui",
  };
  if (refSalEuros === 0) {
    args["contrat salarié . indemnité de licenciement . salaire de référence"] = "0";
  }

  const res = inaptPublicodes.calculate(args);
  if (res.type === "ineligibility") {
    return {
      status: "ineligible",
      oracle_scope: isSeriousFault ? "OUT_OF_ORACLE_SCOPE_FAUTE_GRAVE" : "IN_SCOPE",
      cents_float_round: 0,
      notice_months: isSeriousFault ? 0 : legalNoticeMonths,
      notice_scope: noticeScope,
    };
  }
  if (res.type === "result") {
    const euros = Number(res.result?.value ?? 0);
    return {
      status: "eligible",
      oracle_scope: "IN_SCOPE",
      cents_float_round: Math.round(euros * 100),
      notice_months: isSeriousFault ? 0 : legalNoticeMonths,
      notice_scope: noticeScope,
    };
  }
  return {
    status: "error",
    oracle_scope: "ERROR",
    cents_float_round: 0,
    notice_months: isSeriousFault ? 0 : legalNoticeMonths,
    notice_scope: noticeScope,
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
