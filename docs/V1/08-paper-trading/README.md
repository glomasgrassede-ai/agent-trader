# Phase 08 — Paper trading

> **Objectif** : juger l'agent sur des prix que personne ne connaît encore.

**Références** : ADR 0011. **Dépend de** : 05, 06. **Débloque** : 09.

## Périmètre

**Inclus** : un compte fictif, bougies d'un jour, un marché, prévision à 7 jours, calibration,
décision hebdomadaire programmable.
**Exclu** : ordres réels, décisions dans la journée, plusieurs comptes actifs.

## Livrables

- [x] `paper.py` : compte recalculé par le moteur à partir des seules décisions.
- [x] Décision, raison et prévision enregistrées avant l'exécution, définitives.
- [x] Reprise après une coupure : synchroniser, puis relire le compte.
- [x] Suivi face à « acheter et garder » et à 100 témoins au hasard.
- [x] Calibration des prévisions et des hypothèses.
- [x] Commandes `trader paper start`, `status`, `stop` ; outils `paper_status` et `paper_decide`.
- [x] `scripts/paper-decision.sh` et `scripts/install-paper-timer.sh`.

## Déroulement d'une décision

| Moment | Ce qui se passe |
|---|---|
| Lundi 18 h | L'agent synchronise, relit ses décisions passées et leurs résultats, décide |
| Enregistrement | Heure de Binance, décision figée |
| Minuit UTC suivant | Le moteur exécute à l'ouverture, coûts compris |
| 7 jours plus tard | La prévision est comparée au prix |

Si l'ordinateur est éteint, la position reste telle quelle et la décision a lieu au retour. Aucune
décision n'est jamais ajoutée pour une date passée.

## Critères d'acceptation

- [x] Rejouer la période dans le moteur redonne les mêmes ordres.
- [x] Une décision ne s'exécute jamais à un prix déjà connu.
- [x] Une décision enregistrée ne peut pas être remplacée.
- [x] Aucun prix réel dans les réponses : doubler tous les prix ne change rien de visible.
- [x] Une session Claude Code prend une décision avec le lanceur.
- [ ] Au moins 8 semaines de décisions (jalon D).

## Essai réel du 2026-12-26

Une décision par Claude Code avec `scripts/paper-decision.sh`, sur une copie du journal : 30 s,
8 tours, 0,24 $. Choix : rester en liquidités, probabilité de hausse 0,5, « un choix de prudence, pas
une prévision de baisse ». Le journal réel n'a pas été touché.

## Interface, ajoutée le 2026-12-27

À la demande de l'utilisateur : `trader ui` et un compte à son nom (ADR 0012). Vérifiée dans Chrome
sur une démo : quatre écrans, clair, sombre et mobile, décision, confirmation, arrêt, réouverture,
survol, clavier et action de l'agent en direct. Premier chargement : 0,5 s pour deux comptes de 9
semaines.

La première démo rejouait par erreur 63 jours du coffre, vus par l'agent qui développe le labo. Elle
a été refaite avec des prix antérieurs. Aucune stratégie n'a été choisie d'après elle.

## Mise à jour du 2027-01-01

Le premier agent (`agent`) n'est plus lancé par Claude Code pour la décision hebdomadaire : son
jeton OAuth a été révoqué et l'utilisateur a demandé de le remplacer par OpenCode avec le modèle
NVIDIA Qwen4, comme le deuxième agent (ADR 0016). Le script `scripts/paper-decision.sh` et le
minuteur `agent-trader-paper` utilisent OpenCode ; la décision reste soumise aux mêmes règles.

## Écarts

- **Calibration en 8 semaines** : une décision par semaine donne 8 prévisions. Le labo en demande 20
  avant de juger la confiance de l'agent. Le jalon D teste l'outil, pas le talent.
- **Coffre borné à 365 jours** (ADR 0011). Il n'a jamais été ouvert : aucun chiffre existant ne
  change.
- **Outils** : `lab_status` donne aussi les stratégies, et `read_journal` remplace `get_runs` et
  `list_hypotheses`, pour rester à 12.
- **Confiance d'un rapport** : gardée, mais pas jugée. « Ne rien faire » n'a pas de résultat vrai ou
  faux.
- **Planification** : systemd, donc Linux seulement. Elle utilise le dossier du dépôt tel qu'il est
  ce jour-là.
