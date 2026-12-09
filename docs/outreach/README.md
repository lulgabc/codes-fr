# Legislative Quality Briefings (`docs/outreach/`)

This directory packages **Codes-FR**'s concrete legislative static-analysis findings for parliamentary drafting review without modifying any audited datasets.

## Contents

- **French Legislative Drafting & Impact Briefing (`PJL 26-192`)**: [`memo_senat_pjl26_192_fr.md`](memo_senat_pjl26_192_fr.md) — French technical memo covering the `Article 34 II. 3°` drafting typo (`L. 624-,6`) and all **34** T0-active citing articles across **6** codes impacted by bill repeals (`L. 1111-24`, `L. 616-2`, `L. 222-2`), with direct Légifrance links and regulatory coordination audit.

> **Scope note on external differential verification**: Across `15,000` test vectors comparing SWI-Prolog and Lean 4 against `@socialgouv/modeles-social` (Publicodes), there are **zero eligibility or structural formula discrepancies** (`MODEL_BUG = 0`). The minor `±1` euro-cent rounding-order differences (`23` IEEE-754 `.5`-cent midpoints and `775` pre-rounding-before-doubling cases) have no practical payroll or legal consequence and are retained solely as mathematical error attribution in [`fr-law-semantics/audit/diff_audit.md`](../../fr-law-semantics/audit/diff_audit.md).
