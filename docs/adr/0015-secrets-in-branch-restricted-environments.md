# ADR-0015 — Secrets dans des environnements limités à `develop`, workflows `workflow_run`

- **Statut** : Accepté
- **Date** : 2026-12-16
- **Décideur** : CEO (sur proposition du CTO)
- **Complète** : ADR-0013 (CI/CD), ADR-0014 (synchronisation Notion)

## Contexte

Un secret de dépôt (*repository secret*) est lisible par tout workflow qui tourne dans le dépôt.
Pour un événement `pull_request`, GitHub exécute le fichier de workflow **de la branche de la PR**,
et tout workflow poussé sur n'importe quelle branche s'exécute aussi. Une personne qui peut
pousser une branche (ou un compte, un agent ou un jeton compromis) peut donc modifier un workflow
et exfiltrer `NOTION_API_KEY` ou `CLAUDE_CODE_OAUTH_TOKEN`. Lire le script depuis la base (PR #3/#5)
ne protégeait que le script, pas le workflow. Constat de l'agent de sécurité sur la PR #5 ; le CEO
refuse ce risque.

## Décision

1. **Aucun secret dans un workflow déclenché par `pull_request` ou `push` d'une branche de travail.**
   Le relais `pr-event.yml` (sans secret, `permissions: {}`) enregistre chaque événement de PR.
2. Les traitements qui ont besoin d'un secret écoutent ce relais via **`workflow_run`** : GitHub les
   exécute toujours **depuis la branche par défaut (`develop`)**, que les PR ne modifient pas avant
   merge. Ils n'extraient jamais le code de la PR ; ils relisent la PR via l'API.
   - `notion-sync.yml` : synchronisation Notion (script en mode API, `PR_NUMBER` validé).
   - `ai-review.yml` : revues IA ; checkout de `develop`, PR lue par `gh pr diff/view`.
3. **Les secrets vivent dans des environnements GitHub** dont les branches de déploiement sont
   limitées à `develop` : `notion` (`NOTION_API_KEY`) et `ai-review` (`CLAUDE_CODE_OAUTH_TOKEN`).
   Un workflow poussé sur une autre branche ne peut pas les lire. Les secrets de dépôt
   correspondants sont supprimés.
4. Le titre du run du relais (numéro, action, label) est une donnée non fiable : il est validé
   strictement et ne sert qu'à retrouver la PR, dont l'état réel est relu via l'API.
5. `pull_request_target` reste interdit.

## Conséquences

- (+) Ni une PR ni une branche poussée ne peut lire ces secrets ; seul un changement **mergé** dans
  `develop` (protégée, PR obligatoire) peut modifier le code qui les utilise.
- (−) Les revues IA et la synchronisation n'apparaissent plus comme checks de la PR mais dans
  l'onglet Actions ; les synthèses restent publiées en commentaire.
- (−) Une modification de ces workflows ne peut être testée qu'après son merge dans `develop`.
- (−) Ne s'applique pas à `wealth-quest` : dépôt privé sur GitHub Free, sans environnements
  limités par branche ; risque accepté par le propriétaire (seuls lui et Claude y ont accès).
