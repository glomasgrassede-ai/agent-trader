# ADR 0016 — Les deux agents hebdomadaires passent par OpenCode et Qwen4

- **Statut** : accepté
- **Date** : 2027-01-01
- **Contexte** : demande de l'utilisateur ; remplace sur ce point l'ADR 0015

## Problème

Le premier agent `agent` (sans carnet) était lancé par Claude Code. Son jeton OAuth a été révoqué
et aucune décision n'a été enregistrée. L'utilisateur demande d'arrêter seulement cet agent Claude
et de le relancer avec OpenCode et un modèle de NVIDIA. L'ADR 0015 prévoyait aussi que les deux
agents n'utilisaient pas le même modèle, ce qui mélangeait l'effet du carnet et celui du modèle.

## Décision

- **Le premier agent hebdomadaire `agent` est lancé par OpenCode**, avec le même modèle NVIDIA
  `nvidia/qwen/qwen4-35b-a3b` que le deuxième agent : `scripts/paper-decision.sh`.
- **Mêmes limites** : OpenCode n'a que les six outils de décision (`lab_status`, `sync_data`,
  `read_journal`, `analyze_market`, `paper_status`, `paper_decide`) ; tout le reste est refusé
  (pas de shell, pas de fichiers, pas d'autre serveur). Le serveur MCP vise `--owner agent` et
  n'expose aucun carnet. Durée plafonnée à dix minutes, coût nul d'après `opencode models`.
- **Le minuteur du premier agent reste le lundi à 18 h** ; celui du deuxième agent reste le lundi
  à 18 h 15. Seul le service du premier agent est remplacé ; le deuxième n'est pas touché.
- **Comparaison plus propre** : les deux comptes utilisent maintenant le même modèle et les mêmes
  règles. Un écart entre `agent` et `learner` vient plus probablement du carnet que du modèle.
- **Claude Code reste disponible** pour les rapports interactifs et les défis courts ; seul le
  lanceur hebdomadaire du compte `agent` change.

## Alternatives

- **Réparer le jeton Claude Code** : possible avec `/login`, mais l'utilisateur a demandé OpenCode.
- **Un modèle NVIDIA différent pour chaque agent** : cela garderait le mélange modèle/carnet ;
  le même modèle Qwen4 est déjà validé et gratuit.

## Limites connues

- **Même modèle, mêmes règles** ne supprime pas la variabilité d'une session à l'autre ; il faut
  plusieurs semaines de décisions pour juger.
- **Le carnet reste vide** tant qu'aucune leçon n'est confirmée (douze défis).
