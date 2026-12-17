# Contribuer à AI Company OS

## Workflow Git

```
main      ← production (protégée)  ◀── PR de release depuis develop UNIQUEMENT (ADR-0014)
develop   ← intégration (protégée) ◀── PR depuis les branches de travail
feature/US-012_creation-agent      (tirée de develop)
feature/TS-005_ci-backend          (tirée de develop)
bugfix/BUG-003_titre-court         (tirée de develop)
                                   (pas de hotfix : un correctif urgent passe par bugfix/ → develop → release)
chore/… , docs/…                   (même format, avec un ID US/TS/BUG)
```

Le nom de branche doit respecter la regex `^(feature|bugfix|chore|docs)/(US|TS|BUG|TASK)-[0-9]{3}_[a-z0-9-]+$`. La CI le vérifie. Une PR réalise normalement une **tâche** Notion (`feature/TASK-042_titre`) ; elle ne nomme une story directement que si celle-ci n'a pas de tâche.

**Done dans Notion** (ADR-0016) : une tâche passe à Done quand sa PR porte le label **`qa:ok`** (verdict QA) **et** qu'une release `develop → main` qui la contient est mergée ; une story passe à Done quand toutes ses tâches sont terminées. Tant qu'il n'y a pas d'agent QA (pas encore d'application), le CEO pose `qa:ok` ou `qa:ko` à la main sur la PR mergée dans `develop`.

### Règles

- `develop` est la **branche par défaut** du repo (les PR la ciblent naturellement) ; `main` reste la production.
- **Aucun push direct** sur `main` ni sur `develop`. Ces branches sont protégées par des rulesets GitHub, et un hook local `pre-push` l'interdit aussi (voir ci-dessous).
- **Convention de PR brouillon (règle)** : au démarrage d'une tâche ou story Notion, la branche est créée depuis `develop` à jour avec l'ID, poussée, et une **PR brouillon** vers `develop` est ouverte aussitôt (titre avec l'ID, modèle rempli, ligne `Notion:`) : l'élément passe à **In Progress**. Le premier commit est un petit changement réel (GitHub refuse une PR sans commit), jamais un commit vide. La PR ne passe **prête pour revue** que quand le travail est fini et les checks verts : l'élément passe à **In Review**. Une fois la tâche démarrée à la demande du CEO, les commits et pushs sur sa branche ne demandent pas d'accord à chaque fois ; tout merge demande l'accord explicite du CEO. Détails : [docs/NOTION_INTEGRATION.md](docs/NOTION_INTEGRATION.md).
- Une PR = une tâche ou une story du backlog **Notion** (`TASK/US/TS/BUG-NNN`), visible dans le miroir [docs/backlog.md](docs/backlog.md). L'ID figure dans la branche, le titre et la ligne `Notion:` du modèle de PR ; la synchronisation (indicative) relie alors la PR à la story dans Notion. Voir [docs/NOTION_INTEGRATION.md](docs/NOTION_INTEGRATION.md).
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
| `pr-governance / target-branch` | `feature/bugfix/chore/docs → develop`, `develop → main` uniquement | Oui |
| `pr-governance / pr-title` | Conventional Commits | Oui |
| `security / gitleaks` | Secrets dans l'historique de la PR | Oui |
| `security / trivy` | Vulnérabilités, secrets et mauvaises configurations du dépôt (sévérité ≥ HIGH) | Oui |
| `PR event / record-pr-event` | Relais sans secret de l'événement de PR (ADR-0015) | Non |
| `Notion sync tests / Notion sync tests` | Tests du script de synchronisation (Notion simulé) | Non (recommandé requis plus tard) |

Hors checks de PR (onglet Actions, déclenchés par `workflow_run` depuis `develop`, ADR-0015) :

| Workflow | Rôle | Bloquant |
|---|---|---|
| `ai-review` | Deux agents IA indépendants (code, sécurité) ; synthèses publiées en commentaire | Non |
| `Notion backlog sync` | Relie la PR à sa story Notion | Non, jamais (ne doit pas dépendre de Notion) |

**Secrets** : aucun secret de dépôt pour ces workflows. `NOTION_API_KEY` est dans l'environnement
GitHub `notion`, `CLAUDE_CODE_OAUTH_TOKEN` dans `ai-review` ; les deux environnements n'acceptent
que la branche `develop` (*Settings → Environments → Deployment branches*). Ne jamais ajouter de
secret à un workflow déclenché par `pull_request` ou par un push de branche de travail.

Checks prévus en Phase 1 (E0) : CI backend, CI dashboard, E2E Playwright, SAST et SCA complets, contrôle des licences, release multi-arch.

### Revues IA et consommation de tokens

Les agents IA consomment le quota de l'abonnement Claude du CEO. Pour le maîtriser :

- Les PR s'ouvrent **en brouillon** (règle ci-dessus) : les brouillons ne sont **pas** revus.
- Les agents tournent **une fois**, quand la PR passe **prête pour revue** (ou à l'ouverture d'une PR non brouillon), **pas à chaque push**.
- Pour une nouvelle revue après des corrections, posez le label **`ai-review`** sur la PR. Il est retiré automatiquement à la fin.
- Les agents tournent sur Sonnet, limités à 20 tours chacun. Suivi de la consommation : `/usage` dans Claude Code.
- Secret `CLAUDE_CODE_OAUTH_TOKEN` : token généré par `claude setup-token` (abonnement Pro ou Max), enregistré dans l'environnement `ai-review` (*Settings → Environments → ai-review → Secrets*, ou `gh secret set CLAUDE_CODE_OAUTH_TOKEN --env ai-review -R MikeCorpTrade/ai-company-os`, coller la valeur à l'invite). Si les agents échouent en quelques millisecondes avec `is_error: true` et un coût de 0 $, le token est refusé : en générer un nouveau.

## Definition of Done

Voir [docs/backlog.md](docs/backlog.md#definition-of-done-dod).

## Règles de développement

- Analyser l'existant avant de modifier ; ne pas supprimer de code sans justification.
- Pas de dépendance inutile ; vérifier les licences ([docs/licenses.md](docs/licenses.md)).
- Aucun secret dans le code ; migrations Alembic obligatoires ; tests obligatoires.
- Aucune donnée fictive, aucun bouton inactif, aucun statut simulé.
- Toute décision structurante fait l'objet d'un ADR dans [docs/adr/](docs/adr/).
