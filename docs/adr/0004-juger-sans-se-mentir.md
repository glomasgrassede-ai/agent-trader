# ADR 0004 — Juger sans se mentir : référence, journal, coffre

- **Statut** : accepté
- **Date** : 2026-12-26
- **Contexte** : phase 04

## Problème

Un agent peut tester cent stratégies en quelques minutes. La meilleure paraîtra bonne par
simple hasard. Sur Bitcoin de 2017 à 2025, le témoin `random` (graine 1) termine à 204 $
contre 203 $ pour « acheter et garder ».

## Décision

1. **Référence obligatoire** : chaque run est comparé à « acheter et garder », même capital,
   mêmes coûts, même période.
2. **Fourchette** : avance annuelle P10/P50/P90 par bootstrap circulaire de blocs de 30 jours,
   5 000 tirages, sur les écarts quotidiens. Moins de 180 jours : « non disponible ».
3. **Lecture prudente** : « au-dessus » seulement si P10 est positif, « en dessous » seulement
   si P90 est négatif, sinon « non concluant ».
4. **Journal** : chaque configuration différente (stratégie, paramètres, marché, intervalle)
   compte pour un essai ; le total accompagne chaque résultat.
5. **Coffre** : les 365 derniers jours connus à la première synchro sont interdits aux
   backtests. La date est **commune à tous les marchés**, car ils bougent ensemble, et ne
   change plus. Le coffre s'ouvre une fois, pour une seule stratégie.

## Limites connues

- **Un LLM peut connaître les prix du coffre.** Un modèle entraîné en 2026 a pu lire ce qui
  s'est passé pendant cette période. Le coffre protège du réglage excessif, pas de la mémoire
  du modèle. Seul le paper trading, sur des prix pas encore connus, y répond (phase 08).
- La fourchette d'un run n'est **pas corrigée** du nombre d'essais. La correction arrive en
  phase 06 ; d'ici là, le compteur sert d'avertissement.
- Le bootstrap suppose que l'avenir ressemble au passé. Il ne prévoit rien.
- Le coffre est une règle de l'outil, pas un chiffrement : les bougies sont sur le disque.

## Alternatives

- **Un coffre par marché** : ouvrir celui de Bitcoin renseignerait sur Ethereum.
- **Un coffre qui avance avec le temps** : des données déjà testées sembleraient neuves.
- **Afficher seulement le ratio de Sharpe** : aucune idée de l'incertitude.
