# Agent Trader

Laboratoire local où un agent IA peut analyser un marché, tester des stratégies et
apprendre de ses résultats, **avec de l'argent fictif**. Le moteur calcule, l'agent
raisonne : aucun chiffre ne vient d'un modèle de langage.

> **Statut** : version `0.10.0`. Tous les outils de la V1 sont construits. Restent 8 semaines
> de paper trading, puis le bilan. Suivi :
> [`docs/V1/README.md`](docs/V1/README.md).

Ceci n'est pas un conseil en investissement. Un bon résultat passé ne garantit rien.

## Ce que fait le labo aujourd'hui

- **Données réelles sans clé API** : bougies Binance au comptant (1 h, 4 h, 1 jour),
  contrôlées, avec comparaison possible à Kraken.
- **Backtest sans vue sur le futur** : une décision prise à la clôture d'une bougie est
  exécutée à l'ouverture de la suivante, avec frais, spread, slippage et ordre minimum.
- **Comparaison systématique** à « acheter et garder », avec une fourchette P10/P50/P90.
- **Journal des essais** : le labo compte les configurations testées.
- **Correction de la chance** : plus il y a d'essais, plus un résultat doit être fort pour compter.
- **Critique d'un run** : périodes, réglages voisins, coûts doublés, krachs, risque sur un an.
- **Marchés anonymes** : de vrais mouvements sans nom ni date, pour tester une IA qui connaît déjà
  l'histoire du Bitcoin.
- **Rapport d'aide à la décision** : scénarios, risques et arguments contre. L'agent ne peut pas y
  taper un chiffre : le moteur les écrit.
- **Paper trading** : l'agent décide en direct, avant de connaître la suite, et ses prévisions sont
  jugées 7 jours plus tard.
- **Deuxième agent avec carnet** : sur son propre compte fictif, il reçoit les leçons confirmées par
  le moteur (ADR 0015). Le premier agent reste le point de comparaison sans carnet. Les deux
  décisions hebdomadaires passent par OpenCode avec Qwen4 sur NVIDIA (ADR 0016).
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
| `trader ui` | Ouvre l'interface dans le navigateur |
| `trader sprint start --minutes 60 --goal 1` | Confie un défi court à Claude, en argent fictif |
| `trader data sync BTCUSDT --interval 1h` | Télécharge ou complète les bougies ; reprend après une coupure |
| `trader data show BTCUSDT` | Période, trous, règles d'ordre, empreinte |
| `trader data check BTCUSDT` | Compare les clôtures quotidiennes à Kraken |
| `trader strategies` | Stratégies disponibles et paramètres |
| `trader backtest …` | Teste une stratégie hors du coffre |
| `trader robustness <id>` | Critique un run |
| `trader analyze BTCUSDT` | Tendance, volatilité, baisse en cours ; aperçu grossier d'aujourd'hui |
| `trader report list`, `trader report show 1` | Rapports de l'analyste |
| `trader paper start BTCUSDT --capital 10` | Ouvre un compte fictif en direct (`--owner learner` pour le deuxième agent) |
| `trader paper status`, `trader paper stop` | Suit ou arrête ce compte (`--owner learner` pour le deuxième agent) |
| `trader blind create`, `trader blind reveal BLIND01` | Crée un marché anonyme, puis le dévoile |
| `trader runs list`, `trader runs show <id>` | Journal des essais |
| `trader vault status` | État du coffre |
| `trader hypotheses` | Hypothèses des agents et leurs conclusions |
| `trader vault open …` | Ouvre le coffre, **une seule fois**, après confirmation au clavier |

La sortie est du texte dans un terminal et du JSON sinon (`--json` pour le forcer).
Codes de sortie : `0` succès, `2` usage, `3` données, `4` refus du labo, `5` autre erreur.

Les données sont dans `~/.local/share/agent-trader` ; `AGENT_TRADER_HOME` change ce dossier.

## Interface

```bash
uv run trader ui
```

La page s'ouvre sur `http://127.0.0.1:8765`, visible seulement depuis cet ordinateur :

- **Compte fictif** : l'agent, l'agent avec carnet (quand son compte existe) et vous, face à
  « acheter et garder » et au hasard. Vous y prenez vos propres décisions, avec les mêmes règles que
  l'agent.
- **Défi** : une somme fictive, un objectif, une durée courte, et un modèle qui trade en direct sur les
  vrais prix. Chaque défi consomme votre compte Claude, dans la limite du budget choisi.
- **Leçons** : ce que l'agent a retenu de ses défis, avec la preuve du moteur. Vous pouvez en refuser.
- **L'agent au travail** : chacune de ses actions en direct, ses hypothèses et ses tests.
- **Marché** et **Rapports**.

`Ctrl+C` dans le terminal la ferme. Aucun ordre réel n'est possible.

## Connecter un agent

Le dépôt contient la configuration de Claude Code (`.mcp.json`) et une Skill. Ouvrez Claude Code
dans ce dossier, acceptez le serveur `agent-trader`, puis demandez par exemple :

> J'ai 10 dollars. Que penses-tu du Bitcoin en ce moment ? Fais-moi un rapport.

L'agent écrit son hypothèse, la teste, cherche ce qui lui donnerait tort, puis rend un rapport. Le
[guide utilisateur](docs/GUIDE-UTILISATEUR.md) explique comment le lire. Il ne peut ni ouvrir le coffre, ni changer
les coûts. Un autre client MCP peut lancer `uv run --no-sync trader mcp` depuis ce dossier.

Ce que l'agent lit est envoyé à son propre fournisseur d'IA.

## Décision chaque semaine

```bash
uv run trader paper start BTCUSDT   # compte fictif, une seule fois
scripts/paper-decision.sh           # une décision maintenant, OpenCode + Qwen4 sur NVIDIA
scripts/install-paper-timer.sh      # une décision chaque lundi à 18 h (Linux, systemd)
```

Le deuxième agent (`learner`, avec carnet) a son propre compte et son propre minuteur :

```bash
uv run trader paper start BTCUSDT --capital 10 --owner learner
scripts/paper-learner-decision.sh   # OpenCode + Qwen4 sur NVIDIA (coût nul)
scripts/install-learner-timer.sh    # une décision chaque lundi à 18 h 15 (Linux, systemd)
```

Les deux agents utilisent le même modèle NVIDIA `nvidia/qwen/qwen4-35b-a3b` via OpenCode
(ADR 0016) : un écart entre les comptes vient donc plus probablement du carnet. Le carnet reste
vide tant qu'aucune leçon n'est confirmée (douze défis).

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
- **Hasard** : probabilité d'un résultat aussi bon sans avantage réel, corrigée du nombre
  d'essais. Au-dessus de 0,10, le résultat ne compte pas. Le meilleur de 100 tirages au hasard
  finit à 761 $ sur ce même marché ; le labo le rejette.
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

## Licence

Logiciel libre sous licence [MIT](LICENSE), copyright 2027 glomasgrassede-ai et SAYI Gloire
`SnackeyesD`.
