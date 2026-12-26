# ADR 0005 — Données de marché

- **Statut** : accepté
- **Date** : 2026-12-26
- **Contexte** : phase 02

## Problème

Il faut un historique long, gratuit et sans clé, accessible depuis la machine de
l'utilisateur.

## Options étudiées

| Source | Pour | Contre |
|---|---|---|
| Binance, API publique | Depuis août 2017, sans clé, règles d'ordre incluses | Bloquée dans certains pays |
| Binance, archives mensuelles | Somme de contrôle par fichier | Un second format à lire, mois en cours absent |
| Kraken, API publique | Autre plateforme, prix en dollars | 720 bougies au plus |
| Stooq (actions) | Actions et indices | Contrôle anti-robot lors de l'essai |

## Décision

- **Binance** par son API pour l'historique ; **Kraken** pour contrôler les clôtures
  quotidiennes.
- Seules les bougies **clôturées** sont gardées.
- Fichiers `.npz` locaux, remplacés de façon atomique, avec une empreinte du contenu.
- La synchro enregistre par lots et reprend où elle s'est arrêtée.
- Une bougie incohérente bloque l'enregistrement ; un trou est signalé, jamais comblé.
- `urllib3` pour réutiliser les connexions et réessayer après une panne passagère.

## Conséquences

- Les prix sont en USDT, pas en dollars : le contrôle Kraken inclut l'écart USDT/USD.
- Binance ne liste plus certains marchés disparus. Choisir aujourd'hui des cryptos encore
  cotées embellit le passé (biais du survivant).
- Les actions demanderont une autre source et un nouvel ADR.
