# Audit de départ

> Fait le 2026-12-26 depuis la machine de l'utilisateur (Linux, 4 cœurs logiques, 8 Go).

## 1. Sources de données

| Source | Essai | Conclusion |
|---|---|---|
| Binance, `klines` et `exchangeInfo` | Réponse correcte, première bougie BTCUSDT le 2017-08-17 | Source principale |
| Binance, archives mensuelles | Accessibles, avec somme SHA-256 | Non retenues, voir ADR 0005 |
| Kraken, `OHLC` | Réponse correcte, 720 bougies au plus | Contrôle croisé |
| Coinbase | Seule l'heure du serveur a été testée | Réserve |
| Stooq | Renvoie un contrôle anti-robot | Écartée |

Règles BTCUSDT lues sur Binance : pas de quantité 0,00001 BTC, montant minimum 5 USDT.

## 2. Projets existants

Lecture rapide du code le 2026-12-26 (phase 05), sans les essayer. Open Paper Trading MCP :
résumé public seulement.

| Projet | Constat |
|---|---|
| [ai-trader](https://www.typingmind.com/mcp/whchien-ai-trader) | Backtests Backtrader, 4 outils MCP. Licence GPL : ne pas copier de code |
| [Jesse MCP](https://github.com/bkuri/jesse-mcp) | Environ 80 outils : validation glissante, Monte Carlo, test de significativité, trading réel |
| [Alpaca MCP](https://github.com/alpacahq/alpaca-mcp-server) | Courtier ; compte fictif par défaut, réel par une variable d'environnement |
| [Open Paper Trading MCP](https://glama.ai/mcp/servers/Open-Agent-Tools/open-paper-trading-mcp) | Paper trading pour agents |

Jesse MCP va déjà loin dans l'analyse de robustesse, et nous servira de comparaison en phase 06.
Une recherche par mots-clés dans ces trois dépôts n'a trouvé ni compteur d'essais, ni période
cachée à usage unique, ni hypothèse obligatoire avant un test. C'est la place de ce labo :
**moins d'outils, plus de garde-fous**.

## 3. Repris de See The Future

- Le moteur est la seule source de chiffres ; fourchettes et graine partout.
- « Non disponible » plutôt que `0`.
- Un seul cœur, deux portes : MCP et CLI, avec les mêmes codes de sortie `2`, `4` et `5`.
- L'organisation de la documentation : plan maître, phases, ADR, mesures, écarts.

Non repris : application de bureau, protocole IPC, paquets multiples. Le labo n'en a pas
besoin aujourd'hui.
