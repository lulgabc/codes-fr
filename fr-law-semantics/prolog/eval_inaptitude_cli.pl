:- initialization(main, main).

:- use_module(library(http/json)).
:- use_module(inaptitude_clpq).

to_atom_field(Val, Atom) :-
    (   atom(Val) -> Atom = Val
    ;   string(Val) -> atom_string(Atom, Val)
    ).

normalize_inapt_case(Raw, Case) :-
    to_atom_field(Raw.contract_type, Contract),
    to_atom_field(Raw.fault_level, Fault),
    Case = _{
        contract_type: Contract,
        fault_level: Fault,
        abusive_refusal: Raw.abusive_refusal,
        eligibility_months: Raw.eligibility_months,
        calculation_months: Raw.calculation_months,
        service_months_count: Raw.service_months_count,
        last_n_months_total_cents: Raw.last_n_months_total_cents,
        last_3m_regular_cents: Raw.last_3m_regular_cents,
        last_3m_annual_bonus_cents: Raw.last_3m_annual_bonus_cents
    }.

process_stream(In) :-
    read_line_to_string(In, Line),
    (   Line == end_of_file
    ->  true
    ;   (   Line == ""
        ->  true
        ;   atom_json_dict(Line, Raw, []),
            normalize_inapt_case(Raw, Case),
            evaluate_inaptitude_case(Case, Res),
            json_write_dict(current_output, Res, [width(0)]),
            nl,
            flush_output
        ),
        process_stream(In)
    ).

main :-
    process_stream(user_input).
