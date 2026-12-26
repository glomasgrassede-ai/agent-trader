# Phase 08 — Paper trading

> **Objectif** : juger l'agent sur des prix que personne ne connaît encore.

**Dépend de** : 05, 06. **Débloque** : 09. **Statut** : à faire ; cadrage à préciser au démarrage.

## Livrables prévus

- [ ] Compte fictif : prix réels, mêmes coûts et mêmes règles que le moteur.
- [ ] Décision et raison enregistrées **avant** l'exécution, non modifiables ensuite.
- [ ] Reprise propre après une coupure de l'ordinateur ou du réseau.
- [ ] Suivi face à « acheter et garder » et au témoin `random`.
- [ ] Calibration : quand l'agent annonce 70 %, a-t-il raison 7 fois sur 10 ?

## Critères d'acceptation

- [ ] Rejouer la période dans le moteur redonne les mêmes ordres.
- [ ] Au moins 8 semaines de décisions (jalon D). C'est un minimum pour tester l'outil, trop
      court pour prouver un avantage.
