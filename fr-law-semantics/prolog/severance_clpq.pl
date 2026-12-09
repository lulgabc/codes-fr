:- module(severance_clpq, [
    evaluate_case/2,
    ref_salary_clpq/5,
    severance_amount_clpq/3,
    rat_parts/3,
    round_half_up_rat/2
]).

:- use_module(library(clpq)).

%% rat_parts(+Q, -Num, -Den)
%  Extract reduced integer numerator and positive denominator from an exact SWI-Prolog rational.
rat_parts(Q, Num, 1) :-
    integer(Q), !,
    Num = Q.
rat_parts(Q, Num, Den) :-
    rational(Q, Num, Den).

%% round_half_up_rat(+Q, -RoundedInt)
round_half_up_rat(Q, Rounded) :-
    rat_parts(Q, Num, Den),
    Rounded is (2 * Num + Den) // (2 * Den).

%% ref_salary_clpq(+ServiceMonths, +LastNTotalCents, +Last3mRegCents, +Last3mBonusCents, -RefSalary)
%  Code du travail art. R. 1234-4 (LEGIARTI000035644695):
%   1) Average over min(12, ServiceMonths) worked months prior to dismissal;
%   2) 1/3 of last 3 months with annual/exceptional bonuses prorated at 3/12.
ref_salary_clpq(ServiceMonths, LastNTotalCents, Last3mRegCents, Last3mBonusCents, RefSalary) :-
    ServiceMonths > 0,
    {
        AvgN = LastNTotalCents / ServiceMonths,
        Avg3 = (Last3mRegCents + (3 / 12) * Last3mBonusCents) / 3
    },
    ( { AvgN >= Avg3 } ->
        RefSalary = AvgN
    ;   RefSalary = Avg3
    ).

%% severance_amount_clpq(+CalcMonths, +RefSalary, -Amount)
%  Code du travail art. R. 1234-1 (LEGIARTI000035644687) & R. 1234-2 (LEGIARTI000035644692):
%   <= 120 months: 1/4 month per year = 1/48 per complete month;
%   >  120 months: 1/3 month per year = 1/36 per complete month.
severance_amount_clpq(CalcMonths, RefSalary, Amount) :-
    CalcMonths >= 0,
    M1 is min(CalcMonths, 120),
    M2 is max(CalcMonths - 120, 0),
    {
        Amount = RefSalary * (M1 / 48 + M2 / 36)
    }.

ineligibility_reason('CDD', _, _, "NON_CDI") :- !.
ineligibility_reason('CDI', 'FAUTE_LOURDE', _, "FAUTE_LOURDE") :- !.
ineligibility_reason('CDI', 'FAUTE_GRAVE', _, "FAUTE_GRAVE") :- !.
ineligibility_reason('CDI', _, EligMonths, "INSUFFICIENT_SENIORITY") :-
    EligMonths < 8, !.

%% evaluate_case(+CaseDict, -ResultDict)
evaluate_case(Case, Result) :-
    Contract = Case.contract_type,
    Fault = Case.fault_level,
    EligMonths = Case.eligibility_months,
    CalcMonths = Case.calculation_months,
    ServiceMonths = Case.service_months_count,
    LastNTotal = Case.last_n_months_total_cents,
    Last3mReg = Case.last_3m_regular_cents,
    Last3mBonus = Case.last_3m_annual_bonus_cents,
    (   ineligibility_reason(Contract, Fault, EligMonths, Reason)
    ->  Result = _{
            status: "ineligible",
            reason: Reason,
            ref_salary_num: 0,
            ref_salary_den: 1,
            exact_num: 0,
            exact_den: 1,
            cents_half_up: 0
        }
    ;   ref_salary_clpq(ServiceMonths, LastNTotal, Last3mReg, Last3mBonus, RefSal),
        severance_amount_clpq(CalcMonths, RefSal, Amt),
        rat_parts(RefSal, RefNum, RefDen),
        rat_parts(Amt, AmtNum, AmtDen),
        round_half_up_rat(Amt, Cents),
        Result = _{
            status: "eligible",
            reason: "OK",
            ref_salary_num: RefNum,
            ref_salary_den: RefDen,
            exact_num: AmtNum,
            exact_den: AmtDen,
            cents_half_up: Cents
        }
    ).
