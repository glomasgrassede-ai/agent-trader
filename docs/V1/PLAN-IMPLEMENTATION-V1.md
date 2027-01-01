# Plan d'implémentation V1

> Document maître. Il transforme [`V1-LABO.md`](V1-LABO.md) en **10 phases livrables**. Les
> phases 01 à 04 forment l'étape 1, validée par l'utilisateur le 2026-12-26.

## 1. Constats et conséquences

Détail et sources dans l'[audit](01-audit-et-decisions/audit.md).

| # | Constat | Conséquence | Phase |
|---|---|---|---|
| R1 | Un LLM connaît une partie des prix passés. | Paper trading obligatoire avant toute conclusion ; séries anonymisées. | 06, 08 |
| R2 | Avec assez d'essais, une stratégie paraît bonne par hasard. | Journal, coffre, correction du nombre d'essais. | 04, 06 |
| R3 | Avec 10 $, l'ordre minimum de 5 $ et les frais comptent. | Règles de la plateforme dans le moteur. | 03 |
| R4 | Des serveurs MCP de trading existent déjà. | Se distinguer par la fiabilité, pas par le nombre d'outils. | 05 |
| R5 | Un catalogue d'outils trop long coûte du contexte. | 12 outils au plus. | 05 |

## 2. Phases

| # | Phase | Objectif | Dépend de |
|---|---|---|---|
| 01 | [Audit et décisions](01-audit-et-decisions/README.md) | Figer les règles du labo | — |
| 02 | [Données de marché](02-donnees-de-marche/README.md) | Historique fiable et contrôlé | 01 |
| 03 | [Moteur de backtest](03-moteur-de-backtest/README.md) | Simuler des ordres sans voir le futur | 02 |
| 04 | [Évaluation honnête](04-evaluation-honnete/README.md) | Comparer, compter les essais, garder un coffre | 03 |
| 05 | [Accès des agents](05-acces-des-agents/README.md) | MCP et Skill sur le même cœur que la CLI | 04 |
| 06 | [Outils d'analyse](06-outils-d-analyse/README.md) | Régime, risque, robustesse, stress tests | 05 |
| 07 | [Analyste et rapport](07-analyste-et-rapport/README.md) | Rapport d'aide à la décision | 06 |
| 08 | [Paper trading](08-paper-trading/README.md) | Décisions en direct, argent fictif | 05, 06 |
| 09 | [Bilan et passage au réel](09-bilan-et-passage-au-reel/README.md) | Conclure, puis décider | 07, 08 |
| 10 | [Apprentissage](10-apprentissage/README.md) | Retenir ce qui aide, vérifié par le moteur ; ajoutée le 2026-12-27 | 08 |

```
01 ─▶ 02 ─▶ 03 ─▶ 04 ─▶ 05 ─▶ 06 ─┬─▶ 07 ─┐
                                  └─▶ 08 ─┴─▶ 09
                                       └─▶ 10
```

- **Jalon A** (fin 04) : une stratégie est testée sur des données réelles, coûts compris, et
  comparée à « acheter et garder » avec une fourchette. **Atteint le 2026-12-26.**
- **Jalon B** (fin 05) : un agent mène seul un cycle hypothèse, test, conclusion, sans pouvoir
  ouvrir le coffre. **Atteint le 2026-12-26.**
- **Jalon C** (fin 07) : l'utilisateur comprend un rapport sans aide et peut expliquer les
  arguments contre.
- **Jalon D** (fin 08) : plusieurs semaines de décisions en direct, toutes journalisées avant
  de connaître la suite.

## 3. Conventions

- **Version du moteur** : augmentée à chaque changement d'un chiffre existant.
- **Un seul cœur** : la CLI et le serveur MCP appellent `lab.py`, sans calcul propre.
- **Tests** : calculs vérifiés à la main, invariants comptables, futur modifié, refus. Aucun
  test n'utilise Internet.
- **Performance** : plafonds dans [`docs/perf/baseline.md`](../perf/baseline.md) ; une
  régression de plus de 20 % se justifie.

## 4. Ordre de sacrifice

1. Marchés synthétiques (phase 06).
2. Mise en forme avancée du rapport (phase 07).

**Jamais coupés** : absence de vue sur le futur, coûts, journal, coffre, paper trading avant
tout argent réel.

## 5. Risques

| Risque | Mitigation | Phase |
|---|---|---|
| Résultat brillant dû au hasard | Compteur d'essais, fourchette, coffre, témoin `random` | 04, 06 |
| L'agent « prédit » un passé qu'il connaît | Séries anonymisées, paper trading | 06, 08 |
| Un agent ouvre le coffre | Aucun outil MCP pour cela, confirmation dans la CLI | 04, 05 |
| Texte externe qui détourne l'agent | Actualités traitées comme des données ; hors V1 pour l'instant | 05 |
| L'utilisateur prend le rapport pour une certitude | Arguments contre et fourchettes obligatoires | 07 |
| Perte d'argent réel | Rien de réel en V1 ; plafonds et arrêt d'urgence avant toute suite | 09 |

## 6. Definition of Done d'une phase

- [ ] Critères d'acceptation cochés, tests et lint verts.
- [ ] Mesures réelles et écarts notés dans la phase.
- [ ] Tableau d'avancement, `CHANGELOG.md` et `README.md` à jour.
- [ ] ADR pour chaque décision durable.
