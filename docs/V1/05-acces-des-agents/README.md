# Phase 05 — Accès des agents

> **Objectif** : un agent mène seul un cycle hypothèse, test, conclusion, sans pouvoir ouvrir
> le coffre.

**Références** : ADR 0006. **Dépend de** : 04. **Débloque** : 06, 08.

## Périmètre

**Inclus** : serveur MCP local, journal des hypothèses, Skill, configuration pour Claude Code.
**Exclu** : serveur distant, actualités, code écrit par un agent, indicateurs (phase 06).

## Livrables

- [x] `mcp_server.py` et commande `trader mcp`.
- [x] Hypothèses et conclusions dans le journal ; commande `trader hypotheses`.
- [x] Skill [`SKILL.md`](../../../.claude/skills/agent-trader/SKILL.md) et `.mcp.json`.
- [x] Lecture du code des projets cités dans l'[audit](../01-audit-et-decisions/audit.md).

## Catalogue

| Outil | Rôle | Écrit |
|---|---|---|
| `lab_status` | Marchés, début du coffre, nombre d'essais | non |
| `sync_data` | Télécharge ou complète les bougies | données |
| `list_strategies` | Stratégies et bornes | non |
| `get_candles` | Bougies avant le coffre, 200 au plus | non |
| `propose_hypothesis` | Enregistre une idée avant tout test | journal |
| `run_backtest` | Teste pour une hypothèse ouverte | journal |
| `conclude_hypothesis` | Clôt définitivement une hypothèse | journal |
| `list_hypotheses`, `list_runs`, `get_run` | Relit le passé | non |

## Contrats

1. Une hypothèse ne se modifie pas ; conclue, elle n'accepte plus de test.
2. Un test refusé ne laisse aucune trace au journal.
3. Une configuration déjà connue avant l'hypothèse ne peut pas la confirmer.
4. Chaque réponse de test porte `run_id`, graine, version du moteur et nombre d'essais.
5. Les rendements sont des fractions, arrondies à six chiffres significatifs.
6. Une erreur du labo est rendue à l'agent en clair ; une panne inattendue reste masquée.

## Critères d'acceptation

- [x] Aucun outil n'ouvre le coffre ni ne renvoie ses données, même après son ouverture.
- [x] L'agent ne peut régler ni la graine ni les coûts.
- [x] Le serveur répond dans un vrai processus, en stdio.
- [x] Un cycle complet est réussi avec Claude Code (jalon B).

## Essai réel du 2026-12-26

Une session Claude Code 2.1.358, sans terminal, limitée aux outils du labo, sur une copie du
journal. Question : « Est-ce que suivre la tendance marche mieux que garder du Bitcoin ? »

- Cycle complet en 62 s : lecture du journal, hypothèse, 6 tests, conclusion.
- Réponse : « Rien ne le montre dans ces tests », avec fourchettes, `run_id`, témoin aléatoire,
  arguments contre et limites. Le coffre est resté fermé.

| Faille révélée | Correction |
|---|---|
| Deux tests sur d'autres périodes n'ont pas augmenté le compteur | La période compte dans l'essai |
| Hypothèse « confirmée » par des runs déjà lus dans le journal | `known_before`, refusé comme preuve |

Ces corrections sont testées, mais l'essai avec Claude Code n'a pas été refait depuis.

## Écarts

- `vault open --confirm` est remplacé par une saisie au clavier : un agent aurait pu ajouter
  l'option lui-même.
- Le SDK MCP ajoute une trentaine de dépendances. Le moteur, lui, n'utilise toujours que numpy.
