# Journal des modifications

Le format suit librement [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/) et le
versionnage sémantique.

## [0.11.2] — 2027-01-01

### Modifié

- Copyright MIT et auteurs du paquet : `glomasgrassede-ai` et SAYI Gloire (`SnackeyesD`).

## [0.11.1] — 2027-01-01

### Ajouté

- Licence MIT (`LICENSE`) et métadonnées de licence du paquet.

## [0.11.0] — 2027-01-01

### Modifié

- **Premier agent hebdomadaire (`agent`) lancé par OpenCode** avec le même modèle NVIDIA Qwen4
  que `learner` (ADR 0016). Claude Code est arrêté pour la décision hebdomadaire ; les rapports et
  défis courts restent disponibles. Les deux comptes ont maintenant le même modèle, ce qui
  clarifie la comparaison avec/sans carnet.

## [0.10.0] — 2027-01-01

### Ajouté

- **Deuxième agent, avec carnet** : compte fictif `learner` sur le même serveur MCP (ADR 0015).
  Seules les leçons confirmées par le moteur lui sont données ; le compte `agent` reste le
  comparaison sans carnet.
- `trader mcp --owner learner` et `--owner` sur `trader paper start`, `status` et `stop`.
- `scripts/paper-learner-decision.sh` : décision hebdomadaire par OpenCode et Qwen4 sur NVIDIA,
  outils limités aux six outils utiles.
- Troisième carte « L'agent avec carnet » dans l'interface, et ses bilans dans « Leçons ».

## [0.9.0] — 2026-12-27

### Ajouté

- **Carnet de leçons** : après un défi, l'agent fait son bilan et peut proposer une leçon. Le moteur
  la donne à un défi sur deux, au hasard, puis la confirme ou la rejette (ADR 0014).
- Écran « Leçons », commandes `trader lessons list` et `trader lessons refuse`.
- Le compte fictif relit sa dernière prévision échue avant de décider à nouveau.

### Corrigé

- Défi : plusieurs outils envoyés d'un coup sont refusés. L'agent restait aveugle plusieurs minutes.
- Défi : si Binance ne répond pas, l'agent le sait en quelques secondes au lieu de minutes.

## [0.8.0] — 2026-12-27

### Ajouté

- **Défi en direct** : `trader sprint start` ou l'écran « Défi » confie une somme fictive à Haiku,
  Sonnet ou Opus, avec un objectif et une durée de 5 à 120 minutes (ADR 0013).
- Raisons de l'agent montrées en direct, puis comparaison avec « acheter et garder » et 100 joueurs
  au hasard.

## [0.7.0] — 2026-12-27

### Ajouté

- **Interface locale** : `trader ui` montre les comptes fictifs, l'agent en direct, le marché et les
  rapports dans le navigateur (ADR 0012).
- Compte fictif de l'utilisateur, séparé de celui de l'agent, avec les mêmes règles.
- Journal des appels d'outils de l'agent.

## [0.6.0] — 2026-12-26

### Ajouté

- Le rapport montre la pire et la meilleure année réellement vécues, en dollars, juste après la
  réponse.

## [0.5.0] — 2026-12-26

### Ajouté

- **Paper trading, phase 08** : `trader paper start`, `status` et `stop`, outils MCP `paper_status`
  et `paper_decide` (ADR 0011).
- Calibration des prévisions et des hypothèses de l'agent.
- `scripts/paper-decision.sh` et `scripts/install-paper-timer.sh` : une décision par semaine.

### Modifié

- Le coffre dure exactement 365 jours. Il n'avait jamais été ouvert.
- Outils MCP : `lab_status` donne les stratégies ; `read_journal` remplace `get_runs` et
  `list_hypotheses`.

## [0.4.0] — 2026-12-26

### Ajouté

- **Analyste et rapport, phase 07** : outil MCP `write_report`, commandes `trader report list` et
  `trader report show`. Le moteur écrit les chiffres, l'agent les commente (ADR 0010).
- État actuel du marché, volontairement grossier, dans `trader analyze` et `analyze_market`
  (ADR 0009).
- Rôle de contradicteur dans la Skill, et [guide utilisateur](docs/GUIDE-UTILISATEUR.md).

### Modifié

- Outils MCP : `get_runs` remplace `list_runs` et `get_run`, pour rester à 12.

## [0.3.0] — 2026-12-26

### Ajouté

- **Outils d'analyse, phase 06** : `trader analyze`, `trader robustness`, et les outils MCP
  `analyze_market` et `check_robustness`.
- Correction de la chance selon le nombre d'essais, exigée pour confirmer un avantage (ADR 0007).
- Marchés anonymes : `trader blind create` et `reveal` (ADR 0008).
- Tests automatiques sur GitHub.

### Modifié

- Moteur `0.2.0` : les comparaisons donnent `p_value`. Aucun chiffre existant ne change.

## [0.2.0] — 2026-12-26

### Ajouté

- **Accès des agents, phase 05** : serveur MCP `trader mcp` (10 outils), Skill et configuration
  pour Claude Code (ADR 0006).
- Hypothèse obligatoire avant un test d'agent, conclusion unique, commande `trader hypotheses`.

### Modifié

- Changer de période compte comme un nouvel essai.
- Le coffre s'ouvre par une saisie au clavier ; l'option `--confirm` n'existe plus.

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
