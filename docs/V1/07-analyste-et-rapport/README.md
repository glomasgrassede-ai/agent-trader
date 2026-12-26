# Phase 07 — Analyste et rapport

> **Objectif** : aider l'utilisateur à décider, pas le convaincre.

**Références** : ADR 0009 et 0010. **Dépend de** : 06. **Débloque** : 09.

## Périmètre

**Inclus** : état actuel grossier, rapport vérifié, rôle de contradicteur, guide utilisateur.
**Exclu** : conseil d'achat, plusieurs marchés dans un rapport, export PDF ou page web.

## Livrables

- [x] `today` dans `analyze_market` et `trader analyze` : tendance, volatilité, tranche de baisse.
- [x] `report.py` et outil MCP `write_report`.
- [x] Commandes `trader report list` et `trader report show`.
- [x] Rôle de contradicteur dans la Skill, avant tout rapport.
- [x] [Guide utilisateur](../../GUIDE-UTILISATEUR.md), avec un lexique.

## Contrat du rapport

| Partie | Écrite par |
|---|---|
| Question | Utilisateur, recopiée |
| Décision, confiance, réponse, raisons, arguments contre, inconnues, ce qui ferait changer d'avis | Agent, sans chiffre tapé |
| Pire et meilleure année vécues, état actuel, scénarios sur un an, tableau des tests, alertes, identifiants des runs | Moteur |

Le rapport est refusé si :

- un chiffre, un `%` ou « pour cent » est tapé dans un texte de l'agent ;
- une référence n'existe pas ;
- une partie manque ;
- les données ont plus de 2 jours ;
- un run cité couvre moins de 180 jours ;
- les runs cités n'ont pas le même marché et le même capital ;
- la décision est `paper_trade` sans avantage qui passe `luck_check`.

## Critères d'acceptation

- [x] Un chiffre absent des runs fait refuser le rapport.
- [x] L'état actuel ne contient ni prix, ni rendement, ni date du sommet.
- [x] « Ce qui a suivi dans le passé » ne change pas quand les prix du coffre changent.
- [x] Une session Claude Code rend un rapport complet à partir d'une question simple.
- [ ] L'utilisateur explique avec ses mots le pire scénario (jalon C). Premier essai le 2026-12-26 :
      non atteint, voir plus bas.

## Essai réel du 2026-12-26

Une session Claude Code, sans terminal, limitée aux outils du labo, sur une copie du journal.
Question : « J'ai 10 dollars. Que penses-tu du Bitcoin en ce moment ? »

- 83 s, 15 tours, 0,43 $, aucun appel refusé.
- Décision : **ne rien faire**, confiance 65 %. Deux tests nouveaux, tous deux non concluants.
- Mauvaise année simulée en gardant du Bitcoin : 5,63 $ sur 10 $ (période 2017–2025).
- L'agent a donné l'argument contraire le plus fort : 10 $ gardés depuis 2017 en valaient 203 $.

Un seul essai. La relecture a montré deux libellés peu clairs, corrigés ensuite : le nom technique
des stratégies, et la « chute de moitié », qui se mesure depuis un sommet et non depuis la mise.

## Premier essai du jalon C, le 2026-12-26

À la question « que peut-il arriver de pire à 10 $ placés un an en Bitcoin ? », l'utilisateur a
répondu 15 $. C'est à peu près l'année **du milieu** (15,20 $) ; la pire déjà vécue a laissé 1,69 $.
Le rapport ne montrait que la « mauvaise année » simulée. Il montre désormais la pire et la meilleure
années réelles, en dollars, juste après la réponse. Le jalon reste ouvert.

## Écarts

- **Contrôle des chiffres** : plus strict que prévu. Au lieu de vérifier les nombres du texte, le
  labo interdit d'en taper (ADR 0010).
- **Contradicteur** : une étape de la Skill, pas un second agent, qui doublerait le coût. Seule la
  présence d'un argument contre est contrôlée, pas sa qualité.
- **Outils** : `list_runs` et `get_run` deviennent `get_runs`, pour rester à 12.
- **Libellés en français** : seuls les textes de l'agent suivent la langue de l'utilisateur.
