# ADR 0013 — Des défis courts, en direct

- **Statut** : accepté
- **Date** : 2026-12-27
- **Contexte** : demande de l'utilisateur ; complète les ADR 0011 et 0012

## Problème

L'utilisateur veut confier une somme fictive à un modèle, avec un objectif et une durée courte, puis
le regarder faire. Le compte fictif n'accepte qu'une décision par jour.

## Décision

- Un **défi** : capital, objectif, durée de 5 à 120 minutes, modèle, budget d'IA. Un seul à la fois.
- **Prix réels** : achat au prix demandé, vente au prix offert, lus après la décision, avec les frais
  et le slippage du labo. Tout investi ou tout en liquidités ; vente automatique à la fin.
- **Serveur MCP à part**, avec 4 outils : `market`, `buy`, `sell`, `wait`. L'agent du défi n'a aucun
  outil du labo, et l'agent du labo n'a pas ceux du défi.
- Chaque attente et chaque ordre demande une **raison**, montrée en direct.
- Prix en indice, 100 au départ : un défi ne dévoile rien du coffre.
- Comparaison par le moteur, sur les mêmes minutes : « acheter et garder » et 100 témoins au hasard.
- **La page peut lancer un défi**, contrairement à la limite notée dans l'ADR 0012. Le budget maximal
  est affiché et envoyé à Claude Code, et l'utilisateur confirme. Elle ne lance rien d'autre.
- **Un défi n'est jamais une preuve.** Il n'entre ni dans le compteur d'essais, ni dans un rapport.

## Alternatives

- **Bougies d'une minute dans le compte fictif** : mélangerait un jeu et une mesure sérieuse.
- **Demander à Claude de coder un robot** : exécution de code écrit par un agent, exclue de la V1.

## Limites connues

- Sur une heure, le hasard et les frais dominent.
- Quelques dollars s'exécutent en entier au meilleur prix ; ce serait faux pour un gros montant.
- Le temps de réponse du modèle, quelques secondes, fait partie du défi.
