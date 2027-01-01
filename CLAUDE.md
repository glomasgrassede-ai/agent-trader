# CLAUDE.md — règles du dépôt

## Principes non négociables

- **Le moteur calcule, l'agent raisonne.** Aucun chiffre de marché, de performance ou de
  probabilité ne vient d'un LLM (ADR 0001).
- **Jamais de vue sur le futur.** Décision à la clôture de `t`, exécution à l'ouverture de
  `t + 1` (ADR 0002). Toute nouvelle stratégie entre dans `STRATEGIES`, donc dans le test
  `test_future_prices_never_change_the_past`.
- **Toujours les coûts** : frais, spread, slippage et ordre minimum (ADR 0003).
- **Toujours une référence et une fourchette** : « acheter et garder », P10/P50/P90. Une
  valeur impossible est « non disponible », jamais `0` (ADR 0004).
- **Le coffre ne s'ouvre qu'une fois**, sur décision explicite de l'utilisateur. Un agent
  ne l'ouvre jamais de lui-même et ne lit pas les données du coffre par un autre chemin.
- **Tout essai est inscrit au journal.** Ne pas effacer le journal pour remettre le compteur
  à zéro.
- **Un résultat qui ne passe pas `luck_check` n'est pas un avantage** (ADR 0007).
- **« Ne rien faire » est une réponse valable.** Ne pas présenter un résultat non concluant
  comme un gain.
- **Aucun ordre réel** dans la V1. Aucune clé de plateforme dans le dépôt, les logs ou le
  journal.

## Règles du moteur

- Dépendances de calcul : numpy seulement. `data/sources.py` est le seul module réseau.
- Toute part d'aléa a une graine explicite, présente dans le résultat.
- Un changement qui modifie un chiffre existant augmente `ENGINE_VERSION` et se note dans
  `CHANGELOG.md`.
- La position est un nombre entier de lots. Pas de levier, pas de vente à découvert.
- Un trou de cotation est signalé, jamais comblé.

## Règles des outils MCP

- 12 outils au plus. Aucun n'ouvre le coffre, ne renvoie ses prix ou son résultat, ni ne règle
  la graine ou les coûts (ADR 0006).
- Pas de test sans hypothèse enregistrée avant.
- Le rapport ne contient aucun chiffre tapé par l'agent, seulement des références (ADR 0010).
- L'état actuel reste grossier : ni prix, ni rendement, ni date du sommet (ADR 0009).
- Le compte fictif ne donne ni prix réel ni quantité, et une décision enregistrée est définitive
  (ADR 0011). L'agent n'ouvre ni n'arrête de compte.
- La source d'un marché `BLINDnn` n'est donnée par aucun outil (ADR 0008).
- Une nouvelle règle va dans `lab.py`, jamais seulement dans la Skill ou le serveur.

## Règles de l'interface

- `127.0.0.1` seulement, jeton sur toutes les routes `/api/`, aucun fichier distant (ADR 0012).
- Elle ne calcule pas de performance et n'agit que sur le compte de l'utilisateur.
- Un défi (ADR 0013) n'est jamais une preuve : ni compteur d'essais, ni rapport. Un seul à la fois,
  avec un budget d'IA confirmé par l'utilisateur. Son serveur n'a que 5 outils.
- Une leçon n'est jugée qu'une fois, par `learning.py`, sur des défis postérieurs tirés au sort
  (ADR 0014). Seul le compte `learner` reçoit les leçons confirmées ; le compte `agent` reste sans
  carnet (ADR 0015). Chaque agent reste sur son compte et ne voit pas l'autre.
- Tout texte passe par `h()` ou `textContent`, jamais `innerHTML`.

## Documentation

- Le plan maître est `docs/V1/PLAN-IMPLEMENTATION-V1.md` ; une phase = un dossier = un
  `README.md`.
- Contrat et critères d'acceptation avant le code. À la livraison : cases cochées, mesures
  réelles, **écarts assumés**, puis tableau d'avancement de `docs/V1/README.md`.
- Une décision durable = un ADR. Un ADR accepté ne se réécrit pas : un nouveau le remplace.
- Français simple ; identifiants de code en anglais.

## Commandes

```bash
uv sync
uv run ruff format . && uv run ruff check .
uv run pytest
uv run python scripts/bench.py
```

## Structure

- `src/agent_trader/model.py` : bougies, instrument, vue du marché.
- `src/agent_trader/data/` : sources publiques, stockage, qualité.
- `src/agent_trader/engine.py` : simulation des ordres.
- `src/agent_trader/strategies.py` : catalogue de stratégies.
- `src/agent_trader/metrics.py` : mesures et comparaison.
- `src/agent_trader/analysis.py` : état d'un marché.
- `src/agent_trader/robustness.py` : chance et critique d'un run.
- `src/agent_trader/report.py` : rapport, références et mise en forme.
- `src/agent_trader/paper.py` : compte fictif rejoué par le moteur, calibration.
- `src/agent_trader/blind.py` : marchés anonymes.
- `src/agent_trader/journal.py` : journal des essais et coffre.
- `src/agent_trader/lab.py` : cas d'usage, partagés par la CLI et le serveur MCP.
- `src/agent_trader/mcp_server.py` : outils des agents, sans calcul ni règle propre.
- `src/agent_trader/sprint.py` : défi court en direct, avec son propre serveur MCP.
- `src/agent_trader/learning.py` : carnet de leçons, tirage au sort et jugement.
- `src/agent_trader/webui.py`, `src/agent_trader/ui/` : interface locale.
- `src/agent_trader/cli.py` : commande `trader`.
- `.claude/skills/agent-trader/SKILL.md` : méthode de travail de l'agent.
- `docs/adr`, `docs/V1`, `docs/perf` : décisions, plan et mesures.
