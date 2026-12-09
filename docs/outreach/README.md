# Upstream Outreach & Real-World Impact Reports (`docs/outreach/`)

This directory packages **Codes-FR**'s concrete empirical findings for upstream maintainers and legislative drafting reviewers without modifying any audited datasets.

## Contents

1. **Upstream Bug Report Draft (`@socialgouv/modeles-social` / *Code du travail numérique*)**:
   - [`issue_socialgouv_modeles_social.md`](issue_socialgouv_modeles_social.md): Ready-to-file French + English issue documenting the `L. 1226-14` pre-rounding-before-doubling artifact (`775 / 2,697` in-scope vectors differing by `±1` cent) and IEEE-754 `.5`-cent midpoint drift (`23 / 10,000` vectors).
   - [`repro_socialgouv_rounding.mjs`](repro_socialgouv_rounding.mjs): Zero-float BigInt exact-rational verification script proving all 3 cases live against installed `@socialgouv/modeles-social@4.257.0`.

   ```sh
   node docs/outreach/repro_socialgouv_rounding.mjs
   ```

   If you choose to submit the issue manually to `SocialGouv/code-du-travail-numerique` after reviewing it:

   ```sh
   # Review first, then optionally submit via GitHub CLI:
   # gh issue create --repo SocialGouv/code-du-travail-numerique \
   #   --title "[modèles] Indemnité de licenciement (L. 1226-14) : double arrondi causant des écarts de +/- 1 centime en cas d'inaptitude professionnelle" \
   #   --body-file docs/outreach/issue_socialgouv_modeles_social.md
   ```

2. **French Legislative Drafting & Impact Briefing (`PJL 26-192`)**:
   - [`memo_senat_pjl26_192_fr.md`](memo_senat_pjl26_192_fr.md): Complete French technical memo covering the `Article 34 II. 3°` drafting typo (`L. 624-,6`) and all **34** T0-active citing articles across **6** codes impacted by bill repeals (`L. 1111-24`, `L. 616-2`, `L. 222-2`), with direct Légifrance links and regulatory coordination audit.
