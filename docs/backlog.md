# Backlog — AI Company OS

*Créé le 2026-12-13 (fin de Phase 0).*

> **Miroir du backlog Notion** (ADR-0014, [NOTION_INTEGRATION.md](NOTION_INTEGRATION.md)). Notion fait foi pour les champs produit (priorité, périmètre, critères d'acceptation, statut « Fait »). Claude Code lit ce fichier au lieu de Notion, peut y noter l'avancement technique (🟦, PR #N), mais ne modifie pas les champs produit et ne marque pas une story ✅ (« Done » est posé dans Notion par la sync de release après le verdict QA, ADR-0016). Qui modifie Notion met ce miroir à jour.

## Conventions

| Élément | Règle |
|---|---|
| **EPIC** | `E<n>` : grand ensemble fonctionnel, rattaché à une phase |
| **User story** | `US-NNN` : valeur visible pour le CEO. Format « En tant que… je veux… afin de… » + critères d'acceptation (CA) |
| **Technical story** | `TS-NNN` : travail technique nécessaire (infra, sécurité, moteur) |
| **Bug** | `BUG-NNN` |
| **Branche** | `feature/US-012_titre-court`, `feature/TS-005_ci-backend`, `bugfix/BUG-003_titre` (tirée de `develop`) |
| **Priorité** | MoSCoW : **M**ust, **S**hould, **C**ould, **W**on't (pour l'instant) |
| **Taille** | S (≤ ½ j), M (≤ 2 j), L (≤ 5 j). Une story L doit être découpée si possible |
| **Statut** | ⬜ À faire · 🟦 En cours (« 🟦 PR #N » : livrée côté code, PR ouverte ou mergée, en attente du verdict QA) · ✅ Fait (posé par Notion) |

### Definition of Ready (DoR)

La story a des critères d'acceptation testables, ses dépendances sont livrées et son impact sécurité est identifié.

### Definition of Done (DoD)

- Code, tests unitaires, et tests E2E quand il y a de l'UI.
- CI verte, y compris les scanners de sécurité.
- Revues des agents *review* et *security* traitées.
- Documentation et ADR à jour, migration Alembic si nécessaire.
- Aucune donnée fictive, aucun bouton inactif.
- PR mergée par le CEO, puis story acceptée par le CEO dans Notion.

---

## Vue d'ensemble

| EPIC | Titre | Phase | Stories |
|---|---|---|---|
| E0 | Fondations & DevOps | P0-P1 | TS-001 → TS-011 |
| E1 | Authentification & sécurité de base | P1.5 (post-MVP) | US-001 → US-004, TS-012 → TS-013 |
| E2 | Gestion des agents | P1 | US-010 → US-016, TS-020 |
| E3 | Gestion des tâches | P1 | US-020 → US-026, TS-021 → TS-022 |
| E4 | Moteur d'exécution | P1 | TS-023 → TS-027 |
| E5 | Fournisseurs LLM | P1 | TS-030 → TS-033, US-030 → US-031 |
| E6 | Runtime agent & outils | P1 | TS-040 → TS-043, US-040 → US-042 |
| E7 | Approbations (Human-in-the-loop) | P1 | US-050 → US-052, TS-050 → TS-051 |
| E8 | Dashboard CEO MVP | P1 | US-060 → US-064, TS-060 → TS-062 |
| E9 | Observabilité & audit | P1 | TS-070 → TS-072, US-070 → US-071 |
| E10 | Organisation & hiérarchie | P2 | US-100 → US-104 |
| E11 | Communication inter-agents | P2 | US-110 → US-114, TS-110 |
| E12 | Mémoire d'entreprise | P2 | US-120 → US-124, TS-120 |
| E13 | Projets & notifications | P2 | US-130 → US-134, TS-130 |
| E14 | Business Units & isolation | P3 | US-140 → US-145, TS-140 → TS-141 |
| E15 | Business Launch System | P3 | US-150 → US-154 |
| E16 | AI Hiring System | P3 | US-160 → US-163 |
| E17 | Autonomie & planification | P4 | US-170 → US-174, TS-170 |
| E18 | Sandbox d'exécution | P4 | TS-180 → TS-182 |
| E19 | Finance | P5 | US-190 → US-195 |
| E20 | Cost Guard étendu & routage | P5 | US-200 → US-203, TS-200 |
| E21 | Industrialisation | P6 | TS-210 → TS-218 |

---

# PHASE 0-1 — MVP (détaillé)

## E0 — Fondations & DevOps

### TS-001 — Pipeline de gouvernance et revue IA des PR · M · M · 🟦
Mettre en place `pr-governance.yml` (nom de branche, cible, titre Conventional Commit), `security.yml` (gitleaks, Trivy config) et `ai-review.yml` (deux jobs indépendants *review* et *security* via Claude Code Action, avec des prompts séparés).
- **CA1** : une PR dont le nom de branche est invalide échoue au check `branch-name`.
- **CA2** : une PR `feature/*` qui cible `main` échoue au check `target-branch`.
- **CA3** : sur une PR valide vers `develop`, deux commentaires distincts (review et security) sont postés.
- **CA4** : les workflows n'utilisent que des actions épinglées par SHA, avec des `permissions` minimales, et aucun `pull_request_target`.
- **CA5** : les checks bloquants sont ajoutés comme *required* dans les rulesets de `main` et `develop`.

### TS-002 — Squelette backend Python · M · M · 🟦 PR #17
Projet `backend/` géré avec uv, package `aicos`, points d'entrée `api` et `worker`, configuration Pydantic Settings, ruff, mypy strict, pytest.
- **CA1** : `uv run pytest` passe ; `GET /healthz` répond 200.
- **CA2** : aucune variable secrète n'a de valeur par défaut dans le code.
- *Dépend de* : TS-011.

### TS-003 — Squelette dashboard Next.js · M · M · 🟦 PR #18
`apps/dashboard` avec Next.js (App Router), TypeScript strict, Tailwind, shadcn/ui, ESLint, Prettier et Vitest.
- **CA1** : `pnpm build` et `pnpm test` passent.
- **CA2** : aucun appel réseau autre que l'API backend.

### TS-004 — Docker Compose `core` + PostgreSQL + Alembic · M · M · 🟦 PR #24
`compose.yaml` (profils `core`, `llm-local`, `proxy`), Postgres avec pgvector, Alembic initialisé, `.env.example`.
- **CA1** : `docker compose --profile core up` démarre api, worker, dashboard et db, avec des healthchecks verts.
- **CA2** : `alembic upgrade head` puis `downgrade base` passent.
- **CA3** : Postgres n'est publié sur aucun port de l'hôte hors du mode dev.
- *Dépend de* : TS-002, TS-003.

### TS-005 — CI backend · M · S · 🟦 PR #19
`ci-backend.yml` : ruff (lint + format), mypy, pytest avec un service Postgres, couverture ≥ 80 % sur `domain/` et `governance/`, et un test des migrations.
- **CA1** : le check est requis sur `develop` et `main`.

### TS-006 — CI dashboard · M · S · 🟦 PR #20
`ci-dashboard.yml` : eslint, prettier, tsc, vitest, build.

### TS-007 — Tests E2E · M · M · 🟦 PR #26
`e2e.yml` : stack Compose réelle et Playwright. Un fournisseur LLM factice n'est autorisé **qu'en environnement de test**, et le flag `AICOS_ENV=test` est vérifié au démarrage.
- **CA1** : en développement local, le dashboard s'affiche sans authentification et communique avec l'API ; le healthcheck API répond correctement. Aucun parcours de login n'est requis pour le MVP.
- **Hors périmètre MVP** : le parcours login → overview sera testé dans E1 (P1.5), avant toute exposition réseau ou ouverture multi-utilisateur.

### TS-008 — Contrôle des licences et des dépendances · M · S · 🟦 PR #21
pip-licenses, license-checker, pip-audit, npm audit, Semgrep, Bandit, CodeQL et dependency-review activés dans `security.yml`.
- **CA1** : l'ajout d'une dépendance GPL/AGPL/SSPL fait échouer la CI.

### TS-009 — CD : release et images multi-arch · S · M · 🟦 PR #27
`release.yml` : sur tag `v*`, build buildx amd64 et arm64, push vers GHCR, SBOM et release GitHub.

### TS-010 — Outillage développeur · S · S · 🟦 PR #25
pre-commit (ruff, prettier, gitleaks), hook `pre-push` qui bloque `main` et `develop`, `Makefile` ou `justfile`.

### TS-011 — Préparation de la machine de dev · M · S · 🟦 PR #22
Agrandir le disque de la VM (≥ 40 Go), ajouter 4 Go de swap, installer Docker Engine et le plugin Compose (pas Docker Desktop), uv et pnpm.
- **CA1** : `docker run hello-world` OK ; `df` montre ≥ 25 Go libres.

## E1 — Authentification & sécurité de base (P1.5 — post-MVP)

> **Décision produit :** E1 est reporté après validation du MVP fonctionnel (E0, E2 à E9), puis devient obligatoire avant toute exposition réseau ou ouverture multi-utilisateur. Jusque-là, l'application reste réservée au développement local.

### US-001 — Se connecter au dashboard · M · M · ⬜
En tant que CEO, je veux me connecter avec un mot de passe, afin que personne d'autre ne puisse piloter l'entreprise.
- **CA1** : *étant donné* des identifiants valides, *quand* je me connecte, *alors* une session est créée (cookie `HttpOnly; Secure; SameSite=Strict`) et j'arrive sur l'overview.
- **CA2** : *étant donné* un mauvais mot de passe, *alors* un message générique s'affiche et la tentative est auditée.
- **CA3** : après 5 échecs en 15 min, les tentatives sont temporisées.
- *Dépend de* : TS-004, TS-012, TS-013.

### US-002 — Se déconnecter et expiration de session · M · S · ⬜
En tant que CEO, je veux me déconnecter et que mes sessions expirent, afin de limiter le risque de vol de session.
- **CA1** : la déconnexion invalide la session côté serveur.
- **CA2** : une session inactive pendant 12 h (valeur configurable) est refusée.

### US-003 — Créer le compte CEO par CLI · M · S · ⬜
En tant que CEO, je veux créer mon compte via une commande `aicos create-ceo`, afin qu'aucun compte par défaut n'existe.
- **CA1** : la commande échoue si un CEO existe déjà.
- **CA2** : le mot de passe est saisi de manière interactive, jamais passé en argument.

### US-004 — Activer le TOTP · S · M · ⬜
En tant que CEO, je veux activer la double authentification TOTP, afin de protéger le dashboard avant toute exposition réseau.
- **CA1** : des codes de secours sont générés et ne sont affichés qu'une seule fois.

### TS-012 — CSRF et en-têtes de sécurité · M · S · ⬜
Double-submit CSRF sur toutes les mutations, CSP stricte, HSTS (VPS), `X-Content-Type-Options`, `Referrer-Policy`.

### TS-013 — Rate limiting · M · S · ⬜
Rate limit en mémoire sur le login et les endpoints sensibles, derrière une interface prête pour Valkey.

## E2 — Gestion des agents

### US-010 — Créer un agent · M · M · ⬜
En tant que CEO, je veux créer un agent (nom, avatar, fonction, département, description, responsabilités, objectifs, instructions, modèle, superviseur, niveau), afin d'agrandir l'organisation.
- **CA1** : l'agent est créé avec le statut `offline` tant qu'aucun worker ne l'a pris en charge.
- **CA2** : la création est auditée.
- **CA3** : le budget externe par défaut est de 0 € et l'agent n'a aucun outil par défaut.

### US-011 — Consulter la liste et le profil d'un agent · M · M · ⬜
En tant que CEO, je veux voir les agents et leur profil (missions, instructions, modèle, permissions, historique, statut réel), afin de savoir qui fait quoi.

### US-012 — Modifier un agent · M · S · ⬜
En tant que CEO, je veux modifier les attributs d'un agent, afin d'ajuster son rôle. Chaque modification est auditée (avant/après).

### US-013 — Désactiver ou supprimer un agent · M · S · ⬜
En tant que CEO, je veux désactiver un agent (réversible) ou le supprimer (irréversible), afin de gérer l'effectif.
- **CA1** : la suppression exige une confirmation explicite et conserve l'historique (soft-delete et anonymisation des références).
- **CA2** : les tâches en cours de l'agent passent en `blocked` avec la raison indiquée.

### US-014 — Instructions versionnées · M · M · ⬜
En tant que CEO, je veux que chaque modification des instructions crée une nouvelle version immuable, afin de tracer et de revenir en arrière.
- **CA1** : je peux comparer deux versions et réactiver une version antérieure (ce qui crée une nouvelle version).
- **CA2** : chaque run enregistre la version d'instructions utilisée.

### US-015 — Gérer les permissions d'un agent · M · M · ⬜
En tant que CEO, je veux attribuer des capacités, des outils et des BU à un agent, afin de contrôler ce qu'il peut faire.
- **CA1** : seul un utilisateur humain CEO peut écrire `agent_permissions`. Aucun outil d'agent n'y donne accès (test automatisé).
- **CA2** : toute modification est auditée.

### US-016 — Configurer le modèle d'un agent · M · S · ⬜
En tant que CEO, je veux choisir le fournisseur, le modèle et les paramètres d'un agent, afin d'en changer sans modifier de code.
- **CA1** : un modèle `paid` ne peut pas être sélectionné tant que `paid_providers=false`.

### TS-020 — Machine à états des statuts d'agent · M · M · ⬜
Transitions `idle/thinking/working/waiting/blocked/error/offline`, posées **par le runtime uniquement**, historisées dans `agent_status_events`, avec un heartbeat. `offline` est déterminé par l'absence de heartbeat du worker ou par l'indisponibilité du fournisseur.
- **CA1** : aucun endpoint ne permet de forcer un statut à la main.

## E3 — Gestion des tâches

### TS-021 — Machine à états des tâches · M · M · ⬜
Statuts `backlog → pending → assigned → in_progress → waiting_approval/blocked → completed/failed/cancelled` ; transitions explicites testées de façon exhaustive.
- **CA1** : `completed` est impossible sans livrable ou résultat documenté.

### TS-022 — Historique des tâches · M · S · ⬜
Chaque transition, assignation ou modification produit un `task_event` (acteur, avant/après).

### US-020 — Créer une tâche manuellement · M · S · ⬜
En tant que CEO, je veux créer une tâche (titre, description, priorité, responsable optionnel, livrable attendu), afin de donner du travail à l'organisation.

### US-021 — Voir les tâches · M · M · ⬜
En tant que CEO, je veux une vue liste filtrable et une vue Kanban par statut, afin de suivre l'avancement. *(UI : US-062.)*

### US-022 — Assigner une tâche · M · S · ⬜
En tant que CEO, je veux assigner ou réassigner une tâche à un agent autorisé, afin de répartir le travail.
- **CA1** : l'assignation à un agent qui n'a pas la permission est refusée.

### US-023 — Sous-tâches · M · M · ⬜
En tant que CEO, je veux décomposer une tâche en sous-tâches, afin de structurer le travail. La tâche parente n'est complétée que lorsque toutes ses sous-tâches sont terminées ou annulées.

### US-024 — Dépendances entre tâches · S · M · ⬜
En tant que CEO, je veux déclarer des dépendances, afin qu'une tâche ne démarre pas avant ses prérequis. Les cycles sont refusés.

### US-025 — Valider ou rejeter un résultat · M · S · ⬜
En tant que CEO, je veux valider ou rejeter (avec un commentaire) le livrable d'une tâche, afin de contrôler la qualité. Un rejet renvoie la tâche en `assigned` avec le commentaire joint.

### US-026 — Annuler une tâche · M · S · ⬜
En tant que CEO, je veux annuler une tâche, afin d'arrêter un travail inutile. Le run en cours est interrompu proprement.

## E4 — Moteur d'exécution

### TS-023 — File `task_runs` sur PostgreSQL · M · M · ⬜
Dequeue par `FOR UPDATE SKIP LOCKED`, priorité et ordre FIFO, respect des dépendances. ([ADR-0004](adr/0004-postgres-job-queue.md))

### TS-024 — Baux, heartbeat et reprise · M · M · ⬜
`lease_until` renouvelé ; un bail expiré entraîne une replanification avec backoff ; au-delà de N tentatives, le run passe en `failed` et l'erreur est documentée.
- **CA1** : test d'un `kill -9` du worker pendant un run → reprise sans double exécution des effets de bord.

### TS-025 — Idempotence · M · M · ⬜
Clé d'idempotence sur la création de tâches (y compris automatique) et sur les outils à effet de bord.

### TS-026 — Limites d'exécution · M · M · ⬜
Profondeur de délégation, appels LLM par run, messages par conversation, durée de run, sous-tâches et tokens : appliqués par le backend avec les valeurs de [cost-guard.md](architecture/cost-guard.md).
- **CA1** : un dépassement arrête le run en `blocked` avec la raison, et l'événement est audité.

### TS-027 — LISTEN/NOTIFY · M · S · ⬜
Réveil du worker et diffusion des événements vers le SSE.

## E5 — Fournisseurs LLM

### TS-030 — Choix du fournisseur MVP et revue de licence · M · S · ⬜
Décision CEO : free tier distant (Groq, OpenRouter, Gemini) et/ou modèle Ollama local. Lecture des CGU (usage des données), inscription dans [licenses.md](licenses.md).

### TS-031 — Interface `LLMProvider` et adaptateur OpenAI-compatible · M · M · ⬜
Chat, tool-calling, timeouts, réessais bornés ; mesure des tokens, de la latence, de la RAM et du CPU ; enregistrement dans `llm_calls`.

### TS-032 — Routeur et garde des coûts · M · M · ⬜
Sélection selon l'agent et l'environnement. Un fournisseur `cost_class=paid` est refusé quand `paid_providers=false`, et ses clés ne sont pas chargées.
- **CA1** : test qui démontre le refus d'un fournisseur payant, même configuré.

### TS-033 — Quotas des free tiers · M · M · ⬜
`provider_quotas` : compteurs par minute et par jour ; refus préventif ; l'agent passe en `waiting` (quota).

### US-030 — Configurer les fournisseurs · M · M · ⬜
En tant que CEO, je veux ajouter un fournisseur (URL, clé chiffrée, classe de coût, quotas), afin de brancher des modèles sans toucher au code. Les clés ne sont jamais réaffichées.

### US-031 — Voir la santé des fournisseurs · S · S · ⬜
En tant que CEO, je veux voir si chaque fournisseur est joignable et son quota restant, afin de comprendre pourquoi un agent attend.

## E6 — Runtime agent & outils

### TS-040 — Boucle d'exécution d'agent · M · L · ⬜
Prompt système versionné, contexte de la tâche, appels d'outils validés (schéma strict), arrêt sur livrable, erreur ou limite atteinte.

### TS-041 — Registre d'outils à capacités · M · M · ⬜
Chaque outil déclare sa capacité, son scope de BU, son niveau de risque et s'il exige une approbation. Les vérifications sont faites côté serveur. ([ADR-0008](adr/0008-capability-based-tools.md))

### TS-042 — Outils MVP · M · M · ⬜
`create_subtask`, `post_message`, `write_deliverable`, `search_memory`, `request_approval`.

### TS-043 — Contenu non fiable · M · S · ⬜
Les contenus externes sont encapsulés et étiquetés ; un test d'injection (un document demande un changement de permissions) est refusé.

### US-040 — Soumettre une demande au COO · M · S · ⬜
En tant que CEO, je veux écrire une demande en langage naturel au COO, afin qu'elle soit transformée en travail.

### US-041 — Décomposition et assignation par le COO · M · M · ⬜
En tant que CEO, je veux que le COO décompose ma demande en sous-tâches et les assigne aux agents autorisés, afin que l'organisation exécute sans micro-gestion.
- **CA1** : les sous-tâches respectent les limites (profondeur, nombre).
- **CA2** : chaque sous-tâche a un livrable attendu.

### US-042 — Organisation initiale de 3 agents · M · S · ⬜
En tant que CEO, je veux disposer du COO, du Head of Strategy et du CTO-agent, créés par une migration de données que je peux relire, afin de démarrer avec une organisation utilisable.

## E7 — Approbations (Human-in-the-loop)

### TS-050 — `action_requests` liées au hash · M · M · ⬜
Payload canonique et SHA-256 ; une approbation a une expiration et un usage unique. ([ADR-0006](adr/0006-hash-bound-approvals.md))

### TS-051 — Exécution sous approbation · M · M · ⬜
L'exécuteur recalcule le hash, vérifie l'expiration et consomme l'approbation de manière atomique.
- **CA1** : réutilisation, altération et expiration sont refusées (tests).

### US-050 — Approval Center · M · M · ⬜
En tant que CEO, je veux une boîte de réception des actions à approuver (action précise, justification, demandeur, expiration), afin de décider vite et en connaissance de cause.

### US-051 — Approuver ou rejeter · M · S · ⬜
En tant que CEO, je veux approuver ou rejeter avec un commentaire, afin que l'agent poursuive ou s'adapte. La décision est auditée.

### US-052 — Expiration des approbations · M · S · ⬜
En tant que CEO, je veux que les demandes non traitées expirent, afin qu'aucune approbation ancienne ne soit exécutée hors contexte.

## E8 — Dashboard CEO MVP

### TS-060 — Client API généré · M · S · ⬜
`packages/api-client` généré depuis OpenAPI. La CI vérifie que le client est à jour.

### TS-061 — Client SSE · M · S · ⬜
Abonnement à `/api/events`, invalidation ciblée des données, reconnexion.

### TS-062 — Shell UI · M · M · ⬜
Layout, navigation limitée aux pages MVP, thème, états vide, chargement et erreur. Aucun bouton inactif.

### US-060 — Executive Overview · M · M · ⬜
En tant que CEO, je veux voir l'état réel : agents actifs, missions en cours, terminées et bloquées, approbations en attente, activité récente et alertes, afin de piloter d'un coup d'œil. Toutes les valeurs viennent du backend.

### US-061 — Pages Agents · M · M · ⬜
Liste et profil (US-011), création et édition (US-010, US-012), permissions (US-015).

### US-062 — Pages Tâches · M · M · ⬜
Vues liste et Kanban, création, filtres.

### US-063 — Détail d'une tâche · M · M · ⬜
Description, sous-tâches, dépendances, conversation, runs, livrables, historique, et actions valider, rejeter ou annuler.

### US-064 — Audit Logs · M · S · ⬜
En tant que CEO, je veux consulter et filtrer le journal d'audit, afin de savoir qui a fait quoi.

## E9 — Observabilité & audit

### TS-070 — Logs structurés · M · S · ⬜
structlog JSON, identifiant de corrélation par requête et par run, aucun secret ni contenu sensible dans les logs.

### TS-071 — Health checks · M · S · ⬜
`/healthz` (liveness) et `/readyz` (BDD, worker, fournisseurs), utilisés par les healthchecks Compose.

### TS-072 — Journal d'audit chaîné · M · M · ⬜
`audit_log` append-only (aucun UPDATE ni DELETE accordé au rôle applicatif), chaîné par hash, avec une commande de vérification de la chaîne.

### US-070 — Historique d'exécution · M · S · ⬜
En tant que CEO, je veux voir les runs d'un agent ou d'une tâche (durée, appels LLM, tokens, outils, erreurs), afin de diagnostiquer.

### US-071 — Page santé système · S · S · ⬜
En tant que CEO, je veux voir le CPU, la RAM, l'état du worker et des fournisseurs, afin de dimensionner le matériel.

---

# PHASES 2-6 (niveau story, à affiner avant chaque phase)

## E10 — Organisation & hiérarchie (P2)
| ID | Story | Prio |
|---|---|---|
| US-100 | En tant que CEO, je veux un organigramme interactif (direction, départements, superviseurs) | M |
| US-101 | Je veux créer et modifier des départements | M |
| US-102 | Je veux que la supervision soit effective : un superviseur peut revoir les livrables de ses subordonnés | S |
| US-103 | Je veux que les blocages remontent automatiquement au superviseur puis au COO | M |
| US-104 | Je veux un reporting quotidien du COO (tâches, blocages, quotas) | S |

## E11 — Communication inter-agents (P2)
| ID | Story | Prio |
|---|---|---|
| US-110 | Les agents échangent des messages dans des conversations liées aux tâches | M |
| US-111 | Un agent peut demander une information ou de l'aide à un autre agent autorisé | M |
| US-112 | Un agent peut déléguer une sous-tâche (dans la limite de profondeur) | M |
| US-113 | Un agent peut signaler un blocage (notification au superviseur et au CEO) | M |
| US-114 | Je veux un Communication Center pour lire toutes les conversations | S |
| TS-110 | Anti-boucle : détection de cycles de délégation et de ping-pong, plafonds de messages | M |

## E12 — Mémoire d'entreprise (P2)
| ID | Story | Prio |
|---|---|---|
| US-120 | Les agents enregistrent décisions, procédures et résultats dans la mémoire, au bon niveau (agent, département, BU, global) | M |
| US-121 | Les agents recherchent dans la mémoire en respectant les ACL | M |
| US-122 | Je veux une page Company Memory (recherche, consultation, suppression) | M |
| US-123 | Je veux importer des documents (traités comme non fiables) | S |
| US-124 | Les livrables validés alimentent la mémoire automatiquement | S |
| TS-120 | FTS (`tsvector`, `unaccent`) et mesures de pertinence ; critère objectif de passage à pgvector | M |

## E13 — Projets & notifications (P2)
| ID | Story | Prio |
|---|---|---|
| US-130 | Créer et suivre des projets regroupant des tâches | M |
| US-131 | Vue calendrier des tâches | C |
| US-132 | Centre de notifications (approbations, blocages, échecs) | M |
| US-133 | Notification hors dashboard (e-mail local ou ntfy auto-hébergé), seulement après approbation de la configuration | C |
| US-134 | Outil de fetch web filtré (allowlist, taille max, contenu marqué non fiable) | S |
| TS-130 | Allowlist réseau sortante du worker (proxy de sortie) | M |

## E14 — Business Units & isolation (P3)
| ID | Story | Prio |
|---|---|---|
| US-140 | Créer, modifier, activer, désactiver et archiver une BU (identité, mission, vision, objectifs, budget) | M |
| US-141 | Espace dédié par BU (agents, projets, produits, clients, KPIs) | M |
| US-142 | Autoriser un agent sur plusieurs BU avec des permissions explicites | M |
| US-143 | Produits et clients par BU | S |
| US-144 | KPIs par BU, saisis ou calculés, sans valeurs fictives | S |
| US-145 | Vue consolidée de toutes les BU | M |
| TS-140 | Postgres RLS par `business_unit_id` en défense en profondeur | M |
| TS-141 | Suite de tests d'isolation (aucune fuite inter-BU via l'API, les outils ou la mémoire) | M |

## E15 — Business Launch System (P3)
| ID | Story | Prio |
|---|---|---|
| US-150 | Soumettre une idée d'activité en langage naturel | M |
| US-151 | Le COO orchestre l'étude : marché, concurrents et coûts (Strategy), puis un business plan | M |
| US-152 | Recevoir une proposition structurée : MVP, objectifs, organisation, coûts estimés | M |
| US-153 | Approuver la proposition, ce qui crée la BU, les projets, les agents et les missions (via les approbations) | M |
| US-154 | Aucun engagement financier ni lancement public sans approbation dédiée | M |

## E16 — AI Hiring System (P3)
| ID | Story | Prio |
|---|---|---|
| US-160 | Le COO propose un recrutement (besoin, compétences, poste, responsabilités, permissions, modèle, ressources) | M |
| US-161 | Je compare et j'approuve ou je rejette la proposition | M |
| US-162 | À l'approbation, l'agent est créé avec exactement les permissions approuvées (hash) | M |
| US-163 | Un recrutement ne crée jamais d'accès sensible ni d'abonnement | M |

## E17 — Autonomie & planification (P4)
| ID | Story | Prio |
|---|---|---|
| US-170 | Tâches récurrentes planifiées (scheduler dans le worker) | M |
| US-171 | Objectifs par BU et par agent, avec un suivi | S |
| US-172 | Délégation intelligente (choix de l'agent selon la charge et les compétences) | S |
| US-173 | Détection de problèmes (tâches stagnantes, taux d'échec, quotas) | S |
| US-174 | Rapports périodiques automatiques au CEO | S |
| TS-170 | Interface `WorkflowRunner`, et évaluation de LangGraph pour un workflow pilote | C |

## E18 — Sandbox d'exécution (P4)
| ID | Story | Prio |
|---|---|---|
| TS-180 | Conteneur éphémère rootless, sans réseau, avec CPU, RAM et durée limités (gVisor en option) | M |
| TS-181 | Outil `run_code` pour le CTO-agent, avec seulement des artefacts en sortie | M |
| TS-182 | Tests d'évasion (accès hôte, réseau, fork bomb) | M |

## E19 — Finance (P5)
| ID | Story | Prio |
|---|---|---|
| US-190 | Saisir ou importer des revenus et dépenses réels (CEO uniquement) | M |
| US-191 | Budgets globaux et par BU | M |
| US-192 | Distinguer visuellement réel, prévisionnel et estimé | M |
| US-193 | Coûts IA, infra et outils par BU | S |
| US-194 | Marge et rentabilité par BU | S |
| US-195 | Agent CFO en lecture seule : analyses et recommandations, sans aucune transaction | S |

## E20 — Cost Guard étendu & routage (P5)
| ID | Story | Prio |
|---|---|---|
| US-200 | Workflow complet de `spend_requests` (demande → approbation → exécution humaine) | M |
| US-201 | Ouvrir un budget à une BU ou à un agent de façon contrôlée | S |
| US-202 | Routage de modèles selon le coût, la qualité et le quota | S |
| US-203 | Page Analytics : performances réelles par agent, département et BU | S |
| TS-200 | Alertes de seuil (quota, budget) | M |

## E21 — Industrialisation (P6)
| ID | Story | Prio |
|---|---|---|
| TS-210 | Choix de l'hébergeur de production (réévaluation des free tiers) | M |
| TS-211 | Profil `proxy` : Caddy, TLS, en-têtes | M |
| TS-212 | WireGuard pour l'accès admin ; durcissement SSH et pare-feu | M |
| TS-213 | Sauvegardes chiffrées automatisées hors machine, avec test de restauration | M |
| TS-214 | Prometheus et Grafana (si nécessaire) | C |
| TS-215 | Tests de charge | S |
| TS-216 | Déploiement via un environnement GitHub `production` avec approbation du CEO | M |
| TS-217 | Valkey pour le rate limit distribué et plusieurs instances, si besoin | C |
| TS-218 | Test de démarrage arm64 (QEMU) en CI | M |
