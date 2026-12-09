# Issue Draft — `SocialGouv/code-du-travail-numerique`

- **Target Repository**: `https://github.com/SocialGouv/code-du-travail-numerique` (`packages/code-du-travail-modeles`)
- **Tested Version**: `@socialgouv/modeles-social@4.257.0` (`gitHead: 192e9e7b5c88e1a68214ff0dfabbcdfb0565b895`)
- **Recommended Title**: `[modèles] Indemnité de licenciement (L. 1226-14) : double arrondi causant des écarts de +/- 1 centime en cas d'inaptitude professionnelle`

---

## Description (Français)

Bonjour à l'équipe du Code du travail numérique,

Dans le cadre d'une vérification différentielle formelle de la législation du travail française (**15 000 vecteurs de test aléatoires et aux bornes** comparant `@socialgouv/modeles-social` à deux implémentations en arithmétique rationnelle exacte en Lean 4 et SWI-Prolog CLP(Q)), nous avons identifié un léger artefact d'arrondi dans les règles Publicodes de l'indemnité légale de licenciement pour **inaptitude d'origine professionnelle (Art. L. 1226-14)**.

### 1. Cause racine dans le modèle Publicodes (`modeles-indemnite-licenciement.json`)

Actuellement, la règle de base `"contrat salarié . indemnité de licenciement . résultat légal"` applique l'arrondi final à 2 décimales **avant** d'être remplacée et doublée par `"résultat légal si inaptitude suite à un accident ou maladie professionnelle"` :

```yaml
contrat salarié . indemnité de licenciement . résultat légal:
  variations:
    # ...
  unité: €
  arrondi: 2 décimales   # <-- Arrondi appliqué avant le facteur * 2 de L. 1226-14

contrat salarié . indemnité de licenciement . résultat légal si inaptitude suite à un accident ou maladie professionnelle:
  applicable si: inaptitude suite à un accident ou maladie professionnelle
  remplace: résultat légal
  valeur:
    produit:
      assiette: résultat légal
      facteur: 2
```

En conséquence, Publicodes calcule :
$$\mathrm{round}_{2}(\text{indemnité simple}) \times 2$$
au lieu du double exact prévu par l'article L. 1226-14 (`est égale au double de l'indemnité prévue par l'article L. 1234-9`) puis arrondi une seule fois :
$$\mathrm{round}_{2}(2 \times \text{indemnité simple})$$

### 2. Exemples concrets et fréquence observée

Sur **2 697 cas d'inaptitude éligibles** issus d'un banc de 5 000 vecteurs (`seed=20261209`), **775 cas (28,7 %)** présentent un écart systématique de **± 1 centime** (`406` à `-1 ct` et `369` à `+1 ct`, dont `766` dus au seul pré-arrondi et `9` combinés à un demi-centime IEEE-754) :

| Scénario (CDI, 3 000,00 €/mois) | Calcul légal exact (`L. 1226-14` + `R. 1234-2`) | Valeur exacte | `@socialgouv/modeles-social` (`4.257.0`) | Écart |
| --- | --- | ---: | ---: | ---: |
| **121 mois** d'ancienneté (inaptitude) | $2 \times 3000 \times (\frac{120}{48} + \frac{1}{36}) = \frac{45\,500}{3}$ € | **15 166,67 €** | `2 × round(7583.333...)` = **15 166,66 €** | **−1 ct** |
| **122 mois** d'ancienneté (inaptitude) | $2 \times 3000 \times (\frac{120}{48} + \frac{2}{36}) = \frac{46\,000}{3}$ € | **15 333,33 €** | `2 × round(7666.666...)` = **15 333,34 €** | **+1 ct** |

*(Remarque secondaire observée sur l'indemnité ordinaire `L. 1234-9` : sur 10 000 vecteurs, 23 cas tombant exactement sur un demi-centime `...5` — ex. salaire de réf. `9 577,725 €` pour 16 mois soit `3 192,575 €` — basculent à `-1 ct` (`3 192,57 €`) en raison de la représentation IEEE-754 en flottants JavaScript.)*

### 3. Reproduction minimale (Node.js)

```sh
node docs/outreach/repro_socialgouv_rounding.mjs
```

```js
import pkg from "@socialgouv/modeles-social";
const { IndemniteLicenciementPublicodes, indemniteLicenciementModeles } = pkg;

const pub = new IndemniteLicenciementPublicodes(indemniteLicenciementModeles);
const makeSalaires = (mensuel) =>
  ["novembre 2026","octobre 2026","septembre 2026","août 2026","juillet 2026","juin 2026",
   "mai 2026","avril 2026","mars 2026","février 2026","janvier 2026","décembre 2025"]
  .map((month) => ({ month, value: mensuel }));

for (const mois of [121, 122]) {
  const res = pub.calculate({
    typeContratTravail: "cdi",
    licenciementFauteGrave: "non",
    "contrat salarié . indemnité de licenciement . inaptitude suite à un accident ou maladie professionnelle": "oui",
    "contrat salarié . indemnité de licenciement . ancienneté requise en année": String(mois / 12),
    "contrat salarié . indemnité de licenciement . ancienneté en année": String(mois / 12),
    salaryPeriods: JSON.stringify(makeSalaires(3000)),
    licenciement: "oui",
  });
  console.log(mois, "mois ->", res.result.value, "EUR");
}
// Attendu légal : 121 mois -> 15166.67 EUR, 122 mois -> 15333.33 EUR
// Observé (4.257.0) : 121 mois -> 15166.66 EUR, 122 mois -> 15333.34 EUR
```

### 4. Piste de correction suggérée

Séparer le calcul brut non arrondi (`résultat légal brut`, sans `arrondi`) de la règle d'affichage arrondie une seule fois en fin de chaîne :

```yaml
contrat salarié . indemnité de licenciement . résultat légal brut:
  variations:
    # règles actuelles sans `arrondi: 2 décimales`

contrat salarié . indemnité de licenciement . résultat légal:
  valeur: résultat légal brut
  unité: €
  arrondi: 2 décimales

contrat salarié . indemnité de licenciement . résultat légal si inaptitude suite à un accident ou maladie professionnelle:
  applicable si: inaptitude suite à un accident ou maladie professionnelle
  remplace: résultat légal
  valeur:
    produit:
      assiette: résultat légal brut
      facteur: 2
  unité: €
  arrondi: 2 décimales
```

*(Note : la validation porte uniquement sur la formule légale `L. 1234-9` / `L. 1226-14` / `R. 1234-1..4` ; aucun écart d'éligibilité ni d'ordre de grandeur supérieur à 1 centime n'a été constaté sur les 15 000 vecteurs testés — zéro bug métier structurel.)*

---

## English Technical Summary

During a 15,000-vector 3-way differential verification comparing `@socialgouv/modeles-social@4.257.0` against exact-rational Lean 4 (`QRat`) and SWI-Prolog (`CLP(Q)`) formalizations of *Code du travail* `L. 1234-9`, `R. 1234-1..4`, and `L. 1226-14`, we observed **zero eligibility or structural model bugs**, and pinpointed a **±1 euro-cent pre-rounding artifact** on **775 / 2,697 (28.7%)** occupational-inaptitude vectors (`L. 1226-14`). Because `"résultat légal"` carries `"arrondi": "2 décimales"` before `"résultat légal si inaptitude..."` doubles it (`facteur: 2`), values like `121m @ 3,000 EUR/mo` yield `15,166.66 EUR` (`2 * 7,583.33`) instead of `15,166.67 EUR`, and `122m` yields `15,333.34 EUR` instead of `15,333.33 EUR`. Introducing an unrounded intermediate rule fixes all 766 pure pre-rounding cases.
