# Agent Trader

Laboratoire local où un agent IA peut analyser un marché, tester des stratégies et
apprendre de ses résultats, **avec de l'argent fictif**. Le moteur calcule, l'agent
raisonne : aucun chiffre ne vient d'un modèle de langage.

> **Statut** : version `0.1.0`, étape 1 terminée (données, moteur, évaluation). L'accès
> des agents par MCP, l'analyse et le paper trading ne sont pas encore construits. Suivi :
> [`docs/V1/README.md`](docs/V1/README.md).

Ceci n'est pas un conseil en investissement. Un bon résultat passé ne garantit rien.

## Ce que fait le labo aujourd'hui

- **Données réelles sans clé API** : bougies Binance au comptant (1 h, 4 h, 1 jour),
  contrôlées, avec comparaison possible à Kraken.
- **Backtest sans vue sur le futur** : une décision prise à la clôture d'une bougie est
  exécutée à l'ouverture de la suivante, avec frais, spread, slippage et ordre minimum.
- **Comparaison systématique** à « acheter et garder », avec une fourchette P10/P50/P90.
- **Journal des essais** : le labo compte les configurations testées.
- **Coffre** : les 365 derniers jours connus au départ sont cachés et ne servent qu'une fois.
- **Reproductible** : mêmes entrées, mêmes chiffres, même identifiant de run.

## Démarrage

Il faut Python 3.11 ou plus et [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run trader data sync BTCUSDT
uv run trader strategies
uv run trader backtest BTCUSDT --strategy sma_cross --set fast=20 --set slow=100
```

| Commande | Rôle |
|---|---|
| `trader data sync BTCUSDT --interval 1h` | Télécharge ou complète les bougies ; reprend après une coupure |
| `trader data show BTCUSDT` | Période, trous, règles d'ordre, empreinte |
| `trader data check BTCUSDT` | Compare les clôtures quotidiennes à Kraken |
| `trader strategies` | Stratégies disponibles et paramètres |
| `trader backtest …` | Teste une stratégie hors du coffre |
| `trader runs list`, `trader runs show <id>` | Journal des essais |
| `trader vault status` | État du coffre |
| `trader vault open … --confirm` | Ouvre le coffre, **une seule fois** |

La sortie est du texte dans un terminal et du JSON sinon (`--json` pour le forcer).
Codes de sortie : `0` succès, `2` usage, `3` données, `4` refus du labo, `5` autre erreur.

Les données sont dans `~/.local/share/agent-trader` ; `AGENT_TRADER_HOME` change ce dossier.

## Lire un résultat

Bitcoin, bougies d'un jour, du 2017-08-17 au 2025-12-26, 10 $ au départ, coûts compris :

| Stratégie | Capital final | Pire baisse | Avance annuelle P50 (P10 à P90) |
|---|---|---|---|
| Acheter et garder | 203 $ | −83 % | référence |
| `sma_cross` | 121 $ | −70 % | −6,0 % (−24,1 % à +16,3 %) |
| `breakout` | 165 $ | −59 % | −2,5 % (−21,8 % à +22,6 %) |
| `random` (au hasard) | 204 $ | −45 % | +0,2 % (−22,2 % à +29,5 %) |

Le témoin **au hasard** termine premier. Un bon capital final ne prouve donc rien. La
fourchette le dit : aucun écart n'est concluant.

- **Avance annuelle** : écart avec « acheter et garder ». Si P10 est négatif et P90 positif,
  les données ne permettent pas de conclure.
- **Configurations essayées** : plus il y en a, plus un bon résultat peut venir du hasard.
- **Ordres refusés** : montant sous le minimum de la plateforme (5 $). Avec 10 $, une
  position tombée sous 5 $ ne peut plus être vendue.

## Développement

```bash
uv run ruff check . && uv run ruff format --check .
uv run pytest
uv run python scripts/bench.py
```

Règles du dépôt : [`CLAUDE.md`](CLAUDE.md). Décisions : [`docs/adr`](docs/adr).
Changements : [`CHANGELOG.md`](CHANGELOG.md).
