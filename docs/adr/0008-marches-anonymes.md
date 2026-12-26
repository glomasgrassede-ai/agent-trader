# ADR 0008 — Marchés anonymes

- **Statut** : accepté
- **Date** : 2026-12-26
- **Contexte** : phase 06 ; répond à une limite de l'ADR 0004

## Problème

Un modèle de langage se souvient que le Bitcoin a chuté en 2022. Sur des données passées, il peut
sembler prédire ce qu'il a seulement lu.

## Décision

- `trader blind create` tire au hasard un marché et une fenêtre de 2 à 4 ans hors du coffre, puis
  l'enregistre sous un nom neutre : `BLIND01`, `BLIND02`…
- Sont cachés : le nom, les dates (ramenées à l'an 2000), le niveau de prix (100 au départ), le
  niveau de volume, le pas de quantité.
- Sont conservés : les variations exactes et les jours de la semaine.
- La correspondance reste dans le journal local. **Aucun outil d'agent ne la donne** ;
  l'utilisateur la lit avec `trader blind reveal`.
- L'agent emploie les mêmes outils que sur un vrai marché.

## Alternatives

- **Marchés synthétiques** : rien à reconnaître, mais des mouvements moins réalistes. Coupés de la
  phase 06, selon l'ordre de sacrifice du plan.
- **Modifier légèrement les variations** : meilleure protection, mais ce ne serait plus un marché
  réel.

## Limites connues

- Peu de marchés sont synchronisés : l'agent peut deviner qu'il s'agit de Bitcoin ou d'Ethereum.
- Comparer les variations à celles d'un vrai marché du labo permettrait de retrouver la source.
  La Skill l'interdit, rien ne l'empêche.
- Un agent avec un terminal peut lire le journal (limite de l'ADR 0006).
