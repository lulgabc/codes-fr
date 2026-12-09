:- module(severance_slice, [
    scasp_eligible/3,
    scasp_ineligible/4,
    justify_case/2,
    evaluate_case/2,
    ref_salary_clpq/5,
    severance_amount_clpq/3,
    rat_parts/3,
    round_half_up_rat/2
]).

:- use_module(library(scasp)).
:- use_module(library(scasp/human)).
:- use_module(severance_clpq).

% s(CASP) defeasible eligibility model for Code du travail art. L. 1234-9 (LEGIARTI000035644154)
:- style_check(-singleton).

#pred cdi_contract(C) :: 'the employee holds a permanent CDI contract (@(C)) [LEGIARTI000035644154]'.
#pred non_cdi_contract(C) :: 'the contract (@(C)) is not a CDI contract [LEGIARTI000035644154]'.
#pred seniority_at_least_8_months(M) :: 'continuous seniority @(M) months meets the 8-month statutory threshold [LEGIARTI000035644154]'.
#pred seniority_below_8_months(M) :: 'continuous seniority @(M) months is below the 8-month statutory threshold [LEGIARTI000035644154]'.
#pred serious_misconduct(F) :: 'dismissal is grounded on @(F), defeating statutory severance [LEGIARTI000035644154]'.
#pred eligible_l1234_9(C, F, M) :: 'the employee is eligible for statutory severance under art. L. 1234-9 (contract=@(C), fault=@(F), seniority=@(M)m)'.
#pred ineligible_l1234_9(C, F, M, R) :: 'the employee is ineligible for statutory severance under art. L. 1234-9 (reason=@(R))'.

:- style_check(+singleton).

cdi_contract('CDI').
non_cdi_contract('CDD').

seniority_at_least_8_months(M) :- M #>= 8.
seniority_below_8_months(M) :- M #< 8.

serious_misconduct('FAUTE_GRAVE').
serious_misconduct('FAUTE_LOURDE').

eligible_l1234_9(Contract, Fault, Months) :-
    cdi_contract(Contract),
    seniority_at_least_8_months(Months),
    not serious_misconduct(Fault).

ineligible_l1234_9(Contract, _, _, 'NON_CDI') :-
    non_cdi_contract(Contract).
ineligible_l1234_9(Contract, Fault, _, 'FAUTE_LOURDE') :-
    cdi_contract(Contract),
    Fault = 'FAUTE_LOURDE'.
ineligible_l1234_9(Contract, Fault, _, 'FAUTE_GRAVE') :-
    cdi_contract(Contract),
    Fault = 'FAUTE_GRAVE'.
ineligible_l1234_9(Contract, Fault, Months, 'INSUFFICIENT_SENIORITY') :-
    cdi_contract(Contract),
    not serious_misconduct(Fault),
    seniority_below_8_months(Months).

scasp_eligible(Contract, Fault, Months) :-
    scasp(eligible_l1234_9(Contract, Fault, Months), []).

scasp_ineligible(Contract, Fault, Months, Reason) :-
    scasp(ineligible_l1234_9(Contract, Fault, Months, Reason), []).

%% justify_case(+CaseDict, -Text)
%  Run s(CASP) and capture human-readable justification tree alongside CLP(Q) exact figures.
justify_case(Case, Text) :-
    Contract = Case.contract_type,
    Fault = Case.fault_level,
    EligMonths = Case.eligibility_months,
    evaluate_case(Case, Eval),
    (   Eval.status == "eligible"
    ->  once(scasp(eligible_l1234_9(Contract, Fault, EligMonths), [tree(Tree)]))
    ;   atom_string(ReasonAtom, Eval.reason),
        once(scasp(ineligible_l1234_9(Contract, Fault, EligMonths, ReasonAtom), [tree(Tree)]))
    ),
    with_output_to(string(TreeStr),
        human_justification_tree(Tree, [unicode(true), depth(10)])),
    format(string(Text),
        "Status: ~w (~w) | Exact: ~w/~w cents | Half-up: ~w cents~n~s",
        [Eval.status, Eval.reason, Eval.exact_num, Eval.exact_den, Eval.cents_half_up, TreeStr]).
