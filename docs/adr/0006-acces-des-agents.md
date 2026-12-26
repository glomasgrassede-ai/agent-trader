# ADR 0006 — Accès des agents par MCP

- **Statut** : accepté
- **Date** : 2026-12-26
- **Contexte** : phase 05

## Problème

Un agent doit pouvoir explorer et tester seul, sans contourner les règles qui rendent ses
résultats crédibles. Une règle écrite dans une consigne peut être oubliée ; une règle dans
l'outil, non.

## Décision

- **Serveur MCP en stdio**, lancé par l'agent avec `trader mcp`, sur le SDK Python officiel.
  Aucun port réseau.
- Le serveur traduit et met en forme. `lab.py` décide et calcule, comme pour la CLI.
- **12 outils au plus** (10 aujourd'hui), descriptions en anglais.
- **Pas de test sans hypothèse.** L'agent écrit d'abord ce qu'il croit, le résultat attendu, sa
  confiance et ce qui lui donnerait tort. Rien de cela n'est modifiable.
- **Pas de conclusion « supported » sans un nouveau run** dont le verdict est celui attendu.
  Une configuration déjà au journal avant l'hypothèse est marquée `known_before` et ne compte
  pas comme preuve.
- **La période fait partie de l'essai** (précise l'ADR 0004) : choisir ses dates est aussi une
  façon de chercher la chance.
- **Le coffre est hors de portée** : aucun outil ne l'ouvre ni ne renvoie ses prix ou son
  résultat. La commande `trader vault open` exige un terminal interactif et une saisie.
- **Ni la graine ni les coûts ne sont réglables** par l'agent : il ne peut pas chercher un
  tirage favorable ou baisser les frais.
- Méthode de travail dans une seule Skill : `.claude/skills/agent-trader/SKILL.md`.

## Alternatives

- **CLI seule** : l'agent aurait aussi un terminal, donc accès aux fichiers de données.
- **Serveur MCP écrit à la main** : moins de dépendances, mais le protocole évolue encore.
- **Serveur HTTP local** : un port exposé aux autres programmes, sans bénéfice ici.

## Limites connues

- Un agent qui possède aussi un terminal peut lire les fichiers `.npz` ou chercher des prix sur
  Internet. La Skill et `CLAUDE.md` l'interdisent, rien ne l'empêche techniquement.
- La confiance annoncée est enregistrée mais pas encore évaluée (phase 08).
- Les chiffres écrits dans une conclusion ne sont pas encore vérifiés (phase 07).
