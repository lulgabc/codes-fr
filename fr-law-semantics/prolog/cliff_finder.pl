:- initialization(main, main).

:- use_module(library(clpq)).
:- use_module(severance_slice).

%% Search for the statutory cliff at 7 -> 8 months and verify 10-year continuity via CLP(Q).
verify_cliffs(Report) :-
    % 1. Locate exact eligibility cliff between M_lo (7) and M_hi (8) with fixed ref salary 300000 cents (3000 EUR)
    RefSal = 300000,
    evaluate_case(_{
        contract_type: 'CDI', fault_level: 'NONE',
        eligibility_months: 7, calculation_months: 7,
        service_months_count: 7, last_n_months_total_cents: 2100000,
        last_3m_regular_cents: 900000, last_3m_annual_bonus_cents: 0
    }, R7),
    evaluate_case(_{
        contract_type: 'CDI', fault_level: 'NONE',
        eligibility_months: 8, calculation_months: 8,
        service_months_count: 8, last_n_months_total_cents: 2400000,
        last_3m_regular_cents: 900000, last_3m_annual_bonus_cents: 0
    }, R8),
    R7.status == "ineligible",
    R8.status == "eligible",
    R8.cents_half_up =:= 50000,

    % 2. CLP(Q) non-inversion check around 10-year boundary (119 -> 120 -> 121 months) and >= 8m
    severance_amount_clpq(119, RefSal, A119),
    severance_amount_clpq(120, RefSal, A120),
    severance_amount_clpq(121, RefSal, A121),
    { A119 < A120, A120 < A121, Diff1 = A120 - A119, Diff2 = A121 - A120, Diff2 > Diff1 },
    rat_parts(A119, N119, D119),
    rat_parts(A120, N120, D120),
    rat_parts(A121, N121, D121),

    % Also verify via CLP(Q) that for all M >= 8, M_next = M + 1 gives strictly positive delta when RefSal > 0
    \+ (between(8, 240, M),
        MNext is M + 1,
        severance_amount_clpq(M, RefSal, AM),
        severance_amount_clpq(MNext, RefSal, AMNext),
        { AMNext =< AM }),

    format(string(Report),
        "=== CLP(Q) Cliff & Continuity Analysis ===~n\c
         - Statutory Cliff Located: 7m -> 8m (at 3,000.00 EUR/month ref salary):~n\c
           * 7 months: status=~w (~w), amount=0 cents~n\c
           * 8 months: status=~w, exact=~w/~w cents (~w cents = 500.00 EUR)~n\c
         - 10-Year Boundary Continuity (119m -> 120m -> 121m at 3,000.00 EUR):~n\c
           * 119 months: ~w/~w cents~n\c
           * 120 months: ~w/~w cents (exact 2.5x ref salary, no downward jump)~n\c
           * 121 months: ~w/~w cents (slope steps smoothly from 1/48 to 1/36)~n\c
         - Monotonicity check across all M in [8..240]: PASSED (zero inversions)~n",
        [R7.status, R7.reason, R8.status, R8.exact_num, R8.exact_den, R8.cents_half_up,
         N119, D119, N120, D120, N121, D121]).

representative_profiles([
    "Profile 1: Eligible 8-month CDI (< 12m average rule, R.1234-4 1°)" - _{
        contract_type: 'CDI', fault_level: 'NONE',
        eligibility_months: 8, calculation_months: 8,
        service_months_count: 8, last_n_months_total_cents: 2400000,
        last_3m_regular_cents: 900000, last_3m_annual_bonus_cents: 0
    },
    "Profile 2: Ineligible 7-month CDI (statutory cliff under L.1234-9)" - _{
        contract_type: 'CDI', fault_level: 'NONE',
        eligibility_months: 7, calculation_months: 7,
        service_months_count: 7, last_n_months_total_cents: 2100000,
        last_3m_regular_cents: 900000, last_3m_annual_bonus_cents: 0
    },
    "Profile 3: Eligible 10y5m (125m) CDI with 3m annual bonus prorated 3/12" - _{
        contract_type: 'CDI', fault_level: 'NONE',
        eligibility_months: 123, calculation_months: 125,
        service_months_count: 12, last_n_months_total_cents: 3600000,
        last_3m_regular_cents: 900000, last_3m_annual_bonus_cents: 1200000
    },
    "Profile 4: Defeated by faute grave (L.1234-9 exception override)" - _{
        contract_type: 'CDI', fault_level: 'FAUTE_GRAVE',
        eligibility_months: 60, calculation_months: 62,
        service_months_count: 12, last_n_months_total_cents: 3600000,
        last_3m_regular_cents: 900000, last_3m_annual_bonus_cents: 0
    },
    "Profile 5: Defeated by faute lourde (a fortiori under faute grave)" - _{
        contract_type: 'CDI', fault_level: 'FAUTE_LOURDE',
        eligibility_months: 120, calculation_months: 120,
        service_months_count: 12, last_n_months_total_cents: 3600000,
        last_3m_regular_cents: 900000, last_3m_annual_bonus_cents: 0
    }
]).

main :-
    verify_cliffs(CliffReport),
    representative_profiles(Profiles),
    open('results/semantics/prolog_justifications.txt', write, Out),
    write(Out, "# SWI-Prolog CLP(Q) + s(CASP) Verification & Justification Trees\n"),
    write(Out, "# Provenance: Code du travail L.1234-9 (LEGIARTI000035644154), "),
    write(Out, "R.1234-1 (LEGIARTI000035644687), R.1234-2 (LEGIARTI000035644692), "),
    write(Out, "R.1234-4 (LEGIARTI000035644695)\n\n"),
    write(Out, CliffReport),
    nl(Out),
    forall(member(Label - Case, Profiles), (
        justify_case(Case, JText),
        format(Out, "--- ~s ---~n~s~n", [Label, JText])
    )),
    close(Out),
    write(CliffReport),
    writeln("Wrote results/semantics/prolog_justifications.txt").
