[English](README.md) | [中文](README.zh-CN.md) | **Français**

# Codes-FR : Analyse statique et vérification formelle du droit français codifié

[![Codes-FR Verification CI](https://github.com/lulgabc/codes-fr/actions/workflows/ci.yml/badge.svg)](https://github.com/lulgabc/codes-fr/actions/workflows/ci.yml)
![Lean 4.35.0](https://img.shields.io/badge/Lean-4.35.0-blue)
![License MIT](https://img.shields.io/badge/License-MIT-green)

**Codes-FR** est une suite logicielle déterministe et sans hypothèse implicite (*zero-trust*) dédiée à l'analyse de l'intégralité du corpus français codifié en vigueur (**données ouvertes DILA LEGI**, figées à **`T0 = 2026-11-08`** : `77` textes en vigueur, `165 470` articles actifs, `1 050 212` liens XML), couplée à des preuves mathématiques en **Lean 4.35.0**, une modélisation logique en **SWI-Prolog** et des tests différentiels sur **15 000 vecteurs** face à l'oracle **Publicodes (`@socialgouv/modeles-social`)**.

> [!NOTE]
> Chaque résultat affiché mentionne explicitement son niveau épistémique (`KERNEL_VERIFIED_LEAN4`, `DETERMINISTIC_DATALOG`, `DIFFERENTIAL_ORACLE`, `AUTOMATED_SILVER` ou `not_yet_automated`), afin de ne jamais confondre heuristiques et preuves vérifiées par noyau. Ce dépôt constitue un outil de recherche et d'ingénierie, et non un conseil juridique.

---

## 1. Composition et architecture du projet

Plutôt que de traiter la loi comme un simple corpus de recherche RAG ou sur un fragment isolé, **Codes-FR** s'articule en quatre couches reliées de bout en bout, de l'archive officielle de la DILA jusqu'aux interfaces Web et MCP :

```mermaid
flowchart LR
  LEGI["Archive DILA LEGI T0 2026-11-08 (77 textes / 165 470 articles actifs)"] --> DB["Instantané DuckDB (snapshot.duckdb)"]
  DB --> WSA["1. Workspace A : fr-law-linker (Souffle Datalog + F1/F2 + CI législative)"]
  DB --> CORPUS["2. Corpus Lean 4 complet : fr-law-corpus (77 fragments + Cite + Bill + Mutation)"]
  DB --> WSB["3. Workspace B : fr-law-semantics (Prolog + Lean 4 QRat + Publicodes)"]
  WSA --> CAT["Catalogues et audit (build_catalogs.py + audit_all.sh)"]
  CORPUS --> CAT
  WSB --> CAT
  CAT --> UI["4a. Tableau de bord Web & API REST locale (dashboard/)"]
  CAT --> MCP["4b. Serveur MCP stdio sans dépendance (mcp_server.py)"]
```

### Détail des composants

| Couche / Répertoire | Rôle dans le projet | Moteurs et technologies | Périmètre vérifié et résultats clés |
| --- | --- | --- | --- |
| **1. [`fr-law-linker/`](fr-law-linker/README.md)** *(Workspace A — ETL, Datalog et CI législative)* | Ingère l'archive DILA LEGI (1,26 Go) dans un instantané normalisé SQLite/DuckDB à `T0` ; exécute l'audit structurel sur tous les codes ; extrait les renvois textuels non balisés (`F1`/`F2`) ; contrôle les projets de loi en cours (*Sénat PJL 26-192*). | DuckDB, SQLite, **Soufflé Datalog**, Python 3.12 (`uv`), audit argent automatisé (`AUTOMATED_SILVER`) | Audite `77` textes et `1 050 212` liens XML en `1,047 s` ; analyse `426` alinéas du PJL 26-192 (`L1`/`L2`/`L3`) en `~0,5 s`. |
| **2. [`fr-law-corpus/`](fr-law-corpus/README.md)** *(Bibliothèque Lean 4 importable des 77 textes)* | Compile les `77` textes en vigueur (`76` codes + Constitution de 1958) en `77` modules Lean 4.35 (`FrLawCorpus.Gen.C01..C77_*`, `< 3 Mo` chacun, générés par [`generate_corpus.py`](fr-law-linker/lean_gen/generate_corpus.py)) ; vérifie les renvois, définitions légales, citations verbatim, simulations de lois et mutations. | **Lean 4.35.0** (sans Mathlib), arbres équilibrés $O(\log N)$ `NatTree`, encodage entier Base-256 GMP (`EncodedText`), `by decide` / `by decide +kernel` | Parité binaire **100,00%** avec Soufflé (`45 013` références pendantes, `4 287` cibles abrogées, `1 185` externes manquants, `132` fuites de définitions) ; `10` preuves `Says` ; `41` mutants / `0` survivant. |
| **3. [`fr-law-semantics/`](fr-law-semantics/README.md)** *(Workspace B — Sémantique exécutable et théorèmes universels)* | Formalise deux sous-ensembles du *Code du travail* — indemnité légale de licenciement (`L. 1234-9` / `R. 1234-1..4`) et inaptitude professionnelle & préavis (`L. 1226-14` / `L. 1234-1` / `L. 1234-5`) — ancrés au caractère près sur les textes officiels, exécutés sur trois moteurs indépendants. | **SWI-Prolog** (`s(CASP)` + `CLP(Q)`), **Lean 4** (`QRat` rationnel exact + `DefaultLogic`), **Node.js** (`@socialgouv/modeles-social` Publicodes) | **`14 / 14`** théorèmes universels (`[propext, Quot.sound]`) ; **`15 000 / 15 000`** cas identiques entre Prolog et Lean 4 ; **`0 MODEL_BUG`** face à Publicodes. |
| **4a. [`dashboard/`](dashboard/) et [GitHub Pages](https://lulgabc.github.io/codes-fr/)** *(Interface Web, Atlas 3D Three.js et API REST)* | Agrège les sorties vérifiées ([`build_data.py`](dashboard/build_data.py) → [`data.json`](dashboard/static/data.json)), expose l'atlas 3D ([`atlas3d.js`](dashboard/static/atlas3d.js)) et l'API HTTP ([`server.py`](dashboard/server.py)), et génère via [`build_pages.py`](scripts/build_pages.py) un site autonome déployable sur **GitHub Pages**. | Serveur HTTP Python (`127.0.0.1:8765`), **Three.js r187** embarqué (galaxie des 77 codes et surfaces mathématiques des théorèmes), calculateur exact BigInt statique | Endpoints `GET /api/codes`, `/api/search`, `/api/taxonomy`, `/api/theorems`, `/api/article/:id`, `POST /api/lint-bill`, évaluateurs et onglet **3D Atlas**. |
| **4b. [`mcp_server.py`](mcp_server.py) et [`MCP.md`](MCP.md)** *(Serveur MCP stdio natif pour IA)* | Expose aux agents IA (Claude Code, Cursor, VS Code, Codex) la consultation des codes et articles, la taxonomie en 5 familles, le catalogue unifié des preuves, le linter de propositions de loi et l'évaluateur à 3 moteurs. | JSON-RPC 2.0 en Python standard (DuckDB en lecture seule si présent, sinon repli JSON) | **`8` outils en lecture seule** et **`2` ressources JSON** (`codes-fr://taxonomy`, `codes-fr://theorems`), chaque réponse incluant `_meta_scope`. |
| **5. [`scripts/`](scripts/) et [`docs/`](docs/WHITEPAPER.md)** *(Audit zéro-confiance et publications)* | Construit les catalogues JSON unifiés ([`build_catalogs.py`](scripts/build_catalogs.py)), contrôle l'absence de `sorry`/`native_decide`/axiomes personnalisés sur les `91` fichiers Lean ([`audit_all.sh`](scripts/audit_all.sh)), et publie le livre blanc ainsi que le mémo destiné au Sénat. | Bash, Python 3.12, Lean 4 `#print axioms`, LaTeX ([`whitepaper.tex`](docs/whitepaper.tex)) | Audite l'ensemble des `91` fichiers Lean et `35` théorèmes indexés ; documente le PJL 26-192 ([`memo_senat_pjl26_192_fr.md`](docs/outreach/memo_senat_pjl26_192_fr.md)). |

---

## 2. Garanties formelles Lean 4 (`fr-law-corpus/` & `fr-law-semantics/`)

- **Parité structurelle des 77 textes (`FrLawCorpus.lean`)** : vérifie l'intégralité des `165 470` articles actifs et `220 355` liens de citation par `by decide` dans le noyau Lean 4, sans Mathlib, à l'identique de Soufflé.
- **Anti-dérive par citations verbatim en Base-256 GMP ([`Cite.lean`](fr-law-corpus/FrLawCorpus/Cite.lean))** : encode les textes UTF-8 en entiers petit-boutistes (`EncodedText`) afin que `hasBytesAt` réduise la vérification textuelle à `(code / 256^bytePos) % 256^len` en `0,36 s`, certifiant `10` ancrages `Says` (dont les articles `1`, `34` et `89` de la **Constitution de 1958**) ainsi que leur entrée en vigueur à `T0` (`20261108`).
- **Linter de propositions de loi & clauses d'intangibilité ([`Bill.lean`](fr-law-corpus/FrLawCorpus/Bill.lean))** : modélise `abrogate` / `create` / `retargetRef` et prouve dans le noyau que l'abrogation d'articles déclenche le recensement des références entrantes brisées ainsi qu'une alerte constitutionnelle sur l'**article 1er** et l'**article 89 al. 5** (*forme républicaine du Gouvernement*).
- **Suite de tests par mutation à zéro survivant ([`Mutation.lean`](fr-law-corpus/FrLawCorpus/Tests/Mutation.lean))** : injecte **41 mutations contrôlées** sur les recherches `NatTree`, les identifiants inter-codes, les portées de définitions et l'ensemble des `10` citations `Cite` (`typoFirstByte` et `shiftBytePos`), prouvant **0 mutant survivant**.

---

## 3. Résultats vérifiés et taxonomie en 5 familles

### Bilan des vérifications par espace de travail

| Composant | Niveau épistémique | Résultat principal vérifié |
| --- | --- | --- |
| **Audit Datalog global** (`fr-law-linker/`) | `DETERMINISTIC_DATALOG` | **77** textes (`76` codes + Constitution), **165 470** articles actifs à `T0`, **1 050 212** liens XML audités en **1,047 s** : **45 013** `internal_dangling`, **4 287** `abrogated_targets`, **1 074** `hierarchy_debt`, **1 185** `external_missing`, **75** composantes fortement connexes (`174` articles), **49 693** lignes `fault_blame`. |
| **Extraction texte brut et liens externes** (`A3`) | `AUTOMATED_SILVER` | **251 764** extractions F1 (dont **132 495** non balisées en XML) ; **1 185** liens externes F2. Audit automatisé à 3 passes (`seed=20261212`, `human_expert_verified: false`) : **F1 = 80/80 (100,00 %)**, **F2 = 55/60 (91,67 %)** (`UNCLASSIFIED` `4/9` signalée comme classe fragile). |
| **CI législative (`PJL 26-192`)** (`A4`) | `DETERMINISTIC_DATALOG` | Analyse complète des 52 articles (**426** clauses, **29** opérations globales, `~0,5 s` Soufflé) : détecte l'erreur matérielle **`L. 624-,6`** à l'`Art. 34 II. 3°` (`ANCHOR_NOT_FOUND`) ainsi que **34** articles impactés sur **6** codes (dont `32` sur 4 codes pour l'abrogation de `CSP L. 1111-24`). |
| **Bibliothèque Lean 4 complète** (`fr-law-corpus/`) | `KERNEL_VERIFIED_LEAN4` | **77** modules compilés (`0 sorryAx` / `0 native_decide`), parité exacte avec Soufflé (`45 013`, `4 287`, `1 185`), plus `132` fuites de définitions légales sur `376` termes définis, `10` preuves verbatim `Says` et `41 / 41` mutants rejetés. |
| **Tests différentiels à 3 moteurs** (`fr-law-semantics/`) | `DIFFERENTIAL_ORACLE` | **15 000 / 15 000 (100,00 %)** d'égalité exacte SWI-Prolog `CLP(Q)` == Lean 4 `QRat` (`INTERNAL_DRIFT = 0`) ; **`0 MODEL_BUG`** face à `@socialgouv/modeles-social` (`23` écarts IEEE-754 d'un demi-centime sur Slice 1 et `775` écarts de pré-arrondi avant doublement sur Slice 2 documentés dans [`audit/diff_audit.md`](fr-law-semantics/audit/diff_audit.md)). |
| **Preuves universelles et catalogue unifié** | `KERNEL_VERIFIED_LEAN4` | **14** théorèmes sémantiques (`[propext, Quot.sound]`, dont la non-régression des ordonnances Macron de 2017 et la dominance `L. 1226-14` ≥ 2x) et **21** théorèmes de corpus recensés dans [`theorems_catalog.json`](fr-law-corpus/results/theorems_catalog.json) (`35` au total), vérifiés par [`scripts/audit_all.sh`](scripts/audit_all.sh). |

### Taxonomie unifiée en 5 familles (alignée sur Lexifina — `52 567` entrées dans [`fault_taxonomy.json`](fr-law-corpus/results/fault_taxonomy.json))

| Famille | Nombre | Niveau de preuve | Détail |
| --- | ---: | --- | --- |
| **`reference`** (Références) | `46 330` | `kernel_proved` | `45 013` références internes pendantes + `1 185` liens externes absents de LEGI + `132` références de définitions hors portée locale |
| **`outdated`** (Obsolescence) | `5 301` | `kernel_proved` / `datalog_mechanical` | `4 287` renvois vers des articles `ABROGE`/`PERIME` (prouvé en noyau) + `1 014` liens réglementaires (`R`/`D`/`A`) pointant vers des textes abrogés |
| **`logic`** (Cohérence / Logique) | `933` | `datalog_mechanical` / `differential_oracle` | `75` cycles de renvois (CFC) + `60` inversions hiérarchiques loi → décret/arrêté + `23` écarts IEEE-754 Slice 1 + `775` écarts de pré-arrondi Slice 2 (`766 + 9`) |
| **`numbering`** (Numérotation) | `3` | `datalog_mechanical` | `3` groupes de numéros canoniques en double actifs à `T0` |
| **`wording`** (Formulation / Coquilles) | `0` | `not_yet_automated` | **Limite explicite** : la détection systématique des coquilles orthographiques ou syntaxiques sur les `165 470` articles n'est pas encore automatisée |

---

## 4. Démarrage rapide et intégration IA / MCP

```sh
# 1. Vérifier les dépendances natives locales (Soufflé, SWI-Prolog, Lean 4.35, Node, DuckDB, Python 3.12)
make check-env

# 2. Exécuter l'ensemble des vérifications (Workspace A + B + corpus Lean 77 codes + audit + MCP + API Dashboard)
make verify-all

# 3. Lancer l'audit statique et de pureté des axiomes sur les 91 fichiers Lean
bash scripts/audit_all.sh       # vérification complète locale
bash scripts/audit_all.sh --ci  # sous-ensemble léger pour CI

# 4. Démarrer le tableau de bord Web et l'API REST (http://127.0.0.1:8765)
make dashboard
```

### Connecter un assistant IA via MCP ([`MCP.md`](MCP.md))

```sh
# Claude Code (serveur MCP stdio en lecture seule ; utilise DuckDB en local ou repli JSON automatique)
claude mcp add --transport stdio codes-fr -- python3 "/chemin/vers/codes-fr/mcp_server.py"
```

Les `8` outils MCP disponibles : `list_codes`, `search_articles`, `get_article`, `get_article_citations`, `get_fault_taxonomy`, `list_theorems`, `lint_bill_abrogations`, `eval_labor_law`.

---

## 5. Limites épistémiques et reproductibilité

- **Instantané figé** : tous les chiffres proviennent de l'archive officielle DILA [`Freemium_legi_global_20261108-140000.tar.gz`](fr-law-linker/data/raw/snapshot_meta.json) (`1 260 809 118` octets, SHA-256 `90c9dc4a0a362943eef055881f00a727ac5d5f08fb9b4ec472e9da6da572bda2`) arrêtée à `T0 = 2026-11-08`.
- **Fichiers volumineux exclus de Git** : les bases locales (`snapshot.duckdb`, `legi_raw.sqlite`), `fr-law-corpus/.lake/` ainsi que trois CSV volumineux (`f1_plaintext.csv` 92,7 Mo, `fault_blame.csv` 15,3 Mo, `internal_dangling.csv` 12,6 Mo) sont ignorés par [`.gitignore`](.gitignore) et régénérables localement. En CI sans base locale, [`corpus_api.py`](dashboard/corpus_api.py) bascule automatiquement sur `data_mode: "fallback_json"`.
- **Procédure complète de reproduction** : voir [`REPRODUCE.md`](REPRODUCE.md).

---

## 6. Carte du dépôt, citation et licence

- [`fr-law-linker/`](fr-law-linker/README.md) — Workspace A (ETL DILA LEGI, audit Soufflé, extracteurs F1/F2, CLI PJL 26-192, générateur Lean [`lean_gen/`](fr-law-linker/lean_gen/generate_corpus.py)).
- [`fr-law-corpus/`](fr-law-corpus/README.md) — Bibliothèque Lean 4.35 (`Basic.lean`, `Index.lean`, `Gen/C01..C77_*.lean`, [`Cite.lean`](fr-law-corpus/FrLawCorpus/Cite.lean), [`Bill.lean`](fr-law-corpus/FrLawCorpus/Bill.lean), [`Taxonomy.lean`](fr-law-corpus/FrLawCorpus/Taxonomy.lean), [`Mutation.lean`](fr-law-corpus/FrLawCorpus/Tests/Mutation.lean)).
- [`fr-law-semantics/`](fr-law-semantics/README.md) — Workspace B (ancrages textuels, modèles SWI-Prolog, modèles Lean 4 `QRat` et 14 théorèmes, tests différentiels sur 15 000 vecteurs).
- [`dashboard/`](dashboard/) — Pré-agrégateur ([`build_data.py`](dashboard/build_data.py)), module partagé ([`corpus_api.py`](dashboard/corpus_api.py)), serveur HTTP ([`server.py`](dashboard/server.py)), interface Web ([`static/`](dashboard/static/index.html)) et tests d'intégration ([`test_dashboard.py`](dashboard/test_dashboard.py)).
- [`mcp_server.py`](mcp_server.py), [`MCP.md`](MCP.md), [`tests/test_mcp_server.py`](tests/test_mcp_server.py) — Serveur MCP sans dépendance, guide de configuration et suite de tests stdio/repli.
- [`scripts/`](scripts/) — Générateur de catalogues unifiés ([`build_catalogs.py`](scripts/build_catalogs.py)) et script d'audit zéro-confiance ([`audit_all.sh`](scripts/audit_all.sh)).
- [`docs/WHITEPAPER.md`](docs/WHITEPAPER.md), [`docs/whitepaper.tex`](docs/whitepaper.tex), [`docs/outreach/memo_senat_pjl26_192_fr.md`](docs/outreach/memo_senat_pjl26_192_fr.md) — Article technique et note qualité adressée au Sénat sur le *PJL 26-192*.
- [`Makefile`](Makefile), [`REPRODUCE.md`](REPRODUCE.md), [`CITATION.cff`](CITATION.cff), [`CHANGELOG.md`](CHANGELOG.md), [`LICENSE`](LICENSE) (code sous licence MIT ; données DILA sous Licence Ouverte Etalab v2.0), [`.github/workflows/ci.yml`](.github/workflows/ci.yml).
