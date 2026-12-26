# ADR 0009 — Montrer l'état actuel sans ouvrir le coffre

- **Statut** : accepté par l'utilisateur
- **Date** : 2026-12-26
- **Contexte** : phase 07 ; précise l'ADR 0004

## Problème

Le coffre cache toute la dernière année. L'agent ne peut donc pas dire comment va le marché
aujourd'hui, alors que c'est la première question de l'utilisateur.

## Décision

L'agent reçoit une description **grossière** de la dernière bougie connue :

- la tendance (`up`, `down`, `mixed`) ;
- le niveau de volatilité (`low`, `normal`, `high`) ;
- la baisse depuis le sommet, par tranche de 10 points ;
- la date des données, et une alerte si elles ont plus de 2 jours.

Il ne reçoit **ni prix, ni rendement récent, ni date du sommet**, et ne choisit pas la date.
« Ce qui a suivi dans le passé » est calculé uniquement avant le coffre. Aucun backtest n'entre
dans cette période. Un marché anonyme n'a pas d'état actuel.

## Alternatives

- **Tout montrer** : le coffre ne servirait plus à juger une stratégie.
- **Ne rien montrer** : pas de rapport utile.
- **Avancer le début du coffre** : la période rendue visible serait perdue pour le jugement final.

## Conséquences

- Le coffre perd un peu de son secret : une tranche de baisse donne une idée du prix quand le
  sommet est connu.
- Des appels répétés jour après jour donnent un historique grossier. C'est aussi ce que verrait
  une personne qui suit le marché.
