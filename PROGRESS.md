# PROGRESS — AI Company OS

*Dernière mise à jour : 2027-01-02. Fichier mis à jour par la commande `/end-of-day`.*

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
- **Phase 1 démarrée le 2026-12-22 — EPIC E0 livrée sur `main` le 2026-12-25** (release PR #28). Stories :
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
- **TS-011 — Machine de dev** (PR #22, mergée le 2026-12-24) : Docker 29.10.2, Compose v5.8.1, zram 4 Go zstd, `make` ; `infrastructure/dev/setup-machine.sh`, `docs/dev-setup.md`. CA1 fixé par le PO : au moins 5 Go libres en régime de travail sur le disque de 25 Go, avec 4 Go de swap.
- **TS-007 — Smoke E2E** (PR #26, mergée le 2026-12-24, `Notion: TS-007, TASK-011`) : `apps/e2e` Playwright 1.66.1 (Chromium), check **`e2e`** sur la stack Compose réelle (`/healthz`, overview « API joignable ») ; `AICOS_LLM_PROVIDER=fake` refusé hors `AICOS_ENV=test`. Le CA1 a été réécrit par le PO le 2026-12-24 (dashboard local sans authentification qui voit l'API) : couvert par ce smoke.
- **TS-009 — Release multi-arch** (PR #27, mergée le 2026-12-24) : `release.yml` sur tag `v*` (tag sur la pointe de `main`, release immuable, `latest` monotone, jobs d'écriture dans l'environnement `release`), images `ghcr.io/mikecorptrade/aicos-backend|dashboard` amd64 (natif) + arm64 (runner `ubuntu-24.04-arm`), SBOM SPDX, provenance ; dry-run **`release-check`** sur les PR. Chemin de publication jamais exécuté (premier tag).
- **TS-077 — convention story + tâches** (PR #23, mergée le 2026-12-24, sans suivi Notion sur décision CEO) : une PR de story liste ses `TASK-NNN` dans `Notion:`, qui avancent avec elle. Vérifié en production sur la PR #24 (TS-004, TASK-007 et TASK-008 passés à In Progress, « 3 matched, 0 unmatched »).
- **Outils installés côté utilisateur** : uv 0.14.0 et pnpm 12.30.1 (corepack), dans `~/.local/bin` ; `make` installé par le CEO le 2026-12-24. Rulesets mis à jour par le CEO le 2026-12-24 (checks CI requis).
- **Cadrage livré sur `main`** (releases PR #28, #34, #37 et #39, du 2026-12-25 au 2026-12-26) :
  - PR #31 : authentification (E1) reportée en P1.5, après le MVP ;
  - PR #33 : backlog E2 enrichi, EPIC E34 (UX premium) ajoutée en parallèle ;
  - PR #36 et #38 : TS-014 (garde du mode local, `AICOS_NETWORK_MODE`) **spécifiée, pas développée**.
- **Vague 1 d'E2 et E34** (2026-12-28), livrée sur `main` (releases PR #43 et #47) :
  - **TASK-057 — Audit de l'interface** (PR #40) : [docs/architecture/ui-audit.md](docs/architecture/ui-audit.md).
  - **TS-028 — Modèle Agent** (PR #41, TASK-034 à 037) : domaine `aicos.domain.agents`, migration 0002, version et suppression logique. `model_config_id` reste sans clé étrangère ni écriture possible jusqu'à TS-037. Les tests backend demandent un PostgreSQL local (`backend/README.md`).
  - **TASK-058 — Tokens et thèmes** clair, sombre et système (PR #42, TS-078).
  - **TS-029 — API agents** (PR #44, TASK-038, 072 à 075) : `POST`, `GET` et `PATCH /agents`, `expected_version` obligatoire (409 si périmée), audit en JSON sur la sortie standard.
  - **TASK-059 — Primitives accessibles** avec Base UI (PR #45, TS-078) : 17 composants dans `apps/dashboard/src/components/ui/`, liste et écrans prévus dans le README du dashboard.

- **Vague 2 d'E2 et E34** (2026-12-29), livrée sur `main` (release PR #60) : TS-014 — garde du mode local (PR #52), ADR-0020 et TS-020 — statuts runtime (PR #55 et #57), TASK-060 — shell et navigation (PR #56), TASK-063 — liste et fiche des agents (PR #58, sans l'historique, qui attend TASK-077), TS-035 — instructions versionnées (PR #59).
- **Vague 3 d'E2 et E34** (2026-12-29), livrée sur `main` (release PR #67) :
  - **TS-036 — Permissions** par capacité et Business Unit (PR #62, TASK-050 à 053).
  - **TS-037 — Modèle LLM par agent** et garde de coût (PR #64, TASK-054 à 056) : catalogue vide, budget externe à 0.
  - **TS-034 — Désactivation, réactivation et suppression** (PR #65, TASK-044 et 076). TASK-045 (travail en cours lors d'une désactivation) attend E3 et E4.
  - **TASK-064 — Écrans de gestion des agents** (PR #63 et #66, TS-081) : création, édition, instructions, modèle, permissions et cycle de vie. L'historique des modèles existe dans l'API, pas encore à l'écran.
  - `make up` reconstruit les images (PR #61).
- **Maintenance** (2026-12-31), livrée sur `main` (releases PR #70 et #72) : suivi d'avancement (PR #68 et #71) ; `minimatch` 11.0.31 (PR #69, Dependabot), qui corrige GHSA-p9q2-3w37-w9wr. Ce paquet ne sert qu'à ESLint.
- **Verdict QA d'E2 et E34** (2026-12-31) : `qa:ok` posé sur les PR #61 à #66 après test du CEO sur `develop` ; TASK-044, TASK-050 à 056, TASK-064 et TASK-076 sont Done dans Notion. Contrôle rejoué par Claude le 2026-12-30 : 674 tests backend, 364 tests Vitest, 61 E2E et 30 tests de primitives verts, plus un contrôle de l'API réelle avec arrêt et relance du worker. Dashboard testé hors Docker, faute de disque.
- **Vague 4 (E3, E5, E9)** (2026-12-31 au 2027-01-01), `qa:ok` posé à la demande du CEO le 2027-01-01, release vers `main` : PR #87.
  - **TS-070 — Logs structurés** (PR #75, TASK-138) : JSON, `correlation_id` par requête, secrets masqués.
  - **TS-021 — Machine à états des tâches** (PR #77, TASK-021 et 022) : matrice de l'ADR-0021, migration 0008 (`business_units`, `tasks`, `deliverables`), livrables, relance par le CEO ou par un agent qui a `tasks.retry`. Sans API ni écran.
  - **TASK-141 — Rôle PostgreSQL applicatif** (PR #81) : l'API et le worker se connectent en `aicos_app`, sans DDL ni `DELETE` ; migration 0009, commande `aicos-db-role`. Une installation antérieure doit ajouter `POSTGRES_APP_PASSWORD` à son `.env`.
  - **TS-031 — Contrat LLM et adaptateur OpenAI-compatible** (PR #82, TASK-135) : génération, flux, outils typés, réessais bornés, erreurs normalisées. Aucun fournisseur branché avant TS-030 et TS-032.
  - **TS-022 — Historique des tâches** (PR #84, TASK-023) : table `task_events` en ajout seul (migration 0010), un événement par mutation dans la même transaction. API de lecture en vague 5.
  - **TS-072 — Journal d'audit chaîné** (PR #85, TASK-140) : table `audit_log` (migration 0011) écrite dans la transaction de chaque commande ; `make audit` la vérifie. L'audit a quitté la sortie standard de l'API.
  - **Revues IA** (PR #83) : le workflow donne aux agents le diff complet dans un fichier. Vérifié sur les PR #84 et #85.
- **Vague 5 (E3, E4, E5)**, démarrée le 2027-01-02, pas encore sur `main` :
  - **TS-023 — File des runs** (PR #89, TASK-024) : table `task_runs` (migration 0012), version d'instructions épinglée, prise atomique, demande d'arrêt. Aucun run créé ni pris avant US-022 et TS-040.
  - **TS-024 — Baux et reprise** (PR #90, TASK-025, TASK-026) : bail renouvelé par le heartbeat, reprise après un `kill -9`, trois échecs au plus, échec définitif audité (migration 0013).
  - **US-020 — Création d'une tâche par l'API** (PR #92, TASK-017) : `POST /tasks` avec priorité, échéance, livrable attendu et agent facultatif ; clé d'idempotence obligatoire (migration 0014). Le formulaire (TASK-018) vient en vague 6.

## Fonctionnalités en cours

**Vague 5** : feu vert du CEO le 2027-01-02. File d'exécution, API des tâches, garde des coûts et quotas, sans écran. Plan, ordre des PR et décisions : [docs/vague-5.md](docs/vague-5.md).

**Vague 4** : contrats dans l'[ADR-0021](docs/adr/0021-task-run-llm-audit-contracts.md), précisés par l'[ADR-0023](docs/adr/0023-po-backlog-corrections.md) ; état, questions au PO et plan dans [docs/vague-4.md](docs/vague-4.md). Comparaison des offres LLM gratuites pour TS-030 : [docs/llm-offres-gratuites.md](docs/llm-offres-gratuites.md).

Restes connus d'E2 et E34 (les deux EPICs restent In Progress) :
- **E2** : les 25 tâches sont Done. US-013 et TS-034 n'attendent plus TASK-045 (passée dans E3) ; à accepter par le PO.
- **TASK-063** (E34, PR #58) : ne porte plus l'historique, confié à TASK-142 (après TASK-077). Reste le test du CEO et `qa:ok` sur la PR #58.
- **Reste d'E34** : US-074, US-076, US-077, TS-080, TS-082, TS-083, TS-084, TASK-061, TASK-062 et TASK-065 à 071, non livrés.
- **Acceptation par le PO** (2026-12-31), Done dans Notion : US-010, US-011, US-012, US-014, US-015, US-016, TS-020, TS-028, TS-029, TS-035, TS-036 et TS-037 (E2) ; US-072, US-073, US-075, TS-078, TS-079 et TS-081 (E34) ; TS-014.

## Bugs connus

- Aucun bug applicatif bloquant.
- **Disque de la VM** : 4,4 Go libres le 2027-01-02, au-dessus du seuil d'alerte de 3 Go (cible : 5 Go, TS-011). Nettoyer avant tout build Docker ([dev-setup.md](docs/dev-setup.md)).
- **API sans login** : la garde TS-014 bloque les pages web hostiles, mais tout programme local peut écrire dans l'API, permissions comprises, jusqu'à E1.
- **Textes d'un agent** (profil, instructions, motifs) : ne jamais y saisir de secret. Le masquage ne reconnaît que les formats connus.
- **Permissions (TS-036)** : les Business Units existent en base depuis la migration 0008 (TS-021), à partir des codes déjà utilisés ; aucun écran ne permet d'en ajouter.
- **`ConfirmDialog`** (remarque de la revue IA de la PR #45, non reproduite) : le focus peut se perdre s'il est sur « Annuler » quand l'action démarre. Les écrans d'agents l'utilisent depuis TASK-064 ; leurs tests couvrent le focus après annulation et après succès, pas ce cas précis.
- **Primitives** : 30 tests Chromium, lancés en CI avec la PR #52. Lecteur d'écran, Firefox, Safari et tactile non testés.
- **CSP (TS-012)** : prévoir `style-src-attr 'unsafe-inline'` pour les champs cachés de `Select`, `Checkbox` et `Switch`.
- **Connecteur MCP Notion** : sa requête SQL a renvoyé des `Canonical ID` vides (TS-004, 007, 009, 010) alors que les pages les contiennent depuis le 2026-12-18 (index en retard). La sync de production, qui passe par l'API Notion, n'est pas affectée (vérifié). Claude lit désormais les pages une par une (`notion-fetch`).
- Risques connus (TS-009) : le chemin de publication de `release.yml` (push GHCR, index multi-arch, SBOM, release) n'a jamais tourné, il sera validé au premier tag ; l'image dashboard fige `NEXT_PUBLIC_API_URL=http://localhost:8000` (build dédié à prévoir pour un déploiement, P6).
- **PR Dependabot npm** : leur titre (« Bump … ») échoue au check `pr-title`, qui exige une minuscule ; renommer la PR à la main, ou adapter la règle.
- Petite dette : `TestClient` signale que `httpx` est déprécié (au profit de `httpx2`) ; ESLint reste en 9 et TypeScript en 6.0, en attendant l'écosystème Next.

## Prochaine tâche à réaliser

1. **Claude** : US-021 (lecture des tâches par l'API), puis US-022 ([docs/vague-5.md](docs/vague-5.md)).
2. **PO** : accepter US-013, TS-034 et les stories de la vague 4 (TS-021, TS-022, TS-031, TS-070, TS-072) ; sortir parent et dépendances du CA2 d'US-020 et du CA4 de TS-023 ; répondre aux questions ouvertes de [docs/vague-5.md](docs/vague-5.md).
3. **PO, questions plus anciennes** : critères absents du miroir (US-072 à 077, TS-078 à 084), `responsibilities` dans le CA1 de TS-028, thème présent dans TS-062 et TS-078, rattachement d'un agent à une Business Unit, autres écarts de l'audit d'interface, story de durcissement de la chaîne d'approvisionnement.
4. **À confirmer dans Notion** : statut Done des tâches E0 non nommées par leurs PR (TASK-004, 005, 006, 009, 010). Les stories TS-001 à TS-011 sont Done (vérifié le 2026-12-31).
5. **TS-030** : avant l'activation, confirmer les quotas et les conditions de Cloudflare et de Groq ([liste](docs/llm-offres-gratuites.md)).
6. **CEO, si souhaité** : premier tag `v0.1.0` sur la pointe de `main`, puis paquets GHCR en Public.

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
| 2026-12-26 | TS-014 : mode réseau explicite `AICOS_NETWORK_MODE` (`local` ou `container`), échec au démarrage si absent ou invalide | PR #36, #38 |
| 2026-12-28 | Feu vert pour E2 et E34 en parallèle, un worktree par chantier ; première vague : TS-028 et TASK-057 | Session CEO |
| 2026-12-28 | Primitives d'interface : Base UI (MIT) ; aucune tâche d'E1 pour le moment, la CSP à nonce reste donc dans TS-012 | Session CEO, [audit](docs/architecture/ui-audit.md) |
| 2026-12-28 | Modèle Agent validé : UUID v7, version, suppression logique | Session CEO, PR #41 |
| 2026-12-28 | Audit des mutations dans les logs structurés, en attendant `audit_log` (TS-072) | Session CEO, PR #44 |
| 2026-12-28 | Merges de #40 à #45 par Claude sur demande du CEO | Session CEO |
| 2026-12-29 | TS-014 lancée ; tests navigateur des primitives ajoutés à la CI | Session CEO, PR #52 |
| 2026-12-29 | Arbitrages du PO : TS-020 avant TS-035, activation explicite des instructions, `offline` = absence de heartbeat du worker | PR #51 |
| 2026-12-29 | Claude nommé CTO ; il rédige et valide l'ADR heartbeat de TS-020, approuvé par le CEO | Session CEO |
| 2026-12-29 | Échec terminal : run `failed`, agent `error` ; chaque EPIC est acceptée sur ses propres livrables ; l'interface relève d'E8/E34 | Session CEO (décisions PO) |
| 2026-12-29 | ADR-0020 approuvé : un seul run actif par agent, `offline` après 30 s, 3 tentatives | Session CEO, PR #55 |
| 2026-12-29 | US et TS acceptées à la main dans Notion ; la sync ne clôt que les tâches et les bugs | PR #50, ADR-0016 |
| 2026-12-29 | Permissions : quatre capacités au départ, une Business Unit par attribution, écriture par le CEO seul | Session CEO, TS-036 |
| 2026-12-29 | Catalogue LLM minimal et vide créé dès TS-037, avant E5 ; modèles payants refusés par une constante du code | Session CEO, TS-037 |
| 2026-12-29 | La suppression d'un agent est refusée tant qu'il en supervise d'autres | Session CEO, TS-034 |
| 2026-12-30 | Aucun nouveau développement (E3 compris) sans feu vert du CEO | Session CEO |
| 2026-12-31 | Verdict QA `qa:ok` sur les PR #61 à #66 ; merges de #68, #69 et release #70 par Claude sur demande du CEO | Session CEO |
| 2026-12-31 | Acceptation des stories d'E2 et E34 par le PO ; statuts ✅ reportés dans le miroir par Claude, avec l'accord du CEO | Session CEO |
| 2026-12-31 | Contrats entre E2, E3, E4, E5, E6 et E9 validés par le CEO, avec un rôle PostgreSQL applicatif séparé | ADR-0021 |
| 2026-12-31 | Fournisseur LLM du MVP : Cloudflare Workers AI en principal, Groq en secours ; choix révisable | Session CEO, `docs/llm-offres-gratuites.md` |
| 2026-12-31 | Feu vert pour un démarrage contrôlé de la vague 4 | Session CEO |
| 2026-12-31 | Vague 4 préparée sans code : trois flux au plus, une seule PR avec migration à la fois, E4 en vague 5 | Session CEO, `docs/vague-4.md` |
| 2027-01-01 | Relance par le CEO ou un agent avec `tasks.retry` ; Business Unit `hq` par défaut ; audit avant/après sur une liste de champs ; désactivation en une transaction, TASK-143 annulée | ADR-0023, session CEO |
| 2027-01-02 | Feu vert pour la vague 5, TASK-045 comprise ; parent et dépendances dans US-023 et US-024 ; écrans des tâches en vague 6 | Session CEO, `docs/vague-5.md` |

**Décisions ouvertes** : licence du repo public, durcissement pnpm et Dependabot (règles Semgrep exclues).
