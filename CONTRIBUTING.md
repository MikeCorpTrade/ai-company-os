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

**Done dans Notion** (ADR-0016) : une tâche passe à Done quand sa PR porte le label **`qa:ok`** (verdict QA) **et** qu'une release `develop → main` qui la contient est mergée ; un bug suit la même règle (Closed), une fois toutes ses tâches terminées s'il en a. Une US ou une TS n'est jamais close automatiquement : le PO ou le CEO vérifie ses critères, puis pose Done dans Notion. Tant qu'il n'y a pas d'agent QA (pas encore d'application), le CEO pose `qa:ok` ou `qa:ko` à la main sur la PR mergée dans `develop`.

### Règles

- `develop` est la **branche par défaut** du repo (les PR la ciblent naturellement) ; `main` reste la production.
- **Aucun push direct** sur `main` ni sur `develop`. Ces branches sont protégées par des rulesets GitHub, et un hook local `pre-push` l'interdit aussi (voir ci-dessous).
- **Convention de PR brouillon (règle)** : au démarrage d'une tâche Notion, branche depuis `develop` à jour avec l'ID, push et **PR brouillon** vers `develop` aussitôt (→ In Progress) ; **prête pour revue** seulement quand le travail est fini et les checks verts (→ In Review). Commits et pushs sur la branche d'une tâche démarrée à la demande du CEO : sans accord à chaque fois. Règle détaillée (référence unique) : [docs/NOTION_INTEGRATION.md](docs/NOTION_INTEGRATION.md#convention-de-pr-brouillon-démarrage-dune-tâche).
- Une PR = une tâche ou une story du backlog **Notion** (`TASK/US/TS/BUG-NNN`), visible dans le miroir [docs/backlog.md](docs/backlog.md). L'ID figure dans la branche, le titre et la ligne `Notion:` du modèle de PR ; la synchronisation (indicative) relie alors la PR à la story dans Notion. Voir [docs/NOTION_INTEGRATION.md](docs/NOTION_INTEGRATION.md).
- Titre de PR au format **Conventional Commits** : `feat(agents): création d'agent (US-010)`. Types acceptés : `feat`, `fix`, `docs`, `chore`, `refactor`, `test`, `ci`, `perf`, `build`, `revert`.
- Vers `develop` : **squash-merge uniquement** ; la branche de travail est supprimée après le merge.
- Vers `main` (release) : **commit de merge uniquement** (« Create a merge commit »), jamais de squash ni de back-merge ; `develop` n'est jamais supprimée (ADR-0019).
- **Toutes les conversations de revue doivent être résolues** avant de merger, y compris celles ouvertes par les agents IA (règle imposée par le ruleset).
- **Claude merge ses propres PR** dès qu'elles sont vertes, revues IA traitées, sauf dans les cas réservés au CEO (ADR-0024 §3). Les autres PR sont mergées par le CEO, ou par Claude à sa demande. Aucun autre assistant ni automatisme ne merge.
- Releases : PR `develop → main` mergée en commit de merge, puis tag `vX.Y.Z` (SemVer) : voir [Release](#release).

### Hooks locaux

```bash
git config core.hooksPath .githooks   # ou : make hooks
```

Voir [Outillage local](#outillage-local).

## Outillage local

Prérequis : `uv`, Node 24 avec corepack (pnpm), GNU `make` (`sudo apt install make`), Docker pour `up`/`down`.

```bash
make            # liste les cibles
make setup      # uv sync, pnpm install, active les hooks Git
make lint       # ruff check + format --check, eslint, prettier --check (lecture seule)
make format     # ruff format + check --fix, prettier --write
make typecheck  # mypy strict, tsc
make test       # pytest --cov (backend), vitest (dashboard)
make ci         # pre-commit, lint, typecheck, test, build : comme la CI
make up / down  # stack Compose, profil core ; up reconstruit les images (à relancer après un git pull), down garde les volumes
```

**Hooks Git** : tous versionnés dans `.githooks/`, activés par `core.hooksPath` (`make hooks`).
Un seul mécanisme, donc pas de `pre-commit install` (pre-commit refuse de s'installer quand
`core.hooksPath` est défini) :

- `pre-push` refuse tout push vers `main` ou `develop`.
- `pre-commit` lance [`.pre-commit-config.yaml`](.pre-commit-config.yaml) sur les fichiers indexés :
  hygiène (espaces, fin de fichier, YAML/TOML, conflits, gros fichiers), gitleaks, ruff (backend),
  prettier (dashboard). pre-commit n'est pas installé : `uvx` l'exécute à une version épinglée.
  Ruff et prettier sont ceux des lockfiles ; les dépôts tiers sont épinglés par SHA de commit.
  Au premier lancement, pre-commit télécharge Go pour compiler gitleaks (une fois, ~550 Mo en cache
  dans `~/.cache/pre-commit` et `~/.cache/go-build`). Tout lancer : `make pre-commit`.

## Vérifications automatiques sur chaque PR

| Check | Rôle | Bloquant |
|---|---|---|
| `pr-governance / branch-name` | Format du nom de branche | Oui |
| `pr-governance / target-branch` | `feature/bugfix/chore/docs → develop`, `develop → main` uniquement | Oui |
| `pr-governance / pr-title` | Conventional Commits | Oui |
| `security / gitleaks` | Secrets dans l'historique de la PR | Oui |
| `security / trivy` | Vulnérabilités, secrets et mauvaises configurations du dépôt (sévérité ≥ HIGH) | Oui |
| `security / licenses` | Licences Python et Node conformes à `.github/license-policy.toml` (GPL/AGPL/SSPL refusées) | Oui (à rendre requis) |
| `security / dependency-audit` | pip-audit et `pnpm audit` (high/critical) | Oui (à rendre requis) |
| `security / sast` | Bandit et Semgrep CE | Oui (à rendre requis) |
| `security / codeql (python)` | Analyse CodeQL Python (alertes dans *Code scanning*) | Oui (à rendre requis) |
| `security / codeql (javascript-typescript)` | Analyse CodeQL JS/TS (alertes dans *Code scanning*) | Oui (à rendre requis) |
| `security / dependency-review` | Vulnérabilités ≥ high et licences refusées des dépendances ajoutées par la PR | Oui (à rendre requis) |
| `ci-backend / ci-backend` | Synthèse de la CI backend : ruff (lint + format), mypy strict, pytest avec PostgreSQL, couverture ≥ 80 % de `domain/` et `governance/`, migrations Alembic (dès TS-004). Toujours lancé ; passe aussitôt si la PR ne touche ni `backend/` ni le workflow | Oui (à rendre requis sur `develop` et `main`) |
| `ci-backend / changes`, `ci-backend / backend` | Détection des changements et vérifications détaillées (ne pas les rendre requis : `backend` est ignoré quand le backend ne change pas) | Via `ci-backend` |
| `ci-dashboard / ci-dashboard` | Dashboard : eslint, prettier, tsc, vitest, build (toujours lancé ; réussit vite si la PR ne touche pas le dashboard) | Oui (à rendre requis) |
| `compose-check / compose-check` | Synthèse de la vérification Docker Compose (TS-004) : `config -q`, build des images backend et dashboard sans push, `up --wait` du profil `core` (healthchecks verts, CA1), `alembic downgrade base` puis `upgrade head` dans le conteneur (CA2), PostgreSQL sans port publié (CA3), puis `down -v`. Toujours lancé ; passe aussitôt si la PR ne touche ni la stack (compose, `backend/`, `apps/dashboard/`, workspace pnpm) ni le workflow | Oui (à rendre requis sur `develop` et `main`) |
| `e2e / e2e` | Synthèse du smoke E2E (TS-007) : stack Compose `core` réelle (`AICOS_ENV=test`, fournisseur LLM factice), Playwright Chromium (`apps/e2e`) : `/healthz` de l'API, overview du dashboard servie et voyant l'API ; rapport Playwright en artefact en cas d'échec, puis `down -v`. Toujours lancé ; passe aussitôt si la PR ne touche ni la stack, ni `apps/`, ni le workspace pnpm, ni le workflow. En local : `make up` puis `make e2e` | Oui (à rendre requis sur `develop` et `main`) |
| `release-check / release-check` | Synthèse du dry-run de release multi-arch (TS-009) : images backend et dashboard construites pour `linux/amd64` et `linux/arm64` sur runners natifs, avec SBOM et provenance, **sans push** (même script que `release.yml`). Toujours lancé ; passe aussitôt si la PR ne touche ni `backend/`, ni `apps/dashboard/`, ni le workspace pnpm, ni les fichiers de release | Oui (à rendre requis sur `develop` et `main`) |
| `release-check / changes`, `release-check / build (…)` | Détection des changements et builds par image et architecture (ne pas les rendre requis) | Via `release-check` |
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

Checks de Phase 1 (E0) : tous en place.

### Revues IA et consommation de tokens

Les agents IA consomment le quota de l'abonnement Claude du CEO. Pour le maîtriser :

- Les PR s'ouvrent **en brouillon** (règle ci-dessus) : les brouillons ne sont **pas** revus.
- Les agents tournent **une fois**, quand la PR passe **prête pour revue** (ou à l'ouverture d'une PR non brouillon), **pas à chaque push**.
- Pour une nouvelle revue après des corrections, posez le label **`ai-review`** sur la PR. Il est retiré automatiquement à la fin.
- Les agents tournent sur Sonnet, limités à 20 tours chacun. Suivi de la consommation : `/usage` dans Claude Code.
- Secret `CLAUDE_CODE_OAUTH_TOKEN` : token généré par `claude setup-token` (abonnement Pro ou Max), enregistré dans l'environnement `ai-review` (*Settings → Environments → ai-review → Secrets*, ou `gh secret set CLAUDE_CODE_OAUTH_TOKEN --env ai-review -R MikeCorpTrade/ai-company-os`, coller la valeur à l'invite). Si les agents échouent en quelques millisecondes avec `is_error: true` et un coût de 0 $, le token est refusé : en générer un nouveau.

## Release

Une release se fait en deux temps, par le CEO (ADR-0014, ADR-0019) :

1. Merger la PR `develop → main` en **commit de merge**.
2. Poser un tag SemVer annoté sur la **pointe** de `main` (le commit de merge), puis le pousser :

   ```bash
   git fetch origin && git tag -a v0.1.0 origin/main -m "v0.1.0" && git push origin v0.1.0
   ```

Le tag déclenche [`release.yml`](.github/workflows/release.yml) (TS-009, ADR-0010) :

| Job | Rôle | Permissions |
|---|---|---|
| `guard` | Refuse un tag non SemVer (`vX.Y.Z`, ou `vX.Y.Z-suffixe` pour une pré-release), un tag qui ne pointe pas sur la pointe de `main`, ou une version dont la release existe déjà | `contents: read` |
| `build (…)` | Backend et dashboard, `linux/amd64` (`ubuntu-24.04`) et `linux/arm64` (`ubuntu-24.04-arm`, natif, sans QEMU) ; push par digest sur GHCR, labels OCI, SBOM SPDX, provenance SLSA `mode=max` | `packages: write` |
| `publish` | Index multi-arch `ghcr.io/mikecorptrade/aicos-backend` et `aicos-dashboard`, tagués `X.Y.Z`, et `latest` seulement si c'est la plus haute version stable (`latest` ne recule jamais) ; vérifie les deux plateformes, le SBOM et la provenance | `packages: write` |
| `github-release` | Release GitHub avec notes générées et les 4 SBOM en pièces jointes | `contents: write` |

- Aucun secret : seul `GITHUB_TOKEN`. Aucune action tierce : buildx, GHCR et `gh` en CLI ;
  BuildKit et le scanner SBOM sont épinglés par digest dans
  [`.github/scripts/build-image.sh`](.github/scripts/build-image.sh), script partagé avec le
  dry-run `release-check` des PR.
- L'image dashboard fige `NEXT_PUBLIC_API_URL=http://localhost:8000` (valeur par défaut) : une
  autre origine (VPS, P6) demandera un build dédié.
- **Une release publiée est immuable** : `guard` refuse une version dont la release GitHub existe.
  Si le workflow échoue avant `github-release`, corriger puis relancer le run (les tags d'images
  de cette version, pas encore publiée, sont alors réécrits). Un échec en cours de matrice peut
  laisser des images sans tag (digests orphelins) dans GHCR : inoffensives, supprimables à la main.
- Référencer une image en production par son digest (`image@sha256:…`), pas par `latest`.
- **Aucun secret en `--build-arg`** : la provenance `mode=max` publie les arguments de build. Un
  secret de build passe par `--secret`.
- **Protection (CEO)** : `build`, `publish` et `github-release` tournent dans l'environnement
  GitHub `release`. Le configurer avec un relecteur requis (le CEO) et le limiter aux tags `v*`
  (*Settings → Environments*), et créer un ruleset de tags `v*` réservant la création au CEO
  (mise à jour et suppression interdites).
- Vérifier une image : `docker buildx imagetools inspect ghcr.io/mikecorptrade/aicos-backend:X.Y.Z`
  (ajouter `--format '{{ json .SBOM }}'` ou `'{{ json .Provenance }}'`).

## Definition of Done

Voir [docs/backlog.md](docs/backlog.md#definition-of-done-dod).

## Règles de développement

- Analyser l'existant avant de modifier ; ne pas supprimer de code sans justification.
- Pas de dépendance inutile ; vérifier les licences ([docs/licenses.md](docs/licenses.md)).
- Aucun secret dans le code ; migrations Alembic obligatoires ; tests obligatoires.
- Aucune donnée fictive, aucun bouton inactif, aucun statut simulé.
- Toute décision structurante fait l'objet d'un ADR dans [docs/adr/](docs/adr/).
