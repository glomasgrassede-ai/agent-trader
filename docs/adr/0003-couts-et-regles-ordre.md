# ADR 0003 — Coûts et règles d'ordre

- **Statut** : accepté
- **Date** : 2026-12-26
- **Contexte** : phase 03

## Problème

Avec 10 $, les frais et l'ordre minimum changent le résultat. Un backtest sans coûts favorise
les stratégies qui échangent beaucoup.

## Décision

| Élément | Valeur par défaut | Origine |
|---|---|---|
| Frais par ordre | 0,10 % | Tarif standard supposé, à vérifier sur le compte réel |
| Demi-spread | 0,01 % | Hypothèse |
| Slippage | 0,02 % | Hypothèse, pour de petits montants |
| Pas de quantité, montant minimum | lus sur Binance | `exchangeInfo` |

- Les coûts sont payés à chaque ordre et affichés séparément du rendement.
- Un ordre sous le montant minimum est **refusé et compté**, à l'achat comme à la vente.
- Les frais sont payés dans la devise de cotation.
- Au comptant seulement : ni levier, ni vente à découvert, ni intérêts sur les liquidités.

## Conséquences

- Les règles d'ordre actuelles sont appliquées à tout l'historique ; elles ont pu être
  différentes dans le passé.
- Le slippage fixe est trop optimiste pour un gros capital ou un marché peu liquide.
- La position finale est valorisée à la clôture, sans coût de sortie, pour la stratégie comme
  pour la référence.
