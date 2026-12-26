# ADR 0011 — Un compte fictif rejouable, en direct

- **Statut** : accepté
- **Date** : 2026-12-26
- **Contexte** : phase 08 ; précise les ADR 0002, 0004 et 0009

## Problème

Seuls des prix que personne ne connaît encore peuvent juger un agent. Il ne doit ni agir sur un prix
déjà passé, ni changer d'avis après coup, ni perdre son compte à cause d'une coupure. Et ces prix
récents ne doivent pas dévoiler ce qui s'est passé dans le coffre.

## Décision

- **On n'enregistre que les décisions.** Le compte est recalculé à chaque lecture par le moteur du
  backtest. Rejouer donne donc toujours les mêmes ordres, et une coupure n'a rien à corrompre.
- **Exécution à la première ouverture après l'enregistrement** (minuit UTC), jamais à celle du jour
  en cours. L'heure est celle de Binance, pas celle de l'ordinateur.
- **Une décision par ouverture, définitive** : part du capital à investir, ou ne rien changer ;
  raison ; probabilité que le prix soit plus haut 7 jours après l'exécution.
- **Prix en indice** : 100 à l'ouverture du compte. L'agent n'a ni prix réel ni quantité.
- **Le coffre dure exactement 365 jours.** Il ne contient plus les jours suivants, qui
  appartiennent au compte fictif. Les backtests restent interdits après son début.
- **Un seul compte actif**, ouvert et arrêté par l'utilisateur. Les anciens restent au journal :
  ouvrir dix comptes pour montrer le meilleur se verrait.
- Coûts et règles d'ordre sont figés à l'ouverture du compte.
- **Comparaison** à « acheter et garder » et à 100 témoins `random` depuis la même date.

## Alternatives

- **Garder un solde et l'ajuster à chaque ordre** : deux calculs à tenir d'accord, reprise fragile.
- **Exécuter au prix du moment** : plus réaliste, mais non rejouable avec des bougies.
- **Compte de test d'une plateforme** : clé API, prix de test parfois différents du vrai marché.

## Limites connues

- Bougies d'un jour seulement : l'agent ne réagit pas dans la journée.
- Le journal est un fichier local. Une personne avec un terminal peut le modifier.
- 8 semaines ne prouvent aucun avantage. La comparaison avec fourchette demande 180 jours.
