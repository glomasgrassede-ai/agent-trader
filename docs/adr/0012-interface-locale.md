# ADR 0012 — Une interface locale, et un compte pour l'utilisateur

- **Statut** : accepté
- **Date** : 2026-12-26
- **Contexte** : demande de l'utilisateur ; élargit le périmètre de la V1

## Problème

L'utilisateur veut voir l'agent travailler et passer lui-même des ordres, sans terminal. La V1
excluait une application de bureau.

## Décision

- **`trader ui`** ouvre une page web servie par la bibliothèque standard de Python, sur
  `127.0.0.1` seulement. Aucune dépendance, aucun fichier chargé depuis Internet.
- La page affiche et transmet. `lab.py` décide et calcule, comme pour la CLI et le serveur MCP.
- **L'utilisateur a son propre compte fictif**, avec les mêmes règles que l'agent. Il ne peut pas
  agir sur celui de l'agent depuis la page : on ne saurait plus qui a bien décidé.
- L'agent ne voit pas le compte de l'utilisateur.
- **Chaque appel d'outil de l'agent est inscrit au journal** (outil, arguments, durée, erreur). La
  page les montre en direct, quel que soit le client MCP.
- **Aucun ordre réel** : ni la page ni le labo ne connaissent de clé de plateforme.

## Sécurité

- L'en-tête `Host` doit être local, contre la redirection DNS.
- Un jeton tiré au hasard à chaque lancement est exigé par toutes les routes de données et
  d'action : un site ouvert dans le même navigateur ne peut pas passer d'ordre.
- Les textes de l'agent sont insérés comme du texte, jamais comme du HTML.

## Alternatives

- **Application Tauri ou Electron** : lourde à construire et à installer pour quatre écrans.
- **Streamlit, Dash** : beaucoup de dépendances pour un petit besoin.
- **Un seul compte partagé** : fausserait le jugement de l'agent.

## Limites connues

- Un autre programme de l'ordinateur peut lire le jeton, comme il peut lire le journal.
- La page ne lance pas l'agent : cela coûte de l'argent et reste un geste volontaire.
