# Phase 03 — Moteur de backtest

> **Objectif** : simuler des ordres de façon réaliste, sans que la stratégie puisse voir le
> futur.

**Références** : ADR 0001, 0002 et 0003. **Dépend de** : 02. **Débloque** : 04.

## Périmètre

**Inclus** : ordres au marché, exposition de 0 à 100 %, un marché, coûts, règles d'ordre.
**Exclu** : stops, ordres limites, levier, vente à découvert, portefeuille de plusieurs actifs.

## Livrables

- [x] `engine.py` : `run_backtest`, `Costs`, `Trade`, `Backtest`.
- [x] `strategies.py` : catalogue déclaratif avec bornes de paramètres.
- [x] `scripts/bench.py` et [baseline](../../perf/baseline.md).

## Contrats

```python
class Strategy(Protocol):
    def decide(self, view: MarketView) -> float | None: ...
```

1. `view` s'arrête à la bougie qui vient de se clôturer ; ses tableaux sont en lecture seule.
2. `None` = ne rien faire ; sinon une exposition de 0 à 1. Toute autre valeur est une erreur.
3. L'ordre part à l'ouverture suivante. Aucune décision après la dernière bougie.
4. Ni les liquidités ni la position ne deviennent négatives.
5. Capital final = capital initial + ventes − achats − frais + valeur de la position.

## Critères d'acceptation

- [x] Un aller-retour calculé à la main donne les mêmes prix, frais et capital.
- [x] Multiplier tous les prix futurs par 7 ne change rien au passé, pour chaque stratégie.
- [x] L'égalité comptable tient sur 8 marchés aléatoires.
- [x] Un ordre sous 5 $ est refusé et compté, y compris à la vente.
- [x] 82 000 bougies en moins de 3 s (mesuré : 1,0 s).

## Écarts

- Les stops, fréquents en trading, sont reportés : voir ADR 0002.
- `random` sert de témoin ; ce n'est pas une stratégie à utiliser.
