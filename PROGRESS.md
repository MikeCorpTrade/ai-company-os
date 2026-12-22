# PROGRESS — AI Company OS

*Dernière mise à jour : 2026-12-22. Fichier mis à jour par la commande `/end-of-day`.*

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

- **TS-011 — Préparation de la machine de dev** : **pas terminée**.
  - Script versionné : `infrastructure/dev/setup-machine.sh` (nettoyage disque, swap zram 4 Go, Docker Engine depuis le dépôt officiel, rotation des logs).
  - Les deux premiers lancements ont échoué : un premier sans terminal (`!`), un second en attendant le verrou apt d'`unattended-upgrades`. Le script attend désormais ce verrou jusqu'à 10 min.
  - Docker n'est pas installé, le swap n'est pas actif. Le nettoyage (étape 1) a probablement été fait.
  - **Disque de 25 Go non extensible** (décision CEO) : le CA1 « ≥ 25 Go libres » est impossible, écart à signaler au PO (cible proposée : ≥ 10 Go libres). 7,2 Go libres en fin de journée.
- **Reste de l'EPIC E0** :
  - en attente de Docker : TS-004 (Compose + PostgreSQL + Alembic), puis TS-007 (E2E) et TS-009 (release multi-arch) ;
  - indépendante de Docker : TS-010 (outillage dev).
- **PR #16** (`docs/TASK-001_cloture-ts-001`, clôture de TS-001) : toujours ouverte, à traiter par le CEO.

## Bugs connus

- Aucun bug applicatif.
- Écarts à signaler au PO :
  1. TS-002…011 n'ont pas de `Canonical ID` dans Notion, et leurs 8 tâches n'ont pas de `TASK-NNN`. La sync ne les suit donc pas : les statuts sont mis à la main par le CEO.
  2. Le CA1 de TS-007 (« login → overview ») dépend d'US-001 (E1). Proposition : un smoke E2E « overview servie, API joignable ».
  3. Le CA1 de TS-011 est irréaliste avec un disque de 25 Go (voir plus haut).
- Petite dette : `TestClient` signale que `httpx` est déprécié (au profit de `httpx2`), et ESLint reste en 9 / TypeScript en 6.0, en attendant que l'écosystème Next suive.

## Prochaine tâche à réaliser

1. **CEO** : dans un terminal séparé, `cd ~/Documents/ai-company-os && git switch docs/TS-011_suivi-20261222 && sudo bash infrastructure/dev/setup-machine.sh`, puis `newgrp docker` (le script arrive sur `develop` avec le merge de cette PR).
2. **CEO** : rendre requis, dans les rulesets de `develop` et `main`, les checks `ci-backend`, `ci-dashboard`, `licenses`, `dependency-audit`, `sast`, `codeql (python)`, `codeql (javascript-typescript)`, `dependency-review`. Ajouter éventuellement la règle « Code scanning results ».
3. **Claude** : compléter TS-011 (`docs/dev-setup.md`, avec les règles d'hygiène disque), puis TS-004 dès que Docker fonctionne, et TS-010 en parallèle.
4. **Claude** : vague 3, TS-007 et TS-009, après le merge de TS-004.
5. **PO / CEO** : `Canonical ID` et `TASK-NNN` des stories E0 dans Notion ; story de suivi pour le durcissement de la chaîne d'approvisionnement (règles Semgrep pnpm/Dependabot exclues, lockfile hashé pour les outils CI `uvx`).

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

**Décisions ouvertes** : fournisseur LLM du MVP (TS-030), licence du repo public, durcissement pnpm et Dependabot (règles Semgrep exclues).
