# Guide utilisateur

Pour lire un rapport sans connaître le trading. Tout se passe avec de l'argent fictif.

## Ouvrir l'interface

Dans un terminal, depuis le dossier du projet : `uv run trader ui`. La page s'ouvre toute seule.

Pour jouer contre l'agent, ouvrez votre compte fictif dans la colonne « Vous ». Une décision est
définitive et s'exécute à minuit UTC. Attendre est souvent un bon choix.

Il peut y avoir une troisième colonne, « L'agent avec carnet » : un deuxième agent, sur son propre
compte fictif, qui reçoit les leçons confirmées par le moteur. Le premier agent reste la comparaison
sans carnet. Les deux agents utilisent le même modèle d'IA (Qwen4 sur NVIDIA, via OpenCode) : un
écart entre les comptes vient donc plutôt du carnet.

## Lancer un défi

Dans l'interface, écran « Défi » : choisissez une somme fictive, un objectif, une durée et un modèle.
Vous lisez ses raisons en direct. L'ordinateur doit rester allumé jusqu'à la fin ; vous pouvez fermer
la page. L'argent du défi est fictif, mais l'IA utilise votre compte Claude, jusqu'au budget affiché.

Une heure ne prouve rien. Un aller-retour coûte environ 0,24 % : beaucoup de petits trades perdent
même quand le prix monte un peu.

## Voir ce que l'agent apprend

Écran « Leçons ». Une leçon commence « à vérifier » : il faut douze défis pour savoir si elle aide.
« Confirmée » veut dire qu'elle améliore la mesure indiquée, pas qu'elle fait gagner de l'argent. La
plupart seront rejetées, et c'est normal. Vous pouvez en refuser une ; c'est définitif.

## Obtenir un rapport

1. Ouvrez Claude Code dans ce dossier et acceptez le serveur `agent-trader`.
2. Posez votre question avec vos mots : « J'ai 10 dollars. Que penses-tu du Bitcoin en ce moment ?
   Fais-moi un rapport. »
3. Relisez-le plus tard avec `trader report list`, puis `trader report show 1`.

## Le lire en deux minutes

1. **La pire année déjà vécue.** Si vous ne supporteriez pas ce montant, la réponse est déjà non.
   « Un an possible » donne ensuite la mauvaise année : une sur dix est encore pire.
2. **La ligne « Ne pas investir ».** Est-ce que le reste vaut vraiment ce risque ?
3. **« Lecture » et « Chance seule ».** « Non concluant » veut dire qu'on ne sait pas, pas que
   c'est prometteur.
4. **« Arguments contre ».** Si vous ne pouvez pas les redire avec vos mots, ne décidez pas encore.

## Les trois décisions possibles

| Décision | Sens |
|---|---|
| Ne rien faire | Gardez votre situation actuelle. C'est la réponse la plus fréquente. |
| Chercher encore | Les données ne suffisent pas pour répondre. |
| Essayer en argent fictif | Un avantage dépasse la chance dans le passé. Il reste à le voir en direct. |

Aucun rapport ne propose d'acheter pour de vrai.

## Suivre le compte fictif

`trader data sync BTCUSDT`, puis `trader paper status` (ajoutez `--owner learner` pour le deuxième
agent). Regardez dans cet ordre :

1. **Capital** de l'agent, à côté d'« acheter et garder ».
2. **Témoins au hasard.** Autour de 50 sur 100, l'agent ne fait pas mieux que la chance.
3. **Prévisions.** Un score de 0,25 vaut pile ou face ; plus bas, c'est mieux.

Avant 180 jours, aucune conclusion n'est possible, même si le résultat est beau.

## Lexique

| Mot | Sens |
|---|---|
| Acheter et garder | Acheter une fois et ne plus toucher à rien. C'est la référence. |
| Suivre la tendance | Être investi quand le prix monte depuis un moment, sortir sinon. |
| P10 | Mauvais cas : 1 fois sur 10, c'est pire. |
| P50 | Cas du milieu : une fois sur deux c'est mieux, une fois sur deux c'est pire. |
| P90 | Bon cas : 1 fois sur 10, c'est mieux. |
| Avance par an | Écart avec « acheter et garder ». Négatif : la méthode fait moins bien. |
| Pire baisse | Plus forte chute entre un sommet et le creux qui suit. |
| Volatilité | Force des mouvements de prix, dans les deux sens. |
| Chance seule | Probabilité d'un résultat aussi bon sans aucun talent. |
| Run | Un test enregistré, avec un identifiant pour le refaire. |
| Coffre | Dernière année cachée, pour juger une stratégie une seule fois. |

## Ce que le rapport ne sait pas

- L'avenir. Les années simulées mélangent des morceaux du passé ; le pire peut dépasser tout cela.
- Votre situation : dettes, épargne, impôts, besoin de cet argent.
- Les actualités. Le labo ne regarde que les prix.
- Le détail de la dernière année : il en donne seulement un aperçu, à cause du coffre.

Les phrases sont écrites par une IA et peuvent mal commenter un chiffre juste. En cas de doute, le
tableau du moteur a raison. Ceci n'est pas un conseil financier.
