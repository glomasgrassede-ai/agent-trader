# Documentation V1 — Le labo

Ce dossier contient la spécification de la V1 et son découpage : donner à un agent IA de quoi
travailler comme un analyste, avec des chiffres vérifiables et de l'argent fictif.

| Document | Rôle |
|---|---|
| [`V1-LABO.md`](V1-LABO.md) | Spécification produit (intentions). |
| [`PLAN-IMPLEMENTATION-V1.md`](PLAN-IMPLEMENTATION-V1.md) | **Document maître** : constats, 9 phases, dépendances, jalons, risques. |
| `01-…` à `09-…` | Une phase = un dossier = un `README.md` (livrables, contrats, critères d'acceptation, écarts). |

Décisions : [ADR 0001](../adr/0001-moteur-calcule-agent-raisonne.md) (moteur),
[ADR 0002](../adr/0002-decision-cloture-execution-ouverture.md) (pas de vue sur le futur),
[ADR 0003](../adr/0003-couts-et-regles-ordre.md) (coûts),
[ADR 0004](../adr/0004-juger-sans-se-mentir.md) (évaluation),
[ADR 0005](../adr/0005-donnees-de-marche.md) (données),
[ADR 0006](../adr/0006-acces-des-agents.md) (agents),
[ADR 0007](../adr/0007-corriger-la-chance.md) (chance),
[ADR 0008](../adr/0008-marches-anonymes.md) (marchés anonymes),
[ADR 0009](../adr/0009-etat-actuel-sans-ouvrir-le-coffre.md) (état actuel),
[ADR 0010](../adr/0010-rapport-par-references.md) (rapport),
[ADR 0011](../adr/0011-paper-trading-rejouable.md) (compte fictif),
[ADR 0012](../adr/0012-interface-locale.md) (interface),
[ADR 0013](../adr/0013-defis-en-direct.md) (défis) et
[ADR 0014](../adr/0014-carnet-de-lecons.md) (leçons) et
[ADR 0015](../adr/0015-agent-avec-carnet.md) (deuxième agent) et
[ADR 0016](../adr/0016-les-deux-agents-par-opencode.md) (OpenCode pour les deux agents).

## Par où commencer

1. Lire le plan maître.
2. Lire la phase à réaliser et celles dont elle dépend.
3. Consigner tout écart dans la phase, et dans un ADR s'il est durable.

## État d'avancement

| Phase | Statut | Livrables |
|---|---|---|
| [01 — Audit et décisions](01-audit-et-decisions/README.md) | **terminée** (2026-12-26) | [`audit.md`](01-audit-et-decisions/audit.md), ADR 0001–0005 |
| [02 — Données de marché](02-donnees-de-marche/README.md) | **terminée** (2026-12-26) | `trader data`, Binance et Kraken |
| [03 — Moteur de backtest](03-moteur-de-backtest/README.md) | **terminée** (2026-12-26) | `engine.py`, 5 stratégies |
| [04 — Évaluation honnête](04-evaluation-honnete/README.md) | **terminée** (2026-12-26), jalon A atteint | Comparaison, journal, coffre |
| [05 — Accès des agents](05-acces-des-agents/README.md) | **terminée** (2026-12-26), jalon B atteint avec Claude Code | Serveur MCP de 10 outils, hypothèses, Skill |
| [06 — Outils d'analyse](06-outils-d-analyse/README.md) | **terminée** (2026-12-26) | État du marché, correction de la chance, critique d'un run, marchés anonymes, CI |
| [07 — Analyste et rapport](07-analyste-et-rapport/README.md) | **livrée** (2026-12-26), jalon C à valider par l'utilisateur | État actuel, rapport vérifié, contradicteur, [guide](../GUIDE-UTILISATEUR.md) |
| [08 — Paper trading](08-paper-trading/README.md) | **outil livré** (2026-12-26), jalon D : 8 semaines à courir | Compte fictif en direct, prévisions jugées, lanceur hebdomadaire, interface `trader ui`, défis en direct |
| [09 — Bilan et passage au réel](09-bilan-et-passage-au-reel/README.md) | à faire | Décision de l'utilisateur |
| [10 — Apprentissage](10-apprentissage/README.md) | **terminée** (2027-01-01) | Bilans, leçons tirées au sort et jugées, écran « Leçons », deuxième agent `learner` avec carnet |

## Règle d'or

En cas de contradiction, **le plan maître et les phases priment sur la spec**, et
[`CLAUDE.md`](../../CLAUDE.md) prime sur tout.
