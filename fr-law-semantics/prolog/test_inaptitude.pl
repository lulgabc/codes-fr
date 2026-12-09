:- use_module(library(plunit)).
:- use_module(inaptitude_clpq).

:- begin_tests(inaptitude_slice).

mk_case(Contract, Fault, Abusive, EligM, CalcM, SvcM, LastN, Reg3, Bonus3, Res) :-
    evaluate_inaptitude_case(_{
        contract_type: Contract,
        fault_level: Fault,
        abusive_refusal: Abusive,
        eligibility_months: EligM,
        calculation_months: CalcM,
        service_months_count: SvcM,
        last_n_months_total_cents: LastN,
        last_3m_regular_cents: Reg3,
        last_3m_annual_bonus_cents: Bonus3
    }, Res).

test(inaptitude_waives_8m_threshold_5m) :-
    % 5 months at 3000 EUR/month: 2 * 300000 * 5 / 48 = 62500 cents (625 EUR), notice=0
    mk_case('CDI', 'NONE', false, 5, 5, 5, 1500000, 900000, 0, R),
    R.status == "eligible",
    R.exact_num == 62500,
    R.exact_den == 1,
    R.cents_half_up == 62500,
    R.notice_months == 0.

test(inaptitude_zero_months_eligible_zero_amount) :-
    mk_case('CDI', 'NONE', false, 0, 0, 1, 300000, 300000, 0, R),
    R.status == "eligible",
    R.cents_half_up == 0,
    R.notice_months == 0.

test(inaptitude_3m_and_7m) :-
    mk_case('CDI', 'NONE', false, 3, 3, 3, 900000, 900000, 0, R3),
    R3.cents_half_up == 37500,
    R3.notice_months == 0,
    mk_case('CDI', 'NONE', false, 7, 7, 7, 2100000, 900000, 0, R7),
    R7.cents_half_up == 87500,
    R7.notice_months == 1.

test(inaptitude_8m_12m_23m_24m_notice_cliffs) :-
    mk_case('CDI', 'NONE', false, 8, 8, 8, 2400000, 900000, 0, R8),
    R8.cents_half_up == 100000,
    R8.notice_months == 1,
    mk_case('CDI', 'NONE', false, 12, 12, 12, 3600000, 900000, 0, R12),
    R12.cents_half_up == 150000,
    R12.notice_months == 1,
    mk_case('CDI', 'NONE', false, 23, 23, 12, 3600000, 900000, 0, R23),
    R23.notice_months == 1,
    mk_case('CDI', 'NONE', false, 24, 24, 12, 3600000, 900000, 0, R24),
    R24.cents_half_up == 300000,
    R24.notice_months == 2.

test(inaptitude_120m_and_132m) :-
    mk_case('CDI', 'NONE', false, 120, 120, 12, 3600000, 900000, 0, R120),
    R120.cents_half_up == 1500000,
    R120.notice_months == 2,
    mk_case('CDI', 'NONE', false, 132, 132, 12, 3600000, 900000, 0, R132),
    R132.cents_half_up == 1700000,
    R132.notice_months == 2.

test(inaptitude_defeasible_overrides) :-
    mk_case('CDD', 'NONE', false, 24, 24, 12, 3600000, 900000, 0, Rcdd),
    Rcdd.status == "ineligible",
    Rcdd.reason == "NON_CDI",
    mk_case('CDI', 'NONE', true, 36, 36, 12, 3600000, 900000, 0, Rabus),
    Rabus.status == "ineligible",
    Rabus.reason == "ABUSIVE_RECLASSIFICATION_REFUSAL".

test(notice_faute_grave_is_zero) :-
    mk_case('CDI', 'FAUTE_GRAVE', false, 36, 36, 12, 3600000, 900000, 0, Rfg),
    Rfg.notice_months == 0.

test(inaptitude_lt12_avg_and_bonus_prorata) :-
    % ServiceMonths = 10, Last10m total = 2,000,000 -> Avg10 = 200,000
    % Last3m reg = 480,000, Annual bonus = 240,000 -> 3/12 prorata = 60,000 -> (480k+60k)/3 = 180,000
    % RefSal = 200,000, CalcMonths = 10 -> 2 * 200,000 * 10 / 48 = 83,333.333... -> 250000 / 3
    mk_case('CDI', 'NONE', false, 10, 10, 10, 2000000, 480000, 240000, R),
    R.exact_num == 250000,
    R.exact_den == 3,
    R.cents_half_up == 83333,
    R.notice_months == 1.

:- end_tests(inaptitude_slice).
