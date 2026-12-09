:- module(inaptitude_clpq, [
    eval_inaptitude_pro/9,
    statutory_notice_months/3,
    evaluate_inaptitude_case/2
]).

:- use_module(library(clpq)).
:- use_module(severance_clpq).

%% statutory_notice_months(+FaultLevel, +EligibilityMonths, -Months)
%  Code du travail art. L. 1234-1 (LEGIARTI000006901112) & L. 1234-5 (LEGIARTI000006901118):
%   faute grave / faute lourde -> 0
%   < 6 months -> 0; [6, 24) months -> 1; >= 24 months -> 2
statutory_notice_months('FAUTE_GRAVE', _, 0) :- !.
statutory_notice_months('FAUTE_LOURDE', _, 0) :- !.
statutory_notice_months(_, EligMonths, 2) :-
    EligMonths >= 24, !.
statutory_notice_months(_, EligMonths, 1) :-
    EligMonths >= 6, !.
statutory_notice_months(_, _, 0).

inapt_ineligibility_reason('CDD', _, "NON_CDI") :- !.
inapt_ineligibility_reason('CDI', true, "ABUSIVE_RECLASSIFICATION_REFUSAL") :- !.

%% eval_inaptitude_pro(+ContractType, +AbusiveRefusal, +CalcMonths, +ServiceMonths, +LastNTotal, +Last3Reg, +Last3Bonus, -StatusInfo, -AmountCents)
%  Code du travail art. L. 1226-14 (LEGIARTI000006900981):
%   2x L. 1234-9 calculation, waiving the 8-month eligibility threshold, barred only on non-CDI or abusive refusal.
eval_inaptitude_pro(Contract, Abusive, _CalcM, _SvcM, _LastN, _Last3R, _Last3B, ineligible(Reason), ExactRat) :-
    inapt_ineligibility_reason(Contract, Abusive, Reason), !,
    ExactRat = 0.
eval_inaptitude_pro('CDI', false, CalcMonths, ServiceMonths, LastNTotal, Last3Reg, Last3Bonus, eligible(RefSal), Amt) :-
    ref_salary_clpq(ServiceMonths, LastNTotal, Last3Reg, Last3Bonus, RefSal),
    severance_amount_clpq(CalcMonths, RefSal, BaseAmt),
    { Amt = 2 * BaseAmt }.

normalize_bool(true, true) :- !.
normalize_bool("true", true) :- !.
normalize_bool(1, true) :- !.
normalize_bool(_, false).

%% evaluate_inaptitude_case(+CaseDict, -ResultDict)
evaluate_inaptitude_case(Case, Result) :-
    Contract = Case.contract_type,
    Fault = Case.fault_level,
    normalize_bool(Case.abusive_refusal, Abusive),
    EligMonths = Case.eligibility_months,
    CalcMonths = Case.calculation_months,
    ServiceMonths = Case.service_months_count,
    LastNTotal = Case.last_n_months_total_cents,
    Last3Reg = Case.last_3m_regular_cents,
    Last3Bonus = Case.last_3m_annual_bonus_cents,
    statutory_notice_months(Fault, EligMonths, NoticeMonths),
    eval_inaptitude_pro(Contract, Abusive, CalcMonths, ServiceMonths, LastNTotal, Last3Reg, Last3Bonus, StatusInfo, Amt),
    (   StatusInfo = ineligible(Reason)
    ->  Result = _{
            status: "ineligible",
            reason: Reason,
            exact_num: 0,
            exact_den: 1,
            cents_half_up: 0,
            notice_months: NoticeMonths
        }
    ;   rat_parts(Amt, AmtNum, AmtDen),
        round_half_up_rat(Amt, Cents),
        Result = _{
            status: "eligible",
            reason: "OK",
            exact_num: AmtNum,
            exact_den: AmtDen,
            cents_half_up: Cents,
            notice_months: NoticeMonths
        }
    ).
