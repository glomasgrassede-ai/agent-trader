# Phase 02 — Données de marché

> **Objectif** : disposer d'un historique réel, contrôlé et identifiable, sans clé API.

**Références** : ADR 0005. **Dépend de** : 01. **Débloque** : 03.

## Périmètre

**Inclus** : bougies au comptant 1 h, 4 h, 1 jour ; règles d'ordre ; contrôle Kraken.
**Exclu** : carnet d'ordres, transactions, dérivés, actions, actualités.

## Livrables

- [x] `data/sources.py` : Binance et Kraken, nouveaux essais après une panne passagère.
- [x] `data/store.py` : fichiers `.npz`, remplacement atomique, synchro par lots.
- [x] `data/quality.py` : cohérence, trous, comparaison entre plateformes.
- [x] `trader data sync`, `show`, `check`.

## Contrats

1. Une bougie non clôturée n'est jamais enregistrée.
2. Un prix nul, manquant ou hors de l'intervalle bas-haut, un doublon ou un désordre bloque
   l'enregistrement ; le fichier précédent reste intact.
3. Un trou est signalé avec sa date et sa taille.
4. `fingerprint()` change si une seule valeur change.

## Critères d'acceptation

- [x] Synchro complète, puis incrémentale, sans doublon.
- [x] Une synchro coupée reprend sans tout retélécharger.
- [x] Écart Binance/Kraken mesuré sur données réelles.

## Mesures du 2026-12-26

| Marché | Bougies | Trous |
|---|---|---|
| BTCUSDT 1 jour, depuis le 2017-08-17 | 3 418 | 0 |
| ETHUSDT 1 jour, depuis le 2017-08-17 | 3 418 | 0 |
| BTCUSDT 1 h, depuis le 2017-08-17 | 81 912 | 28 (128 bougies, 33 au plus, le 2018-02-08) |

BTCUSDT contre Kraken, 720 jours : écart médian 0,046 %, maximum 0,247 %.

## Écarts

- La première version ouvrait une connexion par page et ne gardait rien en cas de coupure :
  la synchro horaire dépassait 100 s et perdait tout. Corrigé dans cette phase.
- La synchro n'affiche pas sa progression.
