# Phase 10 — Apprentissage

> **Objectif** : que l'agent retienne ce qui l'aide vraiment, et seulement cela.

**Références** : ADR 0014. **Dépend de** : 08. Ajoutée le 2026-12-27 à la demande de l'utilisateur.

## Périmètre

**Inclus** : bilan des défis et des prévisions échues, carnet de leçons, vérification par le moteur,
écran « Leçons ».
**Exclu** : modifier les frais, le coffre ou les règles ; entraîner un modèle.

## Livrables

- [x] `learning.py` : mesures d'un défi, tirage au sort, jugement.
- [x] Outil `review` du serveur des défis.
- [x] Bilan de la prévision échue dans `paper_decide`.
- [x] Écran « Leçons » et commandes `trader lessons list`, `trader lessons refuse`.
- [ ] Deuxième agent, avec carnet, sur son propre compte fictif : attend l'accord de l'utilisateur.

## Critères d'acceptation

- [x] Le défi qui inspire une leçon ne sert jamais à la confirmer.
- [x] Sur des défis tirés au hasard, une leçon inutile n'est confirmée que rarement (5 % au plus).
- [x] Une leçon qui aide beaucoup est confirmée en 12 défis.
- [x] Un jugement rendu ne change plus.
- [x] L'agent ne peut pas passer d'ordre après son bilan.
- [x] Un défi réel se termine par un bilan enregistré.

## Vérifications du 2026-12-27

- Leçon inutile sur 2 000 tirages simulés : confirmée dans 5,4 % des cas au seuil de 5 %, et dans
  1,6 % à la troisième leçon, comme attendu.
- Défi réel de 5 minutes avec Haiku, sur une copie du journal : bilan et leçon enregistrés, moins de
  0,01 $. Leçon proposée : « Si le coût aller-retour dépasse le gain visé, reste en liquidités au
  lieu de trader. »
- Écran « Leçons » vérifié dans Chrome, clair, sombre et mobile, avec refus d'une leçon.

## Écarts

- Il faut 12 défis pour juger une leçon, pas « quelques défis » comme annoncé à l'utilisateur.
- Pendant l'essai réel, Binance n'a pas répondu durant plusieurs minutes et l'agent est resté
  aveugle. Les prix en direct abandonnent maintenant en quelques secondes.
