# ADR 0001 — Le moteur calcule, l'agent raisonne

- **Statut** : accepté
- **Date** : 2026-12-26
- **Contexte** : phase 01

## Problème

Un modèle de langage peut produire un rendement ou une probabilité plausible mais faux. En
trading, un chiffre inventé coûte de l'argent.

## Décision

- Le moteur Python est la **seule source de chiffres**. L'agent choisit quoi tester et
  explique les résultats.
- Calcul en numpy `float64` ; position en nombre entier de lots.
- L'identifiant d'un run est dérivé de toutes ses entrées : version du moteur, empreinte des
  données, stratégie, paramètres, capital, coûts, règles d'ordre, période, graine. Mêmes
  entrées, même identifiant, mêmes chiffres.

## Alternatives

- **Framework existant** (Backtrader, Jesse…) : plus complet, mais les règles du coffre et du
  journal doivent être dans le cœur, pas autour. À réévaluer pour les ordres complexes.
- **Laisser l'agent écrire et lancer ses propres scripts** : aucune garantie contre la vue
  sur le futur, aucun compte des essais.
- **`Decimal`** : plus lent, sans intérêt pour une simulation dont le slippage est estimé.

## Conséquences

- Toute modification d'un chiffre existant augmente `ENGINE_VERSION`.
- Les stratégies de l'agent passent par le catalogue. L'exécution de code écrit par un agent
  exigera un bac à sable et un nouvel ADR.
