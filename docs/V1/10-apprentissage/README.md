# Phase 10 — Apprentissage

> **Objectif** : que l'agent retienne ce qui l'aide vraiment, et seulement cela.

**Références** : ADR 0014, ADR 0015, ADR 0016. **Dépend de** : 08. Ajoutée le 2026-12-27 à la demande de l'utilisateur.

## Périmètre

**Inclus** : bilan des défis et des prévisions échues, carnet de leçons, vérification par le moteur,
écran « Leçons », deuxième agent sur son propre compte fictif.
**Exclu** : modifier les frais, le coffre ou les règles ; entraîner un modèle.

## Livrables

- [x] `learning.py` : mesures d'un défi, tirage au sort, jugement.
- [x] Outil `review` du serveur des défis.
- [x] Bilan de la prévision échue dans `paper_decide`.
- [x] Écran « Leçons » et commandes `trader lessons list`, `trader lessons refuse`.
- [x] Deuxième agent `learner`, avec carnet, sur son propre compte fictif (`trader mcp --owner learner`, ADR 0015).
- [x] `scripts/paper-learner-decision.sh` et `scripts/install-learner-timer.sh`.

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

## Vérifications du 2027-01-01

- Comptes `agent` et `learner` séparés : une décision sur l'un ne touche pas l'autre. Seul `learner`
  reçoit les leçons confirmées dans `paper_status` ; une leçon à vérifier ou refusée n'est pas
  donnée.
- Essai réel par OpenCode + Qwen4 sur NVIDIA, sur une copie du journal : une décision enregistrée
  (rester en liquidités, probabilité 0,5), coût nul. Le journal réel n'a pas été touché.
- Le serveur du deuxième agent n'expose que les six outils de décision ; OpenCode lui interdit le
  shell, les fichiers et tout autre outil.
- Après la révocation du jeton Claude Code, le premier agent (`agent`, sans carnet) est lui aussi
  passé à OpenCode avec le même Qwen4 (ADR 0016). Le minuteur du premier agent est arrêté puis
  réinstallé avec OpenCode ; celui du deuxième agent n'est pas touché.

## Écarts

- **Même modèle désormais** : `agent` et `learner` passent tous deux par OpenCode avec Qwen4
  (ADR 0016), après l'échec de Claude Code (jeton OAuth révoqué). La comparaison avec/sans carnet
  n'est plus confondue par le modèle.
- **Carnet vide au départ** : douze défis sont nécessaires pour confirmer une leçon ; les deux agents
  reçoivent les mêmes informations jusque-là.
- Il faut 12 défis pour juger une leçon, pas « quelques défis » comme annoncé à l'utilisateur.
- Pendant l'essai réel, Binance n'a pas répondu durant plusieurs minutes et l'agent est resté
  aveugle. Les prix en direct abandonnent maintenant en quelques secondes.
