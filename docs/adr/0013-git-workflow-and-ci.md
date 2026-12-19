# ADR-0013 — Workflow Git, protection des branches et CI/CD

- **Statut** : Accepté — la partie `hotfix/…` est remplacée par l'[ADR-0014](0014-notion-backlog-and-release-flow.md) ; la règle de merge est précisée par l'[ADR-0017](0017-claude-merges-on-ceo-call.md) ; la méthode de merge vers `main` (commit de merge, sans historique linéaire) est remplacée par l'[ADR-0019](0019-merge-commit-releases.md)
- **Date** : 2026-12-13
- **Décideur** : CEO (sur proposition du CTO)

## Contexte

Le CEO exige un projet professionnel et sécurisé : PR obligatoires, revues indépendantes, CI complète. La protection de branche sur un compte GitHub gratuit n'est disponible que pour les repos publics.

## Décision

- Repo GitHub **public** `ai-company-os`, sous licence « tous droits réservés ».
- `main` (production) et `develop` (intégration) sont protégées par des rulesets : PR obligatoire, aucun push direct, force-push ou suppression, checks requis, historique linéaire, pas de bypass.
- Branches de travail tirées de `develop` : `feature/<US|TS>-NNN_titre`, `bugfix/BUG-NNN_titre` ; `hotfix/…` est tirée de `main`.
- Squash-merge uniquement. Releases par PR `develop → main` et tag SemVer.
- CI : gouvernance de PR (nom de branche, cible, titre), sécurité (gitleaks, Semgrep, Bandit, Trivy, CodeQL, audits de dépendances), lint, tests unitaires et E2E.
- Deux **agents IA indépendants** (Claude Code Action) sur chaque PR vers `develop` : *review* et *security*. Ils sont informatifs ; les scanners déterministes sont bloquants.
- CD : images multi-arch sur GHCR ; le déploiement passera par un environnement GitHub avec approbation manuelle du CEO (P6).
- Nombre d'approbations humaines requises : 0, car le développeur est seul. Le CEO merge lui-même ; l'assistant ne merge jamais.

## Conséquences

- (+) Chaîne de qualité et de sécurité imposée par GitHub, à coût nul.
- (−) Code visible publiquement.
- (−) Les agents IA consomment le quota de l'abonnement Claude du CEO.
