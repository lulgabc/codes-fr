# AGENTS.md — Execution Constitution

## 1. Non-Negotiable Engineering Guardrails
1. **NO FORMALIZATION WASHING**: Never serialize raw statute text into Lean 4 string structs to check foreign keys or dangling links. All macro cross-reference and structural checks belong exclusively to DuckDB + Soufflé Datalog in Workspace A.
2. **EPISTEMIC SEPARATION**: Never merge counts across different evidence tiers. Every output artifact must live in its designated tier folder:
   - `results/datalog/` -> Deterministic facts derived from immutable T0 XML snapshot.
   - `results/heuristics/` -> Regex/NLP outputs; MUST ship with frozen-seed sample precision JSON.
   - `results/bills/` -> Patch simulation diffs with explicit `UnparsedClause` disclosure.
   - `results/semantics/` -> Three-way differential logs & Lean `#print axioms` proofs.
3. **ANTI-REWARD-HACKING RULE (CRITICAL)**: When a three-way differential test fails between our Lean/Prolog model and the official external oracle (`@socialgouv/modeles-social`, or `openfisca-france` for future tax/CSS slices), you are STRICTLY FORBIDDEN from modifying semantic rules solely to make tests pass. You MUST first read the exact French `LEGIARTI` text in `snapshot.duckdb`, classify the divergence in `audit/diff_audit.md` as `MODEL_BUG`, `EXTERNAL_ADMIN_RULE` / `CASE_LAW_RULE`, or `ORACLE_FLOAT_ROUNDING` (1-cent IEEE-754 JS float rounding artifact), and only patch code for `MODEL_BUG`.
4. **FULL PROVENANCE**: Every exported fault, rule, or counterexample must include the 20-char `LEGIARTI` ID and URL `https://www.legifrance.gouv.fr/codes/article_lc/{LEGIARTI}`.
5. **NEVER HAND-EDIT GENERATED ARTIFACTS**: Fix the upstream ETL, Datalog, Prolog, or Lean source and re-run `make`.

## 2. Human Checkpoint & Failure Protocol
- **HUMAN LOCK FILES**: Phases marked with `HUMAN_CHECKPOINT` cannot proceed until `audit/approvals/<checkpoint_id>.json` exists with `"status": "APPROVED"` and `"reviewer": "<non-agent-name>"`. Agent must NEVER fabricate or modify files under `audit/approvals/`.
- **RETRY CAP**: If any Exit Gate fails 3 consecutive times after targeted fixes, STOP immediately, write a concise root-cause report to `audit/BLOCKED_<phase>.md`, and exit with code 2 for human intervention.
- **BUILDER / VERIFIER ISOLATION**: Verification steps marked `[VERIFIER]` must be executed in a fresh session reading only source XML, code, and outputs—never the Builder's scratchpad or reasoning chain.
