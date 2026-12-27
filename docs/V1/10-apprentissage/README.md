# Phase 10 — Apprentissage

> **Objectif** : que l'agent retienne ce qui l'aide vraiment, et seulement cela.

**Références** : ADR 0014. **Dépend de** : 08. Ajoutée le 2026-12-27 à la demande de l'utilisateur.

## Périmètre

**Inclus** : bilan des défis et des prévisions échues, carnet de leçons, vérification par le moteur,
écran « Leçons ».
**Exclu** : modifier les frais, le coffre ou les règles ; entraîner un modèle.

## Livrables

- [ ] `learning.py` : mesures d'un défi, tirage au sort, jugement.
- [ ] Outil `review` du serveur des défis.
- [ ] Bilan de la prévision échue dans `paper_decide`.
- [ ] Écran « Leçons » et commandes `trader lessons list`, `trader lessons refuse`.
- [ ] Deuxième agent, avec carnet, sur son propre compte fictif : attend l'accord de l'utilisateur.

## Critères d'acceptation

- [ ] Le défi qui inspire une leçon ne sert jamais à la confirmer.
- [ ] Sur des défis tirés au hasard, une leçon inutile n'est confirmée que rarement (5 % au plus).
- [ ] Une leçon qui aide beaucoup est confirmée en 12 défis.
- [ ] Un jugement rendu ne change plus.
- [ ] L'agent ne peut pas passer d'ordre après son bilan.
- [ ] Un défi réel se termine par un bilan enregistré.
