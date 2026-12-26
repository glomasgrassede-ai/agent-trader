# Phase 06 — Outils d'analyse

> **Objectif** : donner à l'agent les outils d'un analyste, et de quoi douter de ses résultats.

**Dépend de** : 05. **Débloque** : 07, 08. **Statut** : à faire ; cadrage à préciser au démarrage.

## Livrables prévus

- [ ] Indicateurs et régime de marché : tendance, volatilité, baisse en cours.
- [ ] Risque : taille de position, probabilité de forte baisse, Monte Carlo.
- [ ] Robustesse : validation glissante, sensibilité aux paramètres et aux coûts.
- [ ] Correction du nombre d'essais.
- [ ] Stress tests : krachs passés et marchés synthétiques.
- [ ] Séries anonymisées : ni nom, ni date, ni niveau de prix reconnaissable.

## Critères d'acceptation

- [ ] Le meilleur de 100 témoins `random` n'est pas déclaré bon.
- [ ] Une stratégie fragile, réglée sur un seul point, est signalée.
