# Phase 04 — Évaluation honnête

> **Objectif** : dire si une stratégie apporte quelque chose, et le dire avec prudence.

**Références** : ADR 0004. **Dépend de** : 03. **Débloque** : 05.

## Livrables

- [x] `metrics.py` : rendement, pire baisse, volatilité, Sharpe, coûts, fourchette P10/P50/P90.
- [x] `journal.py` : runs, compteur d'essais, coffre.
- [x] `lab.py` et `cli.py` : cas d'usage et commande `trader`.

## Contrats

1. Chaque run contient ses entrées complètes, son résultat, sa référence et sa comparaison.
2. Relancer le même calcul donne le même `run_id` et n'ajoute pas d'essai.
3. Un backtest qui touche au coffre est refusé (code `4`) et n'est pas inscrit.
4. De nouvelles données ne déplacent pas le coffre et ne changent pas les runs passés.
5. Une ouverture qui échoue laisse le coffre fermé ; une ouverture réussie est définitive.

## Critères d'acceptation

- [x] Un avantage constant connu est retrouvé exactement.
- [x] Sur 200 marchés sans avantage réel, « au-dessus » et « en dessous » restent rares
      (entre 4 % et 20 % chacun, pour 10 % attendus).
- [x] Résultats réels sur Bitcoin et Ethereum (ci-dessous).

## Résultats réels du 2026-12-26

Du 2017-08-17 au 2025-12-26, 10 $ au départ, paramètres par défaut, graine 42, moteur `0.1.0`.

| Marché | Stratégie | Final | Acheter et garder | Ordres | Coûts | Avance annuelle P50 (P10 à P90) | Run |
|---|---|---|---|---|---|---|---|
| BTC 1 j | `sma_cross` | 121 $ | 203 $ | 32 | 2,32 $ | −6,0 % (−24,1 à +16,3) | `1d3ce980f201` |
| BTC 1 j | `breakout` | 165 $ | 203 $ | 38 | 5,00 $ | −2,5 % (−21,8 à +22,6) | `730cbd2ed7ea` |
| BTC 1 j | `random` | 204 $ | 203 $ | 142 | 13,78 $ | +0,2 % (−22,2 à +29,5) | `3ffee268d05c` |
| BTC 1 h | `sma_cross` | 164 $ | 202 $ | 962 | 117,87 $ | −2,8 % (−19,5 à +18,3) | `bd385a38df6a` |
| BTC 1 h | `breakout` | 8 $ | 202 $ | 954 | 11,43 $ | −31,8 % (−46,0 à −13,0) | `237ef8d5cef7` |
| ETH 1 j | `sma_cross` | 157 $ | 96 $ | 30 | 2,65 $ | +5,4 % (−20,6 à +40,7) | `4ec8e8321471` |
| ETH 1 j | `breakout` | 192 $ | 96 $ | 40 | 3,76 $ | +7,7 % (−20,0 à +48,0) | `06bac8dda7c2` |

**Lecture**

- Aucune stratégie ne bat « acheter et garder » de façon concluante. Une seule est clairement
  moins bonne : `breakout` en 1 h.
- Le témoin aléatoire fait aussi bien que la référence sur Bitcoin : un capital final élevé ne
  prouve rien.
- Sur Ethereum, les deux stratégies finissent plus haut, mais la fourchette contient zéro.
- Bitcoin a été multiplié par 20 sur la période : rien ne dit que cela se reproduira.

## Écarts

- La fourchette n'est pas corrigée du nombre d'essais (prévu en phase 06).
- Le coffre commence le 2025-12-26. Les modèles récents connaissent une partie de cette
  période : voir les limites de l'ADR 0004.
- Le coffre n'a pas été ouvert sur les données réelles ; son ouverture n'est testée qu'avec
  des données fictives.
