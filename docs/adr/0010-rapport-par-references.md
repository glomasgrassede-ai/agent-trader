# ADR 0010 — Un rapport sans chiffre écrit par l'agent

- **Statut** : accepté
- **Date** : 2026-12-26
- **Contexte** : phase 07 ; applique l'ADR 0001 au rapport

## Problème

Un modèle de langage peut inventer un chiffre ou mal le recopier. Chercher après coup si « 20 % »
existe dans un run ne suffit pas : parmi une centaine de valeurs, un nombre inventé tombe souvent
juste par hasard.

## Décision

- L'agent écrit des **références** : `{r1.max_drawdown}`. Le moteur les remplace par la valeur du
  run cité.
- **Tout chiffre, `%` ou « pour cent » tapé dans le texte fait refuser le rapport.** Seuls passent
  `P10`, `P50`, `P90` et le nom du marché.
- Le moteur écrit lui-même l'état actuel, les scénarios sur un an, le tableau des tests et les
  alertes. L'agent ne peut pas les omettre.
- Les arguments contre, les inconnues et ce qui ferait changer d'avis sont obligatoires.
- Trois décisions possibles : `do_nothing`, `keep_researching`, `paper_trade`. La dernière exige un
  run cité au-dessus d'« acheter et garder » qui passe `luck_check`. **Aucune ne propose un achat
  réel.**
- Un rapport est gardé au journal et ne se modifie pas.

## Alternatives

- **Vérifier les nombres du texte** : contrôle faible, expliqué plus haut.
- **Rapport entièrement automatique** : sûr, mais sans raisonnement.

## Limites connues

- Un nombre en toutes lettres (« vingt dollars ») n'est pas détecté.
- Une référence juste peut être mal commentée. Le tableau du moteur, à côté, permet de le voir.
- La question de l'utilisateur est recopiée telle quelle, chiffres compris.
- La confiance est l'avis de l'agent, présentée comme telle, et sera évaluée en phase 08.
