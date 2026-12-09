# Note technique de contrôle statique — Projet de loi n° 192 (2026-2027, Sénat)

**Objet** : Détection automatisée d'une anomalie rédactionnelle (`L1`) et cartographie d'impacts inter-codes (`L3`) par analyse statique Datalog sur le Projet de loi DDADUE *PJL 26-192*  
**Corpus de référence** : DILA LEGI Open Data figé à `T0 = 2026-11-08` (**77** textes consolidés, **165 470** articles en vigueur ou à abrogation différée, **1 050 212** liens XML structurés)  
**Source analysée** : [`pjl26-192.html`](https://www.senat.fr/leg/pjl26-192.html) (déposé le `2026-11-25`, SHA-256 : `047430c609611da4e895c8ad7a3d6af071219661b5ffd9fd7827590ec84b66c5`)  
**Outillage reproductible** : `Codes-FR` (`https://github.com/lulgabc/codes-fr`, moteur Soufflé Datalog 2.5, temps d'analyse : **0,5052 s**)

---

## 1. Synthèse exécutive

L'exécution complète de l'analyseur statique législatif sur les **52 articles** du projet de loi n° 192 dénombre **426** clauses opérationnelles, dont **29** modifications affectant un article entier (`8` abrogations, `13` insertions, `8` remplacements ; les `397` autres clauses relevant de modifications ponctuelles d'alinéas, de renumérotations ou de textes non codifiés).

Deux constatations concrètes méritent l'attention rédactionnelle :

1. **Anomalie syntaxique d'ancrage (`L1 ANCHOR_NOT_FOUND`)** : à l'**Article 34, II, 3°** (*Code de l'environnement*), une virgule parasite s'est glissée dans le numéro d'article de référence (`L. 624-,6` au lieu de `L. 624-6`).
2. **Onde de choc inter-codes d'une abrogation (`L3 LOGICAL_ARTICLE_ALIAS`)** : l'abrogation de l'article **`L. 1111-24` du Code de la santé publique** (prévue à l'**Article 28, I, 2°**) affecte **32 articles actifs répartis dans 4 codes distincts**, créant **29 nouvelles dettes hiérarchiques** (articles réglementaires `R.` et `D.` continuant à citer un article législatif abrogé) ; au total sur les 52 articles du texte, **34 articles actifs répartis sur 6 codes** deviennent des citations brisées.

---

## 2. Anomalie rédactionnelle détectée (Niveau L1)

- **Localisation dans le projet de loi** : Article 34, II, 3° (*Code de l'environnement*) — Opération `INS-297`
- **Extrait textuel verbatim (`pjl26-192_slice.txt`, ligne 212)** :
  > `3° Après l’article L. 624-,6 est inséré un article L. 624-7 ainsi rédigé :`
- **Diagnostic automatique** :
  - L'ancre `L. 624-,6` est introuvable dans l'index canonique LEGI à `T0` (`ANCHOR_NOT_FOUND`).
  - L'identifiant normalisé attendu correspond à l'article **`L. 624-6`** du *Code de l'environnement* ([`LEGIARTI000037201782`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000037201782)).
- **Correction suggérée** :
  > `3° Après l’article L. 624-6, est inséré un article L. 624-7 ainsi rédigé :`

*(Note : les autres ancrages voisins de l'Article 34 II — `L. 614-4` et `L. 635-5` — sont valides et actifs.)*

---

## 3. Analyse d'impact complet des abrogations (Niveau L3, 34 articles impactés)

L'intérêt méthodologique de l'analyse par alias logique (`LOGICAL_ARTICLE_ALIAS`) est de résoudre les anciens identifiants `LEGIARTI` historiques pointés par `xml_links` vers l'article consolidé actuellement abrogé par le projet de loi.

### Répartition par article abrogé et par code citeur

| Article abrogé par le PJL | Dispositif PJL | Articles citeurs impactés | Codes touchés |
| --- | --- | ---: | --- |
| *Code de la santé publique* `L. 1111-24` ([`LEGIARTI000051288322`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000051288322)) | Art. 28 I 2° (`REP-206`) | **32** | Santé publique (25), Sécurité sociale (5), Action sociale (1), Travail (1) |
| *Code de la consommation* `L. 616-2` ([`LEGIARTI000032224760`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000032224760)) | Art. 10 (`REP-088`) | **1** | Consommation (`L. 651-2`) |
| *Code des douanes* `L. 222-2` ([`LEGIARTI000053805373`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000053805373)) | Art. 17 (`REP-135`) | **1** | Douanes (`L. 542-1`) |

> **Point de vigilance réglementaire :** Parmi les **32** articles citant `L. 1111-24` du *Code de la santé publique*, seuls **3** articles législatifs (`L. 4624-8-2` Code du travail, `L. 1111-13-1` et `L. 1470-4` CSP) — ainsi que `L. 542-1` du Code des douanes — apparaissent déjà dans des clauses modificatives du projet de loi. En revanche, **29 articles réglementaires (`R.` et `D.`)** et **`L. 651-2` du Code de la consommation** ne sont pas coordonnés et généreront des renvois vers des dispositions abrogées dès l'entrée en vigueur du texte.

### Inventaire exhaustif des 34 articles impactés

| Op ID | Disposition abrogée | Code citeur | Article citeur | Identifiant LEGI | Mode de résolution | Dette hiérarchique (`R`/`D` $\to$ `L`) | Mentionné ailleurs dans le PJL |
| --- | --- | --- | --- | --- | --- | --- | --- |
| REP-088 | `Code de la consommation L. 616-2` | Code de la consommation | [`L. 651-2`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000034129993) | `LEGIARTI000034129993` | LOGICAL_ARTICLE_ALIAS | Non | Non |
| REP-135 | `Code des douanes L. 222-2` | Code des douanes | [`L. 542-1`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000053807079) | `LEGIARTI000053807079` | DIRECT_LEGI_ID | Non | Oui |
| REP-206 | `Code de la santé publique L. 1111-24` | Code du travail | [`L. 4624-8-2`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000043890473) | `LEGIARTI000043890473` | LOGICAL_ARTICLE_ALIAS | Non | Oui |
| REP-206 | `Code de la santé publique L. 1111-24` | Code de la santé publique | [`D. 1111-16-3`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000045687326) | `LEGIARTI000045687326` | LOGICAL_ARTICLE_ALIAS | **Oui** | Non |
| REP-206 | `Code de la santé publique L. 1111-24` | Code de la santé publique | [`D. 1413-58`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000054358088) | `LEGIARTI000054358088` | LOGICAL_ARTICLE_ALIAS | **Oui** | Non |
| REP-206 | `Code de la santé publique L. 1111-24` | Code de la santé publique | [`D. 4022-24`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000053218831) | `LEGIARTI000053218831` | LOGICAL_ARTICLE_ALIAS | **Oui** | Non |
| REP-206 | `Code de la santé publique L. 1111-24` | Code de la santé publique | [`D. 4311-52-2`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000037182749) | `LEGIARTI000037182749` | LOGICAL_ARTICLE_ALIAS | **Oui** | Non |
| REP-206 | `Code de la santé publique L. 1111-24` | Code de la santé publique | [`D. 4323-1-3`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000037182807) | `LEGIARTI000037182807` | LOGICAL_ARTICLE_ALIAS | **Oui** | Non |
| REP-206 | `Code de la santé publique L. 1111-24` | Code de la santé publique | [`L. 1111-13-1`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000054137800) | `LEGIARTI000054137800` | LOGICAL_ARTICLE_ALIAS | Non | Oui |
| REP-206 | `Code de la santé publique L. 1111-24` | Code de la santé publique | [`L. 1470-4`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000043497485) | `LEGIARTI000043497485` | LOGICAL_ARTICLE_ALIAS | Non | Oui |
| REP-206 | `Code de la santé publique L. 1111-24` | Code de la santé publique | [`R. 1111-10`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000036830430) | `LEGIARTI000036830430` | LOGICAL_ARTICLE_ALIAS | **Oui** | Non |
| REP-206 | `Code de la santé publique L. 1111-24` | Code de la santé publique | [`R. 1111-26`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000043926361) | `LEGIARTI000043926361` | LOGICAL_ARTICLE_ALIAS | **Oui** | Non |
| REP-206 | `Code de la santé publique L. 1111-24` | Code de la santé publique | [`R. 1340-6`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000050747028) | `LEGIARTI000050747028` | LOGICAL_ARTICLE_ALIAS | **Oui** | Non |
| REP-206 | `Code de la santé publique L. 1111-24` | Code de la santé publique | [`R. 1470-1`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000048712679) | `LEGIARTI000048712679` | LOGICAL_ARTICLE_ALIAS | **Oui** | Non |
| REP-206 | `Code de la santé publique L. 1111-24` | Code de la santé publique | [`R. 1470-10`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000048712701) | `LEGIARTI000048712701` | LOGICAL_ARTICLE_ALIAS | **Oui** | Non |
| REP-206 | `Code de la santé publique L. 1111-24` | Code de la santé publique | [`R. 1470-12`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000053615034) | `LEGIARTI000053615034` | LOGICAL_ARTICLE_ALIAS | **Oui** | Non |
| REP-206 | `Code de la santé publique L. 1111-24` | Code de la santé publique | [`R. 1470-13`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000053615036) | `LEGIARTI000053615036` | LOGICAL_ARTICLE_ALIAS | **Oui** | Non |
| REP-206 | `Code de la santé publique L. 1111-24` | Code de la santé publique | [`R. 1470-14`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000053615038) | `LEGIARTI000053615038` | LOGICAL_ARTICLE_ALIAS | **Oui** | Non |
| REP-206 | `Code de la santé publique L. 1111-24` | Code de la santé publique | [`R. 1470-15`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000053615040) | `LEGIARTI000053615040` | LOGICAL_ARTICLE_ALIAS | **Oui** | Non |
| REP-206 | `Code de la santé publique L. 1111-24` | Code de la santé publique | [`R. 1470-16`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000053615042) | `LEGIARTI000053615042` | LOGICAL_ARTICLE_ALIAS | **Oui** | Non |
| REP-206 | `Code de la santé publique L. 1111-24` | Code de la santé publique | [`R. 1470-2`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000048712681) | `LEGIARTI000048712681` | LOGICAL_ARTICLE_ALIAS | **Oui** | Non |
| REP-206 | `Code de la santé publique L. 1111-24` | Code de la santé publique | [`R. 1470-6`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000048712689) | `LEGIARTI000048712689` | LOGICAL_ARTICLE_ALIAS | **Oui** | Non |
| REP-206 | `Code de la santé publique L. 1111-24` | Code de la santé publique | [`R. 1470-7`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000048712693) | `LEGIARTI000048712693` | LOGICAL_ARTICLE_ALIAS | **Oui** | Non |
| REP-206 | `Code de la santé publique L. 1111-24` | Code de la santé publique | [`R. 1470-8`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000048712695) | `LEGIARTI000048712695` | LOGICAL_ARTICLE_ALIAS | **Oui** | Non |
| REP-206 | `Code de la santé publique L. 1111-24` | Code de la santé publique | [`R. 1470-9`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000048712697) | `LEGIARTI000048712697` | LOGICAL_ARTICLE_ALIAS | **Oui** | Non |
| REP-206 | `Code de la santé publique L. 1111-24` | Code de la santé publique | [`R. 4022-22`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000053209987) | `LEGIARTI000053209987` | LOGICAL_ARTICLE_ALIAS | **Oui** | Non |
| REP-206 | `Code de la santé publique L. 1111-24` | Code de la santé publique | [`R. 4022-26`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000053209993) | `LEGIARTI000053209993` | LOGICAL_ARTICLE_ALIAS | **Oui** | Non |
| REP-206 | `Code de la santé publique L. 1111-24` | Code de la santé publique | [`R. 6211-4`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000031980333) | `LEGIARTI000031980333` | LOGICAL_ARTICLE_ALIAS | **Oui** | Non |
| REP-206 | `Code de la santé publique L. 1111-24` | Code de la sécurité sociale. | [`D. 178-1`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000045395989) | `LEGIARTI000045395989` | LOGICAL_ARTICLE_ALIAS | **Oui** | Non |
| REP-206 | `Code de la santé publique L. 1111-24` | Code de la sécurité sociale. | [`R. 161-53-2`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000046842094) | `LEGIARTI000046842094` | LOGICAL_ARTICLE_ALIAS | **Oui** | Non |
| REP-206 | `Code de la santé publique L. 1111-24` | Code de la sécurité sociale. | [`R. 162-112`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000047382388) | `LEGIARTI000047382388` | LOGICAL_ARTICLE_ALIAS | **Oui** | Non |
| REP-206 | `Code de la santé publique L. 1111-24` | Code de la sécurité sociale. | [`R. 162-115`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000047382398) | `LEGIARTI000047382398` | LOGICAL_ARTICLE_ALIAS | **Oui** | Non |
| REP-206 | `Code de la santé publique L. 1111-24` | Code de la sécurité sociale. | [`R. 165-4`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000051350274) | `LEGIARTI000051350274` | LOGICAL_ARTICLE_ALIAS | **Oui** | Non |
| REP-206 | `Code de la santé publique L. 1111-24` | Code de l'action sociale et des familles | [`R. 247-12`](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000053017834) | `LEGIARTI000053017834` | LOGICAL_ARTICLE_ALIAS | **Oui** | Non |

---

## 4. Reproductibilité

```sh
cd fr-law-linker
uv run python -m bills.cli \
  --html bills/raw/pjl26-192.html \
  --bill-id SENAT-PJL-26-192-FULL52 \
  --all-articles \
  --out-dir results/bills/full52
```

- L'analyse `L3` repose sur les liens XML structurés de la base LEGI DILA arrêtée au `2026-11-08` ; les renvois purement textuels sans balise XML ou issus de décrets publiés postérieurement à `T0` ne sont pas inclus dans ce décompte.
