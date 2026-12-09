/**
 * Standalone, zero-float BigInt reproduction script for two rounding artifacts
 * discovered in @socialgouv/modeles-social (Publicodes v4.257.0) during
 * 15,000-vector 3-way differential verification (Codes-FR).
 *
 * Run from repo root:
 *   node docs/outreach/repro_socialgouv_rounding.mjs
 */

import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const pkg = require("../../fr-law-semantics/node_modules/@socialgouv/modeles-social/lib/index.js");

const {
  IndemniteLicenciementPublicodes,
  ReferenceSalaryFactory,
  SupportedCc,
  indemniteLicenciementModeles,
} = pkg;

console.warn = () => {};
console.info = () => {};

const publicodes = new IndemniteLicenciementPublicodes(indemniteLicenciementModeles);
const salaryHelper = new ReferenceSalaryFactory().create(SupportedCc.default);

const FRENCH_MONTHS = [
  "novembre 2026", "octobre 2026", "septembre 2026", "août 2026",
  "juillet 2026", "juin 2026", "mai 2026", "avril 2026",
  "mars 2026", "février 2026", "janvier 2026", "décembre 2025",
];

function gcd(a, b) {
  a = a < 0n ? -a : a;
  b = b < 0n ? -b : b;
  while (b !== 0n) {
    const t = a % b;
    a = b;
    b = t;
  }
  return a;
}

function makeRat(n, d = 1n) {
  const g = gcd(n, d);
  return { n: n / g, d: d / g };
}

function addRat(a, b) {
  return makeRat(a.n * b.d + b.n * a.d, a.d * b.d);
}

function mulRat(a, b) {
  return makeRat(a.n * b.n, a.d * b.d);
}

function maxRat(a, b) {
  return a.n * b.d >= b.n * a.d ? a : b;
}

function roundHalfUp(q) {
  if (q.n <= 0n) return 0;
  return Number((2n * q.n + q.d) / (2n * q.d));
}

function buildPeriods(c) {
  const n = Math.max(1, Math.min(12, c.service_months_count));
  const last3Total = c.last_3m_regular_cents + c.last_3m_annual_bonus_cents;
  const prior = Math.max(0, c.last_n_months_total_cents - last3Total);
  const periods = [];
  for (let i = 0; i < n; i++) {
    let val = 0;
    let prime = 0;
    if (i === 0) {
      val = last3Total;
      prime = c.last_3m_annual_bonus_cents;
    } else if (i === 3) {
      val = prior;
    }
    const row = { month: FRENCH_MONTHS[i], value: val / 100 };
    if (prime > 0) row.prime = prime / 100;
    periods.push(row);
  }
  return periods;
}

function evalPublicodes(c) {
  const salaires = buildPeriods(c);
  salaryHelper.computeReferenceSalary({ salaires });
  const res = publicodes.calculate({
    typeContratTravail: "cdi",
    licenciementFauteGrave: "non",
    "contrat salarié . indemnité de licenciement . inaptitude suite à un accident ou maladie professionnelle":
      c.inaptitude ? "oui" : "non",
    "contrat salarié . indemnité de licenciement . ancienneté requise en année": String(
      c.eligibility_months / 12
    ),
    "contrat salarié . indemnité de licenciement . ancienneté en année": String(
      c.calculation_months / 12
    ),
    salaryPeriods: JSON.stringify(salaires),
    licenciement: "oui",
  });
  const euros = Number(res.result?.value ?? 0);
  return { euros, cents: Math.round(euros * 100) };
}

function evalExactCents(c) {
  const avgN = makeRat(BigInt(c.last_n_months_total_cents), BigInt(c.service_months_count));
  const prorataBonus = makeRat(BigInt(c.last_3m_annual_bonus_cents) * 3n, 12n);
  const avg3 = mulRat(addRat(makeRat(BigInt(c.last_3m_regular_cents), 1n), prorataBonus), makeRat(1n, 3n));
  const refSal = maxRat(avgN, avg3);

  const m = BigInt(c.calculation_months);
  const first10 = m < 120n ? m : 120n;
  const over10 = m > 120n ? m - 120n : 0n;
  const factor = addRat(makeRat(first10, 48n), makeRat(over10, 36n));
  const baseAmt = mulRat(refSal, factor);
  const finalAmt = c.inaptitude ? mulRat(baseAmt, makeRat(2n, 1n)) : baseAmt;

  return {
    exactRat: finalAmt,
    exactCents: roundHalfUp(finalAmt),
    preRoundedDoubleCents: 2 * roundHalfUp(baseAmt),
  };
}

const CASES = [
  {
    name: "L.1226-14 pre-rounding (-1c): 121m @ 3,000 EUR/mo",
    input: {
      inaptitude: true,
      eligibility_months: 121,
      calculation_months: 121,
      service_months_count: 12,
      last_n_months_total_cents: 3600000,
      last_3m_regular_cents: 900000,
      last_3m_annual_bonus_cents: 0,
    },
    expectedExactCents: 1516667,
    expectedPublicodesCents: 1516666,
  },
  {
    name: "L.1226-14 pre-rounding (+1c): 122m @ 3,000 EUR/mo",
    input: {
      inaptitude: true,
      eligibility_months: 122,
      calculation_months: 122,
      service_months_count: 12,
      last_n_months_total_cents: 3600000,
      last_3m_regular_cents: 900000,
      last_3m_annual_bonus_cents: 0,
    },
    expectedExactCents: 1533333,
    expectedPublicodesCents: 1533334,
  },
  {
    name: "L.1234-9 IEEE-754 .5c midpoint (-1c): 16m, exact 638515/2 c",
    input: {
      inaptitude: false,
      eligibility_months: 10,
      calculation_months: 16,
      service_months_count: 10,
      last_n_months_total_cents: 4597308,
      last_3m_regular_cents: 2298654,
      last_3m_annual_bonus_cents: 2298654,
    },
    expectedExactCents: 319258,
    expectedPublicodesCents: 319257,
  },
];

console.log(`Package: ${pkg.default ? "cjs" : "esm"} | Version check via @socialgouv/modeles-social\n`);
console.log("| Case | Exact Rational (c) | Exact Statutory (EUR) | Publicodes (EUR) | Delta (c) |");
console.log("| --- | --- | ---: | ---: | ---: |");

for (const tc of CASES) {
  const exact = evalExactCents(tc.input);
  const pub = evalPublicodes(tc.input);
  const delta = pub.cents - exact.exactCents;

  if (exact.exactCents !== tc.expectedExactCents || pub.cents !== tc.expectedPublicodesCents) {
    throw new Error(
      `Mismatch on ${tc.name}: exact=${exact.exactCents} (exp ${tc.expectedExactCents}), pub=${pub.cents} (exp ${tc.expectedPublicodesCents})`
    );
  }

  console.log(
    `| ${tc.name} | \`${exact.exactRat.n}/${exact.exactRat.d}\` | ${(exact.exactCents / 100).toFixed(2)} EUR | ${pub.euros.toFixed(2)} EUR | ${delta > 0 ? `+${delta}` : delta} |`
  );
}

console.log("\nAll 3 rounding discrepancy witnesses verified successfully.");
