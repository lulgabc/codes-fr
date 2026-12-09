# Legislative CI Report: SENAT-PJL-26-192

- **Source**: https://www.senat.fr/leg/pjl26-192.html
- **HTML SHA-256**: `047430c609611da4e895c8ad7a3d6af071219661b5ffd9fd7827590ec84b66c5`
- **Selected Bill Articles**: Article 10, Article 26, Article 28, Article 34, Article 51
- **Soufflé CI Runtime**: `0.4926s`

## Coverage & Honest Disclosure (`UnparsedClause`)
- Total clauses/operations inspected: **65**
- Whole-article operations parsed: **16** (24.62%) — `RepealArticle=5`, `InsertArticle=6`, `ReplaceArticle=5`
- Disclosed `UnparsedClause`: **49** (`{"ARTICLE_RENUMBERING": 1, "EFFECTIVE_DATE_OR_TRANSITIONAL": 4, "HEADING_REPLACEMENT": 3, "NON_CODIFIED_STATUTE": 3, "STRUCTURAL_DIVISION_INSERTION": 3, "STRUCTURAL_DIVISION_REPEAL": 2, "SUB_ARTICLE_EDIT": 33}`)

## L1 Target Existence
- Checked: **16** (`{"OK_ACTIVE": 10, "ANCHOR_OK_ACTIVE|NEW_ID_AVAILABLE": 5, "ANCHOR_NOT_FOUND|NEW_ID_AVAILABLE": 1}`)

- **WARNING (INS-045 / Article 34 II 3°)**: Possible drafting typo in bill text 'L. 624-,6': normalized 'L 624-6' exists as LEGIARTI000037201782 (https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000037201782)

## L2 Inserted / Replaced Article Citation Validity
- Internal code citations checked via Soufflé: **15** (`{"VALID_ACTIVE": 15}`)
- External / non-code citations segregated: **2**

## L3 Full 77-Text Repeal Impact
- Active citing articles impacted: **33** across **5** texts
- Newly created regulatory-to-statute hierarchy debt rows: **29**
- Already mentioned in same bill's unparsed clauses: **3**

- `Code de la consommation L. 616-2`: 1 citing articles
- `Code de la santé publique L. 1111-24`: 32 citing articles
