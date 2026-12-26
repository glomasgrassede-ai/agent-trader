# Phase 06 — Outils d'analyse

> **Objectif** : donner à l'agent les outils d'un analyste, et de quoi douter de ses résultats.

**Références** : ADR 0007 et 0008. **Dépend de** : 05. **Débloque** : 07, 08.

## Périmètre

**Inclus** : état du marché, correction de la chance, critique d'un run, risque sur un an, marchés
anonymes, tests automatiques sur GitHub.
**Exclu** : marchés synthétiques, optimisation automatique de paramètres, corrélations.

## Livrables

- [x] `analysis.py` : tendance, volatilité, baisse en cours, et ce qui a suivi dans le passé.
- [x] `robustness.py` : `luck_check`, critique d'un run, alertes.
- [x] `blind.py` : marchés anonymes.
- [x] Outils MCP `analyze_market` et `check_robustness` (12 outils, la limite fixée).
- [x] Commandes `trader analyze`, `robustness`, `blind create`, `blind reveal`.
- [x] `.github/workflows/ci.yml` : lint et tests, Python 3.11 et 3.14.

## Définitions

| Terme | Calcul |
|---|---|
| Hausse | Prix et moyenne de 50 jours au-dessus de la moyenne de 200 jours |
| Baisse | Les deux en dessous. Sinon : indécise |
| Volatilité faible, normale, forte | Tiers de l'historique visible de ce marché |
| Ce qui a suivi | Rendement des 30 jours suivants, par tendance |
| Mois indépendants | Taille honnête de l'échantillon, les fenêtres se recouvrant |

## Alertes

| Code | Déclenchée si l'avance médiane est positive et que… |
|---|---|
| `may_be_luck` | la probabilité corrigée dépasse 10 % |
| `unstable_over_time` | la stratégie est en avance sur 2 périodes sur 4 au plus |
| `fragile_parameters` | des réglages décalés de 20 % perdent plus de la moitié de l'avance |
| `cost_sensitive` | l'avance disparaît quand les coûts doublent |

Si l'avance médiane est nulle ou négative : `no_advantage`, sans autre alerte.

## Critères d'acceptation

- [x] Le meilleur de 100 témoins `random` n'est pas déclaré bon, sur marché simulé et sur Bitcoin.
- [x] Un avantage réel et fort survit à la correction.
- [x] Une stratégie réglée sur un seul point est signalée (`fragile_parameters`).
- [x] Un marché anonyme ne contient ni nom, ni date réelle, ni donnée du coffre.
- [x] Une session Claude Code travaille sur un marché anonyme.

## Mesures du 2026-12-26

100 tirages `random` sur BTCUSDT 1 jour, 10 $ au départ, du 2017-08-17 au 2025-12-26 :

| Mesure | Valeur |
|---|---|
| Acheter et garder | 203 $ |
| Tirages qui font mieux | 9 sur 100 |
| Meilleur tirage | 761 $, avance P50 +16,7 % |
| Sa probabilité, corrigée pour 100 essais | plus de 99 % : rejeté |

Critique d'un run : 0,5 s en 1 jour, 7,3 s en 1 h sur 8 ans.

## Essai réel du 2026-12-26

Une session Claude Code, sans terminal, limitée aux outils du labo, sur une copie du journal.
Question : une stratégie de tendance apporte-t-elle quelque chose sur `BLIND01` ?

- Cycle complet en 33 s : état du marché, hypothèse, 2 tests, 2 critiques, conclusion.
- L'agent attendait « non concluant » (confiance 80 %). Les deux tests étant « en dessous », il a
  conclu que son hypothèse était **réfutée**.
- Il a cité les alertes, les fourchettes et le meilleur argument contre sa réponse, sans chercher à
  nommer le marché. C'était BTCUSDT, du 2023-06-17 au 2025-10-28.

Un seul essai : cela montre que le parcours fonctionne, pas que l'agent se comportera toujours
ainsi.

## Écarts

- **Validation glissante** : remplacée par la stabilité sur 4 périodes. Réoptimiser à chaque pas
  n'a de sens qu'avec un réglage automatique, que le labo décourage.
- **Marchés synthétiques** coupés, selon l'ordre de sacrifice.
- **Moteur `0.2.0`** : aucun chiffre existant ne change, mais les comparaisons gagnent `p_value`.
  Les anciens runs doivent être relancés pour être critiqués. Leur ancienne clé de journal
  n'incluait pas la période : les relancer peut ajouter un essai au compteur.
- **À résoudre en phase 07** : `analyze_market` s'arrête au début du coffre. L'agent ne peut donc
  pas encore décrire le marché **d'aujourd'hui**, ce dont un rapport a besoin.
