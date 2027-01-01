# ADR 0014 — Un carnet de leçons, vérifiées par tirage au sort

- **Statut** : accepté
- **Date** : 2026-12-27
- **Contexte** : demande de l'utilisateur ; complète les ADR 0011 et 0013

## Problème

Le modèle n'apprend pas en travaillant : il oublie tout d'un défi à l'autre. Lui donner une mémoire
libre serait pire. Après trois gains dus au hasard, il écrirait une fausse règle et la suivrait.

## Décision

- **Un bilan après chaque défi**, avec un cinquième outil, `review` : le raisonnement était-il bon,
  indépendamment du résultat ? Au plus une leçon par défi, et « aucune » est une réponse normale.
- **Une leçon** est une consigne courte, liée au défi qui l'a inspirée et à **une mesure** calculée par
  le moteur : temps sans regarder, frais, pire baisse, écart avec « acheter et garder ».
- **Vérification par tirage au sort.** Par paires de défis, la leçon est donnée à l'un et retirée à
  l'autre. Le défi qui l'a inspirée ne compte pas.
- **Un seul jugement**, après 6 défis avec et 6 sans, par test de permutation exact. Regarder à
  chaque défi finirait par « confirmer » n'importe quoi. Le seuil, 5 %, est divisé par le rang de la
  leçon : plus il y a de leçons, plus il est dur d'en confirmer une.
- Une leçon qui améliore sa mesure mais dégrade nettement l'écart avec « acheter et garder » est
  rejetée.
- Confirmée : toujours donnée. Rejetée : plus jamais. Trois leçons à vérifier au plus à la fois.
- **L'état d'une leçon n'est pas enregistré** : il est recalculé depuis les défis.
- **L'utilisateur peut refuser une leçon**, pour de bon. L'agent ne peut ni en modifier, ni en effacer.
- Le compte fictif demande un bilan de la dernière prévision échue, dans la décision suivante. Le
  carnet ne lui est **pas** donné : il reste le point de comparaison.
- Un défi arrêté par l'utilisateur ne compte pas. Un défi abandonné par le modèle compte.
- Un outil appelé moins d'une demi-seconde après la réponse précédente est refusé : le modèle n'a pas
  pu la lire.

## Alternatives

- **Leçons confirmées par l'agent** : il est juge et partie.
- **Comparer avant et après la leçon** : le marché change entre-temps.
- **Donner toutes les leçons tout de suite** : on ne saurait jamais laquelle aide.
- **Outils du carnet dans le serveur du labo** : la limite de 12 outils est atteinte, et le compte
  fictif perdrait son rôle de comparaison.

## Limites connues

- Il faut 12 défis pour juger une leçon, et un effet faible restera invisible.
- « Confirmée » veut dire que la leçon améliore **sa mesure**, pas qu'elle fait gagner de l'argent.
- Les défis comparés peuvent différer par la durée ou le modèle ; le tirage au sort répartit ces
  écarts, il ne les supprime pas.
