# Contribuer à AI Company OS

## Workflow Git

```
main      ← production (protégée)  ◀── PR de release depuis develop, ou hotfix
develop   ← intégration (protégée) ◀── PR depuis les branches de travail
feature/US-012_creation-agent      (tirée de develop)
feature/TS-005_ci-backend          (tirée de develop)
bugfix/BUG-003_titre-court         (tirée de develop)
hotfix/BUG-004_titre-court         (tirée de main, puis back-merge dans develop)
chore/… , docs/…                   (même format, avec un ID US/TS/BUG)
```

Le nom de branche doit respecter la regex `^(feature|bugfix|hotfix|chore|docs)/(US|TS|BUG)-[0-9]{3}_[a-z0-9-]+$`. La CI le vérifie.

### Règles

- `develop` est la **branche par défaut** du repo (les PR la ciblent naturellement) ; `main` reste la production.
- **Aucun push direct** sur `main` ni sur `develop`. Ces branches sont protégées par des rulesets GitHub, et un hook local `pre-push` l'interdit aussi (voir ci-dessous).
- Une PR = une story du [backlog](docs/backlog.md).
- Titre de PR au format **Conventional Commits** : `feat(agents): création d'agent (US-010)`. Types acceptés : `feat`, `fix`, `docs`, `chore`, `refactor`, `test`, `ci`, `perf`, `build`, `revert`.
- Squash-merge uniquement ; la branche est supprimée après le merge.
- **Toutes les conversations de revue doivent être résolues** avant de merger, y compris celles ouvertes par les agents IA (règle imposée par le ruleset).
- **Le CEO merge.** Les assistants IA ne mergent jamais.
- Releases : PR `develop → main`, puis tag `vX.Y.Z` (SemVer).

### Hooks locaux

```bash
git config core.hooksPath .githooks
```

## Vérifications automatiques sur chaque PR

| Check | Rôle | Bloquant |
|---|---|---|
| `pr-governance / branch-name` | Format du nom de branche | Oui |
| `pr-governance / target-branch` | `feature/bugfix/chore/docs → develop`, `develop/hotfix → main` | Oui |
| `pr-governance / pr-title` | Conventional Commits | Oui |
| `security / gitleaks` | Secrets dans l'historique de la PR | Oui |
| `security / trivy` | Vulnérabilités, secrets et mauvaises configurations du dépôt (sévérité ≥ HIGH) | Oui |
| `ai-review / ai-code-review` | Agent de revue de code indépendant | Non (commentaires) |
| `ai-review / ai-security-review` | Agent de revue sécurité indépendant | Non (commentaires) |

Checks prévus en Phase 1 (E0) : CI backend, CI dashboard, E2E Playwright, SAST et SCA complets, contrôle des licences, release multi-arch.

### Revues IA et consommation de tokens

Les agents IA consomment le quota de l'abonnement Claude du CEO. Pour le maîtriser :

- Ils tournent **une fois** à l'ouverture de la PR (ou à sa sortie de brouillon), **pas à chaque push**.
- Ouvrez la PR en **brouillon** tant qu'elle n'est pas prête : les brouillons ne sont pas revus.
- Pour une nouvelle revue après des corrections, posez le label **`ai-review`** sur la PR. Il est retiré automatiquement à la fin.
- Les agents tournent sur Sonnet, limités à 20 tours chacun. Suivi de la consommation : `/usage` dans Claude Code.

## Definition of Done

Voir [docs/backlog.md](docs/backlog.md#definition-of-done-dod).

## Règles de développement

- Analyser l'existant avant de modifier ; ne pas supprimer de code sans justification.
- Pas de dépendance inutile ; vérifier les licences ([docs/licenses.md](docs/licenses.md)).
- Aucun secret dans le code ; migrations Alembic obligatoires ; tests obligatoires.
- Aucune donnée fictive, aucun bouton inactif, aucun statut simulé.
- Toute décision structurante fait l'objet d'un ADR dans [docs/adr/](docs/adr/).
