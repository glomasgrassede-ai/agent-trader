# ADR 0002 — Décider à la clôture, exécuter à l'ouverture suivante

- **Statut** : accepté
- **Date** : 2026-12-26
- **Contexte** : phase 03

## Problème

L'erreur la plus fréquente d'un backtest est d'utiliser une information qui n'existait pas
encore, par exemple acheter au cours de clôture qui a déclenché le signal.

## Décision

- À la clôture de la bougie `t`, la stratégie reçoit les bougies `0` à `t`, en lecture seule.
- Son ordre est exécuté à l'**ouverture de `t + 1`**, coûts compris.
- Elle renvoie une exposition voulue entre 0 et 1, ou `None` pour ne rien faire.
- Un test modifie tous les prix futurs et vérifie que le passé reste identique, pour chaque
  stratégie du catalogue.

## Alternatives

- **Exécuter à la clôture de `t`** : optimiste et irréaliste.
- **Calculer les signaux en une fois sur toute la série** : plus rapide, mais une erreur
  d'indice suffit à regarder le futur sans que rien ne le montre.

## Conséquences

- Pas de stop ni d'ordre limite : une bougie ne dit pas dans quel ordre le haut et le bas ont
  été touchés. Il faudra des données plus fines et un nouvel ADR.
- La pire baisse est mesurée aux clôtures ; la baisse réelle en cours de bougie peut être
  plus forte.
- La protection vise les erreurs, pas la malveillance : du code Python hostile pourrait
  retrouver les données complètes en mémoire.
