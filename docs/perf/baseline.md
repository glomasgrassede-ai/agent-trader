# Baseline de performance — étape 1

> Commande : `uv run python scripts/bench.py`, bougies synthétiques, 5 répétitions.

## Conditions

| Élément | Valeur |
|---|---|
| Date | 2026-12-26 |
| Moteur | 0.1.0 |
| Python / NumPy | 3.14.9 / 2.5.5 |
| Processeur | Intel(R) Pentium(R) CPU 6405U @ 2.40GHz, 4 cœurs logiques |
| Mémoire | 8 Go |

## Mesures

| Mesure | Médiane | Min | Max | Plafond |
|---|---|---|---|---|
| `sma_cross`, 3 400 bougies d'un jour | 42 ms | 41 ms | 43 ms | 200 ms |
| `breakout`, 3 400 bougies d'un jour | 19 ms | 18 ms | 20 ms | 200 ms |
| `sma_cross`, 82 000 bougies d'une heure | 1 016 ms | 1 003 ms | 1 046 ms | 3 s |
| `breakout`, 82 000 bougies d'une heure | 470 ms | 464 ms | 474 ms | 3 s |
| Comparaison, 5 000 tirages | 9 ms | 9 ms | 17 ms | 100 ms |

Mémoire maximale : 53 Mo.

## Critique d'un run

Mesure du 2026-12-26 sur données réelles, `sma_cross`, moteur 0.2.0, une seule exécution :

| Mesure | Durée | Plafond |
|---|---|---|
| `check_robustness`, 1 jour | 0,5 s | 3 s |
| `check_robustness`, 1 h | 7,3 s | 30 s |

## Compte fictif

Mesure du 2026-12-26, médiane de 3 relectures avec les 100 témoins, une décision par semaine :

| Durée du compte | Relecture | Plafond |
|---|---|---|
| 8 semaines | 0,2 s | 1 s |
| 1 an | 1,3 s | 5 s |

## Réseau

Une seule mesure, sur la connexion de l'utilisateur, très variable :

| Synchro | Durée |
|---|---|
| 81 912 bougies BTCUSDT d'une heure, connexions réutilisées et gzip | 1 min 44 s |

Une nouvelle connexion a pris environ 16 s ce jour-là, contre 1 à 2 s par page sur une
connexion déjà ouverte. D'où la réutilisation des connexions (ADR 0005).
