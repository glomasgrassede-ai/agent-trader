# ADR 0015 — Un deuxième agent, avec carnet, sur son propre compte fictif

- **Statut** : accepté
- **Date** : 2027-01-01
- **Contexte** : demande de l'utilisateur ; complète les ADR 0011 et 0014

## Problème

Le carnet de leçons (ADR 0014) n'est pour l'instant donné qu'aux défis courts. Le compte fictif
hebdomadaire reste le point de comparaison, sans carnet. On ne sait donc pas si le carnet aide
vraiment à décider.

## Décision

- **Un troisième compte fictif**, tenu par le deuxième agent `learner` (« l'agent avec carnet »),
  séparé du compte `agent` et du compte `user`. Mêmes règles : décision écrite, définitive,
  exécutée à la prochaine ouverture, frais compris.
- **Seules les leçons confirmées par le moteur** lui sont données, dans `paper_status` (`lessons`).
  Les leçons à vérifier, rejetées ou refusées ne lui sont pas données. Le compte `agent` ne reçoit
  toujours aucun carnet.
- **Même contrôle des prévisions** : comme `agent`, `learner` doit juger sa dernière prévision échue
  dans sa décision suivante.
- **Même serveur MCP, douze outils** : `trader mcp --owner learner` ne change que le compte visé.
  Le deuxième agent ne voit ni le compte `agent`, ni le compte `user`, ni le coffre.
- **Deuxième agent lancé par OpenCode**, avec le modèle `nvidia/qwen/qwen4-35b-a3b` (NVIDIA),
  outils limités par permissions aux six outils utiles de la décision (pas de shell, pas de
  fichiers, pas d'autre serveur). Le coût du modèle est nul d'après `opencode models` ; la durée
  est plafonnée à dix minutes.
- Le premier agent reste lancé par Claude Code, sans carnet. La comparaison avec/sans carnet
  change donc aussi de modèle : elle ne peut pas attribuer seule un écart au carnet.

## Alternatives

- **Donner le carnet au compte `agent`** : on perdrait le point de comparaison sans carnet.
- **Un seul compte pour les deux agents** : impossible de savoir qui a décidé, et les décisions
  écraseraient l'autre bras.
- **Donner aussi les leçons à vérifier** : elles ne sont pas encore confirmées ; le carnet
  donnerait une fausse confiance.
- **Lancer le deuxième agent avec Claude Code** : c'est le choix par défaut, mais l'utilisateur a
  demandé OpenCode avec Qwen4 sur NVIDIA.

## Limites connues

- **Deux modèles différents** : un écart entre les deux comptes peut venir du modèle, pas du carnet.
- **Peu de leçons au départ** : il faut douze défis pour confirmer une leçon ; le carnet du compte
  `learner` est vide jusque-là et les deux agents reçoivent alors les mêmes informations.
- **Un seul jugement du moteur n'est pas une preuve** : plusieurs mois de décisions seront
  nécessaires, et une seule décision par semaine donne peu de points.
