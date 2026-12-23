# PROGRESS — AI Company OS

*Dernière mise à jour : 2026-12-23. Fichier mis à jour par la commande `/end-of-day`.*

## Objectif du projet

Construire **AI Company OS** : un système d'exploitation d'entreprise multi-activités dont les opérations sont réalisées par des agents IA, sous le contrôle stratégique, financier et décisionnel d'un CEO humain. Contraintes :
- budget 0 € et logiciels open source ;
- PostgreSQL comme source de vérité ;
- limites appliquées par le backend ;
- approbation humaine liée au hash de chaque action sensible.

Détails : [docs/architecture/overview.md](docs/architecture/overview.md).

## Fonctionnalités terminées

- **Phase 0 — Conception** (validée le 2026-12-13) : architecture, ADR, sécurité, Cost Guard, hébergement et ARM64, licences, roadmap, backlog E0 à E21.
- **Gouvernance du repo** `MikeCorpTrade/ai-company-os` (public) :
  - rulesets `main` (commit de merge) et `develop` (squash, historique linéaire) ;
  - secret scanning, Dependabot ;
  - actions sur allowlist épinglées par SHA (toutes les actions publiées par GitHub sont autorisées) ;
  - hook local `pre-push`.
- **TS-001** (CI de gouvernance et revue IA), **TS-073** (sync Notion sécurisée, ADR-0014 à 0017), **TS-075** (sync par `Canonical ID`, releases en commit de merge, ADR-0018 et 0019) : livrées.
- **Phase 1 démarrée le 2026-12-22 (EPIC E0)**. Stories mergées dans `develop` (squash) :
  - **TS-002 — Squelette backend** (PR #17) :
    - `backend/` géré par uv, Python 3.13, package `aicos` ;
    - FastAPI `GET /healthz`, worker minimal ;
    - Pydantic Settings, secrets sans valeur par défaut ;
    - ruff, mypy strict, pytest.
  - **TS-003 — Squelette dashboard** (PR #18) :
    - `apps/dashboard` : Next.js 16, React 19, TS strict, Tailwind 4, shadcn/ui, Vitest ;
    - `fetch` limité à `src/lib/api.ts` par ESLint ;
    - en-têtes de sécurité (CSP, `frame-ancestors 'none'`) ;
    - `API_INTERNAL_URL` lue au runtime.
  - **TS-005 — CI backend** (PR #19) : check `ci-backend`, avec ruff, mypy, pytest + Postgres, couverture ≥ 80 % sur `domain/` et `governance/`, et un test Alembic qui s'activera avec TS-004.
  - **TS-006 — CI dashboard** (PR #20) : check `ci-dashboard`, avec eslint, prettier, tsc, vitest et build.
  - **TS-008 — Licences et dépendances** (PR #21) :
    - jobs `licenses`, `dependency-audit`, `sast`, `codeql (python)`, `codeql (javascript-typescript)`, `dependency-review` ;
    - politique dans `.github/license-policy.toml` ;
    - CA1 prouvé : une dépendance GPL fait échouer `licenses`.
  - Les CI ne laissent aucun check requis bloqué « en attente » : elles détectent elles-mêmes les changements (comparaison à la base explicite, vérification complète au moindre doute).
- **Outils installés côté utilisateur** : uv 0.14.0 et pnpm 12.30.1 (corepack), dans `~/.local/bin`.

## Fonctionnalités en cours

Quatre PR prêtes pour revue, tous checks verts, revues IA en cours ; merge par le CEO (ou par Claude sur demande explicite) :
- **PR #22 — TS-011, machine de dev** (`docs/TS-011_suivi-20261222`) : faite le 2026-12-23. Docker 29.10.2, Compose v5.8.1, swap zram actif (7,6 Go lz4 au lieu des 4 Go zstd configurés, sans effet disque), procédure dans `docs/dev-setup.md`, script `infrastructure/dev/setup-machine.sh`. Porte aussi le suivi `PROGRESS.md`.
- **PR #24 — TS-004, Compose + PostgreSQL + Alembic** (`feature/TS-004_compose-postgres-alembic`, `Notion: TS-004, TASK-007, TASK-008`) :
  - `compose.yaml` (profil `core` : db pgvector, migrate, api, worker, dashboard ; `llm-local` et `proxy` réservés), `compose.dev.yaml` (Postgres sur 127.0.0.1:5432), `.env.example` sans valeur par défaut ;
  - Dockerfiles multi-stage non-root, images épinglées par digest, conteneurs en lecture seule, `cap_drop: ALL` ;
  - Alembic (asyncpg, Apache-2.0 ; psycopg écarté car LGPL), migration 0001 réversible (`vector` + `schema_info`) ;
  - CA1, CA2 et CA3 vérifiés en local ; le test des migrations de `ci-backend` est actif.
- **PR #25 — TS-010, outillage dev** (`feature/TS-010_outillage-dev`) : `.pre-commit-config.yaml` (ruff, prettier, gitleaks, hygiène ; épinglés par SHA), `.githooks/pre-commit` et `pre-push` via `core.hooksPath`, `Makefile` (`setup`, `lint`, `typecheck`, `test`, `up`, `down`…).
- **PR #23 — convention story + tâches** (`chore/TS-077_propagation-story-taches`) : test de non-régression et doc. Une PR de story liste ses `TASK-NNN` dans `Notion:`, qui avancent avec elle (comportement existant de la sync). **Vérifié en production** sur la PR #24 : TS-004, TASK-007 et TASK-008 passent de Backlog à In Progress, « 3 matched, 0 unmatched ». **Bloquant Notion** : TS-077 appartient au projet Wealth Quest, donc la sync d'AI Company OS la signale « unmatched » (voir Bugs connus).
- **Reste de l'EPIC E0** : TS-007 (E2E) et TS-009 (release multi-arch), après le merge de TS-004. TS-009 n'utilisera aucune action `docker/*` tierce (buildx, GHCR et SBOM en ligne de commande) : pas de changement d'allowlist.
- **PR #16** (`docs/TASK-001_cloture-ts-001`, clôture de TS-001) : toujours ouverte, à traiter par le CEO.

## Bugs connus

- Aucun bug applicatif.
- **TS-077 « unmatched »** sur la PR #23 : la story est rattachée au projet Wealth Quest dans Notion. Options : (1) le PO ajoute AI Company OS à son `Project` ; (2) une TS dédiée dans AI Company OS (ex. TS-078) ; (3) merger sans suivi Notion. Décision CEO attendue.
- **Connecteur MCP Notion** : sa requête SQL a renvoyé des `Canonical ID` vides (TS-004, 007, 009, 010) alors que les pages les contiennent depuis le 2026-12-18 (index en retard). La sync de production, qui passe par l'API Notion, n'est pas affectée (vérifié). Claude lit désormais les pages une par une (`notion-fetch`).
- Écarts à signaler au PO :
  1. Le CA1 de TS-007 (« login → overview ») dépend d'US-001 (E1). Proposition : un smoke E2E « overview servie, API joignable ».
  2. Le CA1 de TS-011 (« ≥ 25 Go libres ») est irréaliste avec un disque de 25 Go. Cible proposée : ≥ 5 Go libres en régime de travail (5,6 Go libres le 2026-12-23).
- Petite dette : `TestClient` signale que `httpx` est déprécié (au profit de `httpx2`) ; ESLint reste en 9 et TypeScript en 6.0, en attendant l'écosystème Next ; la ligne d'état du `README.md` racine est obsolète.

## Prochaine tâche à réaliser

1. **CEO** : `sudo apt install make` (requis par le `Makefile` de TS-010), puis rouvrir la session pour utiliser docker sans `sg docker`.
2. **CEO** : rendre requis, dans les rulesets de `develop` et `main`, les checks `ci-backend`, `ci-dashboard`, `licenses`, `dependency-audit`, `sast`, `codeql (python)`, `codeql (javascript-typescript)`, `dependency-review` ; ajouter éventuellement « Require code scanning results » (CodeQL).
3. **CEO** : merger, ou demander à Claude de merger, les PR #22, #24 et #25 après les revues IA ; trancher TS-077 pour la PR #23 ; passer à In Review dans Notion les tâches des stories déjà mergées (TASK-004, 005, 006, 009, 010).
4. **Claude** : traiter les retours des revues IA ; après le merge de TS-004, lancer TS-007 (`Notion: TS-007, TASK-011`) et TS-009 en parallèle ; supprimer les worktrees mergés.
5. **PO** : story de suivi pour le durcissement de la chaîne d'approvisionnement (règles Semgrep pnpm/Dependabot exclues, lockfile hashé pour les outils CI `uvx`).

## Dernières décisions techniques

| Date | Décision | Référence |
|---|---|---|
| 2026-12-13 | File de jobs sur PostgreSQL (SKIP LOCKED, baux) | ADR-0004 |
| 2026-12-13 | Backend Python unique (API et worker), client TS généré depuis OpenAPI | ADR-0001 |
| 2026-12-13 | Développement local d'abord, Oracle reporté en P6 | ADR-0010 |
| 2026-12-16 | Notion = backlog produit, `docs/backlog.md` = miroir ; release `develop → main` uniquement | ADR-0014 |
| 2026-12-16 | Secrets en environnements limités à `develop`, workflows `workflow_run` | ADR-0015 |
| 2026-12-17 | PR brouillon dès la branche ; Claude merge seulement sur demande explicite du CEO, PR par PR | ADR-0017 |
| 2026-12-18 | Sync Notion par `Canonical ID` ; releases en commit de merge | ADR-0018, ADR-0019 |
| 2026-12-22 | Feu vert Phase 1 / EPIC E0, parallélisé par sous-agents en worktrees | Session CEO |
| 2026-12-22 | Disque de la VM maintenu à 25 Go ; swap en zram ; builds Docker séquentiels | Session CEO |
| 2026-12-22 | Python 3.13 pour le backend | PR #17 |
| 2026-12-22 | LGPL de `@img/sharp-libvips` acceptée, étendue aux variantes `sharp-win32-*` / `sharp-wasm32` ; 0BSD, Python-2.0, BlueOak-1.0.0, CC0-1.0, CC-BY-4.0 approuvées | PR #18, PR #21, `docs/licenses.md` |
| 2026-12-22 | CI : uniquement des actions publiées par GitHub ; outils (uv, pnpm, Semgrep…) en ligne de commande | PR #19 à #21 |

| 2026-12-23 | PR d'une story : la ligne `Notion:` liste la story et les `TASK-NNN` travaillées, qui avancent ensemble | PR #23, `docs/NOTION_INTEGRATION.md` |
| 2026-12-23 | Driver PostgreSQL `asyncpg` (Apache-2.0) ; psycopg écarté (LGPL) | PR #24 |
| 2026-12-23 | Hooks locaux via `core.hooksPath=.githooks` (pre-commit lancé par `uvx`, pas d'installation globale) | PR #25 |

**Décisions ouvertes** : fournisseur LLM du MVP (TS-030), licence du repo public, durcissement pnpm et Dependabot (règles Semgrep exclues).
