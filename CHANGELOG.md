# Journal des modifications

Le format suit librement [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/) et le
versionnage sémantique.

## [0.1.0] — 2026-12-26

### Ajouté

- **Données de marché, phase 02** : bougies Binance au comptant sans clé, synchro qui reprend
  après une coupure, contrôles de qualité, comparaison à Kraken.
- **Moteur de backtest, phase 03** : décision à la clôture, exécution à l'ouverture suivante,
  frais, spread, slippage, ordre minimum. Stratégies `cash`, `buy_hold`, `sma_cross`,
  `breakout` et `random`.
- **Évaluation honnête, phase 04** : comparaison à « acheter et garder » avec P10/P50/P90,
  journal des essais, coffre à ouverture unique.
- Commande `trader`, en texte ou en JSON.
