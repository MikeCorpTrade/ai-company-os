# PROGRESS — AI Company OS

*Dernière mise à jour : 2026-12-25. Fichier mis à jour par la commande `/end-of-day`.*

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
- **Phase 1 démarrée le 2026-12-22 — EPIC E0 terminée côté code le 2026-12-24**. Stories mergées dans `develop` (squash) :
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
- **TS-004 — Compose + PostgreSQL + Alembic** (PR #24, mergée le 2026-12-24, `Notion: TS-004, TASK-007, TASK-008`) :
  - `compose.yaml` (profil `core` : db pgvector, migrate, api, worker, dashboard), `compose.dev.yaml` (Postgres sur 127.0.0.1:5432), `.env.example` sans valeur par défaut ;
  - Dockerfiles multi-stage non-root, images épinglées par digest, conteneurs en lecture seule, `cap_drop: ALL` ;
  - Alembic (asyncpg, Apache-2.0), migration 0001 réversible ;
  - nouveau check **`compose-check`** : build, `up --wait` du profil core (CA1), downgrade/upgrade Alembic (CA2), aucun port db publié (CA3).
- **TS-010 — Outillage dev** (PR #25, mergée le 2026-12-24) : `.pre-commit-config.yaml` (ruff, prettier, gitleaks, épinglés par SHA), `.githooks/` via `core.hooksPath`, version de pre-commit unique (`.githooks/pre-commit-version`), `Makefile`.
- **TS-011 — Machine de dev** (PR #22, mergée le 2026-12-24) : Docker 29.10.2, Compose v5.8.1, zram 4 Go zstd, `make` ; `infrastructure/dev/setup-machine.sh`, `docs/dev-setup.md`. CA1 (≥ 25 Go libres) à trancher par le PO.
- **TS-007 — Smoke E2E** (PR #26, mergée le 2026-12-24, `Notion: TS-007, TASK-011`) : `apps/e2e` Playwright 1.66.1 (Chromium), check **`e2e`** sur la stack Compose réelle (`/healthz`, overview « API joignable ») ; `AICOS_LLM_PROVIDER=fake` refusé hors `AICOS_ENV=test`. Le CA1 a été réécrit par le PO le 2026-12-24 (dashboard local sans authentification qui voit l'API) : couvert par ce smoke.
- **TS-009 — Release multi-arch** (PR #27, mergée le 2026-12-24) : `release.yml` sur tag `v*` (tag sur la pointe de `main`, release immuable, `latest` monotone, jobs d'écriture dans l'environnement `release`), images `ghcr.io/mikecorptrade/aicos-backend|dashboard` amd64 (natif) + arm64 (runner `ubuntu-24.04-arm`), SBOM SPDX, provenance ; dry-run **`release-check`** sur les PR. Chemin de publication jamais exécuté (premier tag).
- **TS-077 — convention story + tâches** (PR #23, mergée le 2026-12-24, sans suivi Notion sur décision CEO) : une PR de story liste ses `TASK-NNN` dans `Notion:`, qui avancent avec elle. Vérifié en production sur la PR #24 (TS-004, TASK-007 et TASK-008 passés à In Progress, « 3 matched, 0 unmatched »).
- **Outils installés côté utilisateur** : uv 0.14.0 et pnpm 12.30.1 (corepack), dans `~/.local/bin` ; `make` installé par le CEO le 2026-12-24. Rulesets mis à jour par le CEO le 2026-12-24 (checks CI requis).

## Fonctionnalités en cours

- **PR #28 — release `develop → main` de l'EPIC E0** (ouverte le 2026-12-24, 11 PR livrées #17 à #27) : checks requis verts, merge `develop → main` testé sans conflit. À merger par le CEO en **commit de merge**. Done dans Notion seulement pour les PR portant `qa:ok` (voir Prochaine tâche).
- **PR #31 — report de l'authentification après le MVP** (`docs/TS-007_auth-apres-mvp`, PR du CEO reprise de la #30 après renommage de la branche) : E1 passe en P1.5, CA1 de TS-007 réécrit, `docs/roadmap.md` mis à jour.
- PR #16 fermée sans merge le 2026-12-25 (contenu dépassé ; TS-001 déjà Done dans Notion).

## Bugs connus

- Aucun bug applicatif.
- **Connecteur MCP Notion** : sa requête SQL a renvoyé des `Canonical ID` vides (TS-004, 007, 009, 010) alors que les pages les contiennent depuis le 2026-12-18 (index en retard). La sync de production, qui passe par l'API Notion, n'est pas affectée (vérifié). Claude lit désormais les pages une par une (`notion-fetch`).
- Écart à signaler au PO : le CA1 de TS-011 (« ≥ 25 Go libres ») est irréaliste avec un disque de 25 Go. Cible proposée : ≥ 5 Go libres en régime de travail (5,6 Go libres le 2026-12-23).
- Risques connus (TS-009) : le chemin de publication de `release.yml` (push GHCR, index multi-arch, SBOM, release) n'a jamais tourné, il sera validé au premier tag ; l'image dashboard fige `NEXT_PUBLIC_API_URL=http://localhost:8000` (build dédié à prévoir pour un déploiement, P6).
- Petite dette : `TestClient` signale que `httpx` est déprécié (au profit de `httpx2`) ; ESLint reste en 9 et TypeScript en 6.0, en attendant l'écosystème Next ; la ligne d'état du `README.md` racine est obsolète.

## Prochaine tâche à réaliser

1. **CEO** : poser `qa:ok` sur les PR #17 à #27, puis merger la PR #28 en commit de merge (ADR-0019).
2. **CEO** : passer à Done à la main dans Notion ce que la sync ne peut pas terminer : TASK-004, 005, 006, 009, 010 (non nommées par les PR #17 à #21), puis leurs stories TS-002, 003, 005, 006 ; TS-077 (projet Wealth Quest).
3. **CEO** : rendre requis `compose-check`, `e2e` et `release-check` sur `develop` et `main` ; créer l'environnement `release` (relecteur : CEO, limité aux tags `v*`) et un ruleset de tags `v*` ; vérifier *Workflow permissions*. Puis, si souhaité, premier tag `v0.1.0` sur la pointe de `main` et passage des paquets GHCR en Public.
4. **PO** : trancher l'écart de CA1 de TS-011 (≥ 5 Go proposé) ; **recommandation CTO (revue sécurité de la PR #31)** : avant E7 (approbations), une story « garde du mode local » — API refusant un bind non loopback tant qu'E1 n'est pas livré, validation des en-têtes `Host`/`Origin` (DNS rebinding, CSRF), test CI vérifiant que tous les ports Compose sont liés à `127.0.0.1` ; story de suivi du durcissement de la chaîne d'approvisionnement.
5. **Claude** : après feu vert du CEO, démarrer l'EPIC suivante : **E2 (gestion des agents)**, E1 étant reporté en P1.5 (PR #31).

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
| 2026-12-24 | Claude autorisé à merger #22 à #27 ; #23 mergée sans suivi Notion (TS-077 rattachée à Wealth Quest) | Session CEO |
| 2026-12-24 | Nouveaux checks de synthèse `compose-check`, `e2e`, `release-check` (même schéma `changes` → travail → synthèse `always()`) | PR #24, #26, #27 |
| 2026-12-24 | Release : arm64 natif sur `ubuntu-24.04-arm` (pas de QEMU), aucune action `docker/*`, tag sur la pointe de `main`, release immuable, `latest` monotone, environnement `release` | PR #27, `CONTRIBUTING.md#release` |
| 2026-12-24 | Fournisseur LLM factice (`fake`) autorisé seulement avec `AICOS_ENV=test` | PR #26 |
| 2026-12-24 | Décision produit : authentification (E1) reportée en P1.5, après le MVP fonctionnel et avant toute exposition réseau ; MVP local uniquement | PR #31 (CEO/PO) |

**Décisions ouvertes** : fournisseur LLM du MVP (TS-030), licence du repo public, durcissement pnpm et Dependabot (règles Semgrep exclues).
