# ADR 0007 — Corriger la chance selon le nombre d'essais

- **Statut** : accepté
- **Date** : 2026-12-26
- **Contexte** : phase 06 ; complète l'ADR 0004

## Problème

Sur Bitcoin de 2017 à 2025, le meilleur de 100 tirages `random` transforme 10 $ en 761 $, contre
203 $ pour « acheter et garder ». Un compteur d'essais avertit, mais ne tranche pas.

## Décision

- Chaque comparaison donne `p_value` : la probabilité d'une avance au moins aussi forte sans
  avantage réel. Elle vient du même bootstrap par blocs que la fourchette, avec une loi de
  Student pour rester prudent sur les cas rares.
- `luck_check` la corrige du nombre total d'essais du labo : `1 − (1 − p)^essais`. La limite est
  10 %.
- Un agent ne peut conclure « supported » pour un avantage attendu que si un nouveau run passe
  cette limite.
- `check_robustness` critique un run : périodes, réglages voisins, coûts doublés et triplés,
  krachs, risque sur un an. Ses alertes sont calculées, pas rédigées par l'agent.
- Les **réglages voisins sont seulement résumés** (minimum, médiane, maximum). Les détailler
  offrirait des essais non comptés ; les compter découragerait la vérification.

## Vérification

300 expériences, 20 stratégies sans avantage chacune, en gardant toujours la meilleure :

| Règle | Fausses découvertes |
|---|---|
| Sans correction | 88 % |
| Avec correction | 12 % (10 % attendus) |

## Alternatives

- **Deflated Sharpe Ratio** : reconnu, mais juge le Sharpe et non l'avance sur la référence.
- **Contrôle du taux de fausses découvertes** : plus permissif, adapté à un tri de nombreuses
  idées, pas à une décision unique.

## Conséquences

- La correction suppose des essais indépendants. Des réglages proches se ressemblent : elle est
  alors trop sévère, ce qui est le bon côté de l'erreur.
- Plus le journal grandit, plus il est difficile de confirmer une idée. C'est voulu.
- Un vrai petit avantage peut être rejeté faute de données.
