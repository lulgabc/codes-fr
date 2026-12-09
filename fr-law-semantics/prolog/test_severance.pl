:- use_module(library(plunit)).
:- use_module(severance_slice).

:- begin_tests(severance_b1).

test(zero_months_ineligible) :-
    evaluate_case(_{
        contract_type: 'CDI', fault_level: 'NONE',
        eligibility_months: 0, calculation_months: 0,
        service_months_count: 1, last_n_months_total_cents: 300000,
        last_3m_regular_cents: 300000, last_3m_annual_bonus_cents: 0
    }, Res),
    assertion(Res.status == "ineligible"),
    assertion(Res.reason == "INSUFFICIENT_SENIORITY"),
    assertion(scasp_ineligible('CDI', 'NONE', 0, 'INSUFFICIENT_SENIORITY')).

test(seven_months_ineligible_cliff) :-
    evaluate_case(_{
        contract_type: 'CDI', fault_level: 'NONE',
        eligibility_months: 7, calculation_months: 7,
        service_months_count: 7, last_n_months_total_cents: 2100000,
        last_3m_regular_cents: 900000, last_3m_annual_bonus_cents: 0
    }, Res),
    assertion(Res.status == "ineligible"),
    assertion(Res.reason == "INSUFFICIENT_SENIORITY"),
    assertion(scasp_ineligible('CDI', 'NONE', 7, 'INSUFFICIENT_SENIORITY')).

test(eight_months_eligible_boundary) :-
    evaluate_case(_{
        contract_type: 'CDI', fault_level: 'NONE',
        eligibility_months: 8, calculation_months: 8,
        service_months_count: 8, last_n_months_total_cents: 2400000,
        last_3m_regular_cents: 900000, last_3m_annual_bonus_cents: 0
    }, Res),
    assertion(Res.status == "eligible"),
    assertion(Res.exact_num == 50000),
    assertion(Res.exact_den == 1),
    assertion(Res.cents_half_up == 50000),
    assertion(scasp_eligible('CDI', 'NONE', 8)).

test(ten_months_sub_12m_average_rule) :-
    % R.1234-4 1°: 10 months worked at 3000 EUR/mo -> avg = 3000 EUR (NOT 30000/12 = 2500!)
    evaluate_case(_{
        contract_type: 'CDI', fault_level: 'NONE',
        eligibility_months: 10, calculation_months: 10,
        service_months_count: 10, last_n_months_total_cents: 3000000,
        last_3m_regular_cents: 600000, last_3m_annual_bonus_cents: 0
    }, Res),
    assertion(Res.status == "eligible"),
    assertion(Res.ref_salary_num == 300000),
    assertion(Res.ref_salary_den == 1),
    assertion(Res.exact_num == 62500),
    assertion(Res.exact_den == 1).

test(ten_years_exact_120m) :-
    evaluate_case(_{
        contract_type: 'CDI', fault_level: 'NONE',
        eligibility_months: 120, calculation_months: 120,
        service_months_count: 12, last_n_months_total_cents: 3600000,
        last_3m_regular_cents: 900000, last_3m_annual_bonus_cents: 0
    }, Res),
    assertion(Res.status == "eligible"),
    assertion(Res.exact_num == 750000),
    assertion(Res.exact_den == 1).

test(ten_years_five_months_125m) :-
    % 120/48 + 5/36 = 5/2 + 5/36 = 95/36 months * 300000 cents = 791666 + 2/3 cents
    evaluate_case(_{
        contract_type: 'CDI', fault_level: 'NONE',
        eligibility_months: 125, calculation_months: 125,
        service_months_count: 12, last_n_months_total_cents: 3600000,
        last_3m_regular_cents: 900000, last_3m_annual_bonus_cents: 0
    }, Res),
    assertion(Res.status == "eligible"),
    assertion(Res.exact_num == 2375000),
    assertion(Res.exact_den == 3),
    assertion(Res.cents_half_up == 791667).

test(faute_grave_defeats_entitlement) :-
    evaluate_case(_{
        contract_type: 'CDI', fault_level: 'FAUTE_GRAVE',
        eligibility_months: 60, calculation_months: 60,
        service_months_count: 12, last_n_months_total_cents: 3600000,
        last_3m_regular_cents: 900000, last_3m_annual_bonus_cents: 0
    }, Res),
    assertion(Res.status == "ineligible"),
    assertion(Res.reason == "FAUTE_GRAVE"),
    assertion(\+ scasp_eligible('CDI', 'FAUTE_GRAVE', 60)),
    assertion(scasp_ineligible('CDI', 'FAUTE_GRAVE', 60, 'FAUTE_GRAVE')).

test(faute_lourde_defeats_entitlement) :-
    evaluate_case(_{
        contract_type: 'CDI', fault_level: 'FAUTE_LOURDE',
        eligibility_months: 120, calculation_months: 120,
        service_months_count: 12, last_n_months_total_cents: 3600000,
        last_3m_regular_cents: 900000, last_3m_annual_bonus_cents: 0
    }, Res),
    assertion(Res.status == "ineligible"),
    assertion(Res.reason == "FAUTE_LOURDE"),
    assertion(\+ scasp_eligible('CDI', 'FAUTE_LOURDE', 120)),
    assertion(scasp_ineligible('CDI', 'FAUTE_LOURDE', 120, 'FAUTE_LOURDE')).

test(cdd_ineligible) :-
    evaluate_case(_{
        contract_type: 'CDD', fault_level: 'NONE',
        eligibility_months: 24, calculation_months: 24,
        service_months_count: 12, last_n_months_total_cents: 3600000,
        last_3m_regular_cents: 900000, last_3m_annual_bonus_cents: 0
    }, Res),
    assertion(Res.status == "ineligible"),
    assertion(Res.reason == "NON_CDI"),
    assertion(scasp_ineligible('CDD', 'NONE', 24, 'NON_CDI')).

test(annual_bonus_3m_prorata_3_12) :-
    % Last 12m total = 24000 EUR (2000/mo avg, incl. no extra);
    % Last 3m regular = 6000 EUR, annual bonus paid in last 3m = 12000 EUR -> prorata 3/12 = 3000 EUR -> avg_3 = (6000 + 3000)/3 = 3000 EUR!
    evaluate_case(_{
        contract_type: 'CDI', fault_level: 'NONE',
        eligibility_months: 48, calculation_months: 48,
        service_months_count: 12, last_n_months_total_cents: 2400000,
        last_3m_regular_cents: 600000, last_3m_annual_bonus_cents: 1200000
    }, Res),
    assertion(Res.status == "eligible"),
    assertion(Res.ref_salary_num == 300000),
    assertion(Res.ref_salary_den == 1),
    assertion(Res.exact_num == 300000),
    assertion(Res.exact_den == 1).

test(dual_seniority_eligibility_vs_calculation) :-
    % 8m at dismissal dispatch (eligible) and 10m at end of notice period (10/48 = 5/24)
    evaluate_case(_{
        contract_type: 'CDI', fault_level: 'NONE',
        eligibility_months: 8, calculation_months: 10,
        service_months_count: 8, last_n_months_total_cents: 2400000,
        last_3m_regular_cents: 900000, last_3m_annual_bonus_cents: 0
    }, Res),
    assertion(Res.status == "eligible"),
    assertion(Res.exact_num == 62500),
    assertion(Res.exact_den == 1).

:- end_tests(severance_b1).
