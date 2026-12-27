# V1 : un labo de trading pour agents IA

Spécification produit.

> **Objectif** : créer les conditions pour qu'un agent IA travaille comme un analyste sérieux,
> afin que son utilisateur prenne de meilleures décisions. Trader seul n'est envisagé
> qu'ensuite, si les résultats le justifient.

## 1. Principes

- **Le moteur calcule, l'agent raisonne.**
- **Honnêteté avant performance.** Le labo doit d'abord empêcher l'agent de se tromper
  lui-même : futur caché, coûts réels, essais comptés, coffre.
- **« Ne rien faire » est une réponse valable**, souvent la meilleure.
- **L'utilisateur décide.** L'agent propose, avec les arguments contre.
- **Local** : données et journal restent sur la machine.

## 2. Utilisateurs

- **L'agent** (Claude Code, puis tout client MCP) : il explore, teste, écrit ses hypothèses.
- **L'utilisateur** : il lit un rapport clair, pose des limites, décide.

## 3. Parcours visé

1. L'utilisateur demande : « Que penses-tu du Bitcoin en ce moment ? »
2. L'agent écrit son hypothèse **avant** de la tester.
3. Il mesure le régime de marché, teste, compare, cherche ce qui contredirait son idée.
4. Il rend un rapport : scénarios, fourchettes, risques, arguments contre, confiance.
5. Le paper trading suit la décision. Le journal montre ensuite si l'agent avait raison.

## 4. Périmètre

**Inclus** : crypto au comptant, bougies de 1 h à 1 jour, un marché à la fois, stratégies du
catalogue, journal, coffre, accès MCP et CLI, rapport, paper trading.

**Exclu de la V1** : ordres réels, levier, vente à découvert, haute fréquence, actions,
application de bureau (une page web locale a été ajoutée, ADR 0012), exécution de code écrit par un agent, conseil financier.

## 5. Comment juger la V1

La V1 réussit si l'utilisateur sait, chiffres à l'appui, **si l'agent apporte quelque chose**
par rapport à « acheter et garder ». Une réponse négative et fiable est un succès du labo.
