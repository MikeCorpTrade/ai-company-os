# Backlog — AI Company OS

*Créé le 2026-12-13 (fin de Phase 0).*

> **Miroir du backlog Notion** (ADR-0014, [NOTION_INTEGRATION.md](NOTION_INTEGRATION.md)). Notion fait foi pour les champs produit (priorité, périmètre, critères d'acceptation, statut « Fait »). Claude Code lit ce fichier au lieu de Notion, peut y noter l'avancement technique (🟦, PR #N), mais ne modifie pas les champs produit et ne marque pas une story ✅ (« Done » d'une US/TS est posé à la main dans Notion après acceptation ; la sync ne clôt que les tâches et les bugs, ADR-0016). Qui modifie Notion met ce miroir à jour.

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
| E2 | Gestion des agents | P1 | US-010 → US-016, TS-020, TS-028, TS-029, TS-034 → TS-037, TASK-031 → TASK-038, TASK-044 → TASK-056, TASK-072 → TASK-076 |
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
| E34 | Expérience utilisateur premium & cockpit opérateur | P1 (en parallèle d'E2, incrémental) | US-072 → US-077, TS-078 → TS-084, TASK-057 → TASK-071 |

---

# PHASE 0-1 — MVP (détaillé)

## E0 — Fondations & DevOps

**Critères de sortie E0**
1. Socle FastAPI, Next.js, PostgreSQL/pgvector et migrations Alembic intégrés.
2. Docker Compose local et configuration d'environnement documentés.
3. Conventions Git et PR, protections de gouvernance opérationnelles.
4. Workflows CI requis verts sur les PR de fondation.
5. Tests backend et frontend, migrations de base reproductibles.
6. Documents d'architecture, d'exploitation et de développement disponibles.
7. PR E0 prévues mergées sur `main` et workflow de release présent.

*Vérification opérationnelle restante, suivie à part* : créer le premier tag `v*` et confirmer la publication effective de l'image Docker. Elle n'a pas encore été exécutée ; le merge du workflow (TS-009) ne la vaut pas.

### TS-001 — Pipeline de gouvernance et revue IA des PR · M · M · ✅
Mettre en place `pr-governance.yml` (nom de branche, cible, titre Conventional Commit), `security.yml` (gitleaks, Trivy config) et `ai-review.yml` (deux jobs indépendants *review* et *security* via Claude Code Action, avec des prompts séparés).
- **CA1** : une PR dont le nom de branche est invalide échoue au check `branch-name`.
- **CA2** : une PR `feature/*` qui cible `main` échoue au check `target-branch`.
- **CA3** : sur une PR valide vers `develop`, deux commentaires distincts (review et security) sont postés.
- **CA4** : les workflows n'utilisent que des actions épinglées par SHA, avec des `permissions` minimales, et aucun `pull_request_target`.
- **CA5** : les checks bloquants sont ajoutés comme *required* dans les rulesets de `main` et `develop`.

### TS-002 — Squelette backend Python · M · M · ✅ PR #17
Projet `backend/` géré avec uv, package `aicos`, points d'entrée `api` et `worker`, configuration Pydantic Settings, ruff, mypy strict, pytest.
- **CA1** : `uv run pytest` passe ; `GET /healthz` répond 200.
- **CA2** : aucune variable secrète n'a de valeur par défaut dans le code.
- *Dépend de* : TS-011.

### TS-003 — Squelette dashboard Next.js · M · M · ✅ PR #18
`apps/dashboard` avec Next.js (App Router), TypeScript strict, Tailwind, shadcn/ui, ESLint, Prettier et Vitest.
- **CA1** : `pnpm build` et `pnpm test` passent.
- **CA2** : aucun appel réseau autre que l'API backend.

### TS-004 — Docker Compose `core` + PostgreSQL + Alembic · M · M · ✅ PR #24
`compose.yaml` (profils `core`, `llm-local`, `proxy`), Postgres avec pgvector, Alembic initialisé, `.env.example`.
- **CA1** : `docker compose --profile core up` démarre api, worker, dashboard et db, avec des healthchecks verts.
- **CA2** : `alembic upgrade head` puis `downgrade base` passent.
- **CA3** : Postgres n'est publié sur aucun port de l'hôte hors du mode dev.
- *Dépend de* : TS-002, TS-003.

### TS-005 — CI backend · M · S · ✅ PR #19
`ci-backend.yml` : ruff (lint + format), mypy, pytest avec un service Postgres, couverture ≥ 80 % sur `domain/` et `governance/`, et un test des migrations.
- **CA1** : le check est requis sur `develop` et `main`.

### TS-006 — CI dashboard · M · S · ✅ PR #20
`ci-dashboard.yml` : eslint, prettier, tsc, vitest, build.

### TS-007 — Tests E2E · M · M · ✅ PR #26
`e2e.yml` : stack Compose réelle et Playwright. Un fournisseur LLM factice n'est autorisé **qu'en environnement de test**, et le flag `AICOS_ENV=test` est vérifié au démarrage.
- **CA1** : en développement local, le dashboard s'affiche sans authentification et communique avec l'API ; le healthcheck API répond correctement. Aucun parcours de login n'est requis pour le MVP.
- **Hors périmètre MVP** : le parcours login → overview sera testé dans E1 (P1.5), avant toute exposition réseau ou ouverture multi-utilisateur.

### TS-008 — Contrôle des licences et des dépendances · M · S · ✅ PR #21
pip-licenses, license-checker, pip-audit, npm audit, Semgrep, Bandit, CodeQL et dependency-review activés dans `security.yml`.
- **CA1** : l'ajout d'une dépendance GPL/AGPL/SSPL fait échouer la CI.

### TS-009 — CD : release et images multi-arch · S · M · ✅ PR #27
`release.yml` : sur tag `v*`, build buildx amd64 et arm64, push vers GHCR, SBOM et release GitHub.

### TS-010 — Outillage développeur · S · S · ✅ PR #25
pre-commit (ruff, prettier, gitleaks), hook `pre-push` qui bloque `main` et `develop`, `Makefile` ou `justfile`.

### TS-011 — Préparation de la machine de dev · M · S · ✅ PR #22
Conserver le disque de la VM à 25 Go avec au moins 5 Go libres en régime de travail, ajouter 4 Go de swap, installer Docker Engine et le plugin Compose (pas Docker Desktop), uv et pnpm.
- **CA1** : `docker run hello-world` OK ; `df` montre ≥ 5 Go libres en régime de travail (cible réaliste sur le disque de 25 Go).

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

### TS-014 — Garde de sécurité du mode local · P1 · 🟦 PR #52

Empêcher toute exposition réseau accidentelle tant que l'authentification E1 n'est pas livrée. Cette story est un prérequis obligatoire avant tout usage hors de la machine locale ; elle ne remplace pas E1.

- **CA1 — Mode réseau explicite :** l'application ne détecte jamais implicitement qu'elle tourne dans un conteneur. Le réglage `AICOS_NETWORK_MODE` accepte uniquement `local` ou `container`. L'image Docker officielle définit explicitement `AICOS_NETWORK_MODE=container`. En mode `container`, un bind non-loopback (par exemple `0.0.0.0`) est autorisé pour le réseau interne ; en mode `local`, seul le loopback est accepté. Si le réglage est absent ou invalide, le démarrage échoue (fail closed).
- **CA2 — Host/Origin :** validation stricte des en-têtes Host et Origin ; rejet des valeurs non approuvées ; origines locales explicitement configurables.
- **CA3 — Compose résolu/CI :** la CI exécute `docker compose config` sur la configuration effective de chaque combinaison de fichiers, profils et surcharges utilisée. Elle échoue si un port applicatif publié ne précise pas une adresse hôte loopback (`127.0.0.1` ou `::1`), si l'adresse est non-loopback, ou si un service applicatif utilise `network_mode: host`. Les ports publiés sans IP explicite sont refusés.
- **CA4 — Défense en profondeur :** aucune configuration par défaut ne permet l'accès distant ; les exceptions sont explicites, documentées et testées.

### TS-012 — CSRF et en-têtes de sécurité · M · S · ⬜
Double-submit CSRF sur toutes les mutations, CSP stricte, HSTS (VPS), `X-Content-Type-Options`, `Referrer-Policy`.

### TS-013 — Rate limiting · M · S · ⬜
Rate limit en mémoire sur le login et les endpoints sensibles, derrière une interface prête pour Valkey.

## E2 — Gestion des agents

> **Objectif :** gérer le profil et le cycle de vie des agents sans implémenter les fonctionnalités qui appartiennent à E3 (tâches), E4 (runs), E5 (fournisseurs/adaptateurs), E6 (runtime/outils) et E8/E34 (UI). E2 fournit les contrats API, les règles métier et le modèle d'autorisation ; les écrans, formulaires, états visuels et interactions relèvent d'E8/E34. L'application reste locale jusqu'à la livraison de E1 et TS-014.

### US-010 — Créer un agent · M · M · ✅
En tant que CEO, je veux créer un agent avec son identité, sa fonction et son rôle, afin d'agrandir l'organisation de façon contrôlée.
- **CA1** : l'API accepte les champs d'identité et de rôle prévus ; le nom est obligatoire, non vide après trim, de longueur maximale bornée et unique selon la règle métier définie ; configuration modèle, superviseur et instructions initiales sont facultatifs selon leur contrat.
- **CA2** : champs requis, longueurs, enums et références validés ; un payload invalide retourne une erreur exploitable, sans création partielle.
- **CA3** : agent créé en état métier `active` ; son statut runtime initial est `offline` jusqu'à prise en charge effective par un worker.
- **CA4** : budget externe initial explicitement persisté à 0 ; permissions et outils initiaux vides.
- **CA5** : création auditée avec acteur, date et champs non sensibles ; aucun secret ni capacité implicite n'est créé.
- *Critères encore ouverts* : CA1, configuration modèle (TS-037) et instructions initiales (TS-035) ; CA4, budget persisté à 0 (TS-037) et permissions vides (TS-036).
- *Hors périmètre* : le formulaire (E8/E34) ; la garde de lancement et l'épinglage de version (TS-023, TS-040), qui ne conditionnent pas la livraison de l'API de création.
- *Clôture* : vérification manuelle de tous les critères. Ni les tâches Done, ni le merge d'une PR documentaire ne valent acceptation.
- *Dépend de* : TS-028, TS-029, TS-035, TS-036, TS-037.

### US-011 — Consulter la liste et le profil d'un agent · M · M · ⬜
En tant que CEO, je veux consulter la liste et le profil détaillé des agents, afin de comprendre leurs responsabilités, leur configuration et leur activité réelle.
- **CA1** : l'API expose une liste paginée avec recherche texte et filtres fonction/département, état métier et statut runtime.
- **CA2** : tri stable et pagination sans doublons.
- **CA3** : l'API expose le profil : identité, rôle, responsabilités, objectifs, superviseur, instructions actives et versions, modèle, permissions, statut runtime et historique disponible.
- **CA4** : agents supprimés exclus par défaut ; filtre historique explicite.
- **CA5** : statuts et métriques issus du backend, jamais simulés.
- **CA6** : le contrat API définit explicitement les réponses chargement, vide, erreur et indisponibilité ; leur présentation relève d'E8/E34.

### US-012 — Modifier un agent · M · S · ✅
En tant que CEO, je veux modifier les attributs éditables d'un agent, afin d'adapter son rôle sans altérer ses données d'exécution ni son historique.
- **CA1** : modification partielle sans écraser les champs omis.
- **CA2** : champs runtime, identifiants, permissions et historique non modifiables par l'API générique.
- **CA3** : validation identique à la création ; conflits de version renvoient 409.
- **CA4** : audit avant/après, acteur et horodatage.
- **CA5** : instructions et modèle passent par leurs opérations dédiées ; mise à jour sans changement utile idempotente.

### US-013 — Désactiver ou supprimer un agent · M · S · ⬜
En tant que CEO, je veux désactiver temporairement ou supprimer logiquement un agent, afin de gérer l'effectif sans perdre la traçabilité.
- **CA1** : désactivation réversible et exclusion des nouvelles assignations.
- **CA2** : réactivation sans redémarrage arbitraire d'un run.
- **CA3** : suppression logique avec confirmation explicite, motif, deleted_at et deleted_by.
- **CA4** : historique et références de tâches conservés ; aucune cascade physique.
- **CA5** : tâches/runs actifs signalés et traités via contrats E3/E4, sans abandon silencieux.
- **CA6** : opérations répétées idempotentes et auditées.

### US-014 — Instructions versionnées · M · M · ✅
En tant que CEO, je veux modifier, comparer, restaurer et activer explicitement les versions d'instructions d'un agent, afin de maîtriser son comportement tout en conservant un historique immuable.
- **CA1** : chaque modification crée une nouvelle version monotone, immuable et identifiable.
- **CA2** : l'API permet de comparer deux versions.
- **CA3** : restaurer une version antérieure crée une nouvelle version avec le contenu repris, sans modifier l'historique et sans l'activer automatiquement.
- **CA4** : l'API permet d'activer explicitement une version existante ; l'activation met à jour la référence active de l'agent sans modifier aucun contenu versionné.
- **CA5** : l'API expose la référence active et l'identifiant immuable exact de la version.
- *Hors périmètre* : le refus de lancement sans version active et l'épinglage de l'identifiant dans chaque run sont des critères de TS-023 (E4) et TS-040 (E6).
- *Dépend de* : TS-028, TS-029, TS-035 ; TS-023 et TS-040 valident le contrat de consommation au niveau run.

### US-015 — Gérer les permissions d'un agent · M · M · ✅
En tant que CEO, je veux accorder et retirer explicitement des capacités, outils et périmètres à un agent.
- **CA1** : agent neuf sans capacité ni outil ; deny-by-default.
- **CA2** : seule l'autorité CEO prévue peut accorder/révoquer ; aucun agent ou outil runtime ne peut écrire les permissions.
- **CA3** : chaque attribution associe une capacité connue à un scope explicite.
- **CA4** : contrôle côté serveur à chaque action ; capacité absente, révoquée ou scope incorrect refusés.
- **CA5** : audit avant/après, acteur, date et motif.
- **CA6** : l'API expose les permissions effectives et les refus pertinents ; leur présentation relève d'E8/E34.

### US-016 — Configurer le modèle d'un agent · M · S · ⬜
En tant que CEO, je veux choisir le fournisseur, le modèle et les paramètres autorisés d'un agent.
- **CA1** : configuration référence un fournisseur/modèle actif du catalogue E5.
- **CA2** : paramètres validés par schéma et bornes documentées.
- **CA3** : modèle payant refusé tant que `paid_providers=false`, même s'il est déjà référencé.
- **CA4** : secrets stockés côté E5, jamais copiés ni renvoyés dans le profil agent.
- **CA5** : changement audité ; runs passés conservent leur configuration effective.
- **CA6** : aucun fallback payant implicite si un fournisseur est absent ou indisponible.

### TS-020 — Machine à états des statuts d'agent · M · M · ✅ PR #57
Machine à états runtime-only : `idle/thinking/working/waiting/blocked/error/offline`, historique `agent_status_events` append-only, heartbeat worker et calcul déterministe de `offline`.
- **CA1** : seuls les statuts `idle`, `thinking`, `working`, `waiting`, `blocked`, `error` et `offline` sont acceptés.
- **CA2** : transitions permises définies dans une matrice ; toute transition illégale est refusée.
- **CA3** : aucun endpoint public ne permet de forcer le statut.
- **CA4** : chaque transition produit un événement `agent_status_events` avec source, timestamp et correlation_id.
- **CA5** : heartbeat du worker absent au-delà du seuil configurable : `offline` est calculé ; la reprise du heartbeat restaure l'état runtime calculé.
- **CA6** : `offline` signifie exclusivement que le worker/runtime ne fournit plus de heartbeat. L'indisponibilité du fournisseur LLM est un signal de santé distinct, qui ne met pas à elle seule l'agent `offline` ; les diagnostics distinguent panne fournisseur et worker arrêté.
- **CA7** : si une panne fournisseur déclenche un retry, le run et l'agent restent `waiting` pendant le backoff. Si l'échec est terminal, le run passe `failed` (état terminal du run) et l'agent `error` (état runtime) jusqu'à la fin du traitement d'échec par le worker, puis `idle` si le worker reste sain. Dans aucun de ces cas l'agent ne passe `offline` sans perte de heartbeat.
- *DoR* : matrice métier proposée par le PO. Avant implémentation, le contrat heartbeat, le seuil et l'intégration worker sont consignés dans un ADR. Claude Code, nommé CTO par le CEO, le rédige et le valide techniquement avec les responsables E4/E6 ; le CEO l'approuve. La DoR n'est satisfaite qu'après cet accord formel.
- *Tests* : transitions autorisées et interdites ; heartbeat avec horloge contrôlée ; aucune mutation manuelle par l'API ; panne fournisseur avec retry, échec terminal et heartbeat maintenu.
- *Dépend de* : TS-028 ; intégration worker E4/E6.

### TS-028 — Modèle de données et persistance des agents · M · M · ✅ PR #41
Définir l'entité Agent, champs, enums, contraintes, relations minimales, timestamps, soft-delete et migrations Alembic.
- **CA1** : table agents avec UUID, nom unique selon la règle documentée, identité, rôle/fonction, description, objectifs, avatar nullable, niveau, supervisor_id nullable, référence model_config, timestamps et soft-delete.
- **CA2** : champs requis/facultatifs et enums validés dans le domaine et en base.
- **CA3** : FK et index status, supervisor_id, deleted_at.
- **CA4** : upgrade/downgrade propres sur DB vide et peuplée.
- **CA5** : aucune clé secrète ni permission implicite dans le profil.
- *Dépend de* : TS-004.

### TS-029 — API de gestion des agents et validation métier · M · M · ✅ PR #44
Endpoints REST CRUD, schémas Pydantic, pagination, filtres, erreurs documentées et audit des mutations.
- **CA1** : POST crée un agent offline et renvoie 201.
- **CA2** : GET liste paginée et GET détail excluent les agents supprimés par défaut.
- **CA3** : PATCH partiel ; erreurs 404/409/422 documentées.
- **CA4** : champs runtime et permissions exclus de l'API CRUD générique.
- **CA5** : mutations auditent acteur, cible et delta sans secret.
- **CA6** : contrat OpenAPI à jour.
- *Dépend de* : TS-028.

### TS-034 — Cycle de vie et suppression contrôlée des agents · M · M · 🟦 PR #65
États métier active/disabled/deleted, règles de transition, soft-delete et intégration des tâches/runs actifs.
- **CA1** : désactivation réversible et blocage de nouvelles assignations.
- **CA2** : suppression logique confirmée et auditée.
- **CA3** : historique conservé.
- **CA4** : tâches/runs actifs signalés et traités via contrats E3/E4.
- **CA5** : opération idempotente.
- *Dépend de* : TS-028, TS-029, TS-020.

### TS-035 — Stockage et versionnement immuable des instructions · M · M · ✅ PR #59
Table `agent_instruction_versions`, numéro, contenu, hash, auteur, date et commentaire ; comparaison et restauration.
- **CA1** : toute modification crée une version monotone immuable.
- **CA2** : API refuse UPDATE/DELETE d'une version existante.
- **CA3** : hash SHA-256 vérifié à la lecture.
- **CA4** : comparaison de deux versions.
- **CA5** : restauration crée une nouvelle version, non active par défaut, dont le contenu reprend une version antérieure.
- **CA6** : un agent peut ne posséder aucune version active ; créer une version ne l'active pas automatiquement ; l'activation est une action explicite et distincte.
- **CA7** : le contrat de données expose la version active et son identifiant immuable. Le contrôle avant exécution et l'épinglage de cette version dans chaque run sont implémentés par E4/E6, consommateurs de ce contrat ; sans version active, E4/E6 refusent le lancement avec une erreur explicite.
- *Tests* : immutabilité, hash, concurrence, comparaison et restauration ; version créée inactive ; activation explicite et changement de référence active ; restauration sans effet sur la référence active.
- *Limites* : l'absence de version active n'empêche ni la création ni la configuration de l'agent. Cette story fournit le stockage immuable, la référence active et l'API d'activation, pas le moteur d'exécution.
- *Dépend de* : TS-028, TS-029 ; E4/E6 pour consommer la référence active, refuser un run sans version active et épingler l'identifiant de version dans chaque run. Ordre recommandé : après TS-020, sans dépendance technique directe.

### TS-036 — Modèle de permissions et contrôle des capacités agent · M · M · ✅ PR #62
Catalogue de capacités/scopes, attribution explicite, deny-by-default, service d'autorisation côté serveur et audit.
- **CA1** : agent neuf = zéro capacité.
- **CA2** : seules les actions CEO autorisées peuvent écrire les permissions.
- **CA3** : agents/outils runtime ne peuvent ni créer ni modifier une permission.
- **CA4** : capacité absente ou scope non couvert refusé côté serveur.
- **CA5** : changements audités avant/après.
- **CA6** : tests d'escalade de privilèges, capacité inconnue, scope incorrect et révocation.
- *Dépend de* : TS-028, TS-029 ; intégration E6.

### TS-037 — Configuration LLM par agent et garde de coût · M · M · ✅ PR #64
Référence de configuration provider/model et paramètres autorisés, validée par le catalogue E5 ; secrets référencés uniquement.
- **CA1** : configuration valide référencée depuis l'agent.
- **CA2** : fournisseur/modèle inconnu ou désactivé refusé.
- **CA3** : `paid` refusé si `paid_providers=false`.
- **CA4** : secrets jamais renvoyés dans API/list/logs.
- **CA5** : paramètres bornés et validés.
- **CA6** : changement audité sans altérer les runs historiques.
- **CA7** : le budget externe initial d'un agent est explicitement initialisé et persisté à 0. Zéro est distinct d'une valeur absente ou null ; aucune dépense n'est autorisée avant qu'une action autorisée définisse un budget positif.
- *Dépend de* : TS-028, TS-029 et contrat E5 (TS-030 à TS-033).

### TASKS E2 — unités opérationnelles

Les tâches sont ordonnées par dépendances. Chaque TASK est limitée à un résultat vérifiable et doit avoir des tests ciblés.

**TS-020 — Statuts runtime**
- TASK-031 : définir l'enum des statuts runtime et la matrice des transitions. CA : statuts et transitions permises documentés ; transitions interdites refusées.
- TASK-032 : créer `agent_status_events` et la persistance des événements. CA : agent_id, ancien/nouveau statut, source, timestamp et correlation_id conservés ; historique append-only.
- TASK-033 : implémenter heartbeat et calcul du statut offline. CA : seuil configurable, tests horloge contrôlée et reprise du heartbeat.

**TS-028 — Modèle Agent**
- TASK-034 : définir le modèle SQLAlchemy Agent et ses enums. CA : champs TS-028 typés, contraintes/relations et sérialisation sans secret.
- TASK-035 : créer la migration Alembic agents et ses index. CA : upgrade/downgrade et index vérifiés sur PostgreSQL.
- TASK-036 : implémenter AgentRepository et les opérations de persistance. CA : create/get/list/update/soft-delete, filtres et transactions.
- TASK-037 : tester le modèle et les migrations Agent. CA : contraintes, FK, unicité, nullabilité, soft-delete et migrations couverts.

**TS-029 — API Agents**
- TASK-038 : définir AgentCreate, AgentUpdate et AgentRead. CA : validation champs requis/protégés ; aucune donnée secrète dans AgentRead.
- TASK-072 : implémenter POST /agents avec validation et audit. CA : 201 nominal, 422 invalide, audit acteur/cible/delta.
- TASK-073 : implémenter GET /agents et GET /agents/{id}. CA : pagination, filtres autorisés, 404 et exclusion des supprimés.
- TASK-074 : implémenter PATCH /agents/{id} et règles de champs modifiables. CA : patch partiel, champs protégés exclus, 404/409/422, audit.
- TASK-075 : documenter OpenAPI et tester les contrats de l'API agents. CA : tests Postgres nominal/erreurs/pagination/audit/champs interdits ; OpenAPI à jour.

**TS-034 — Cycle de vie**
- TASK-076 : implémenter activation, désactivation et réactivation. CA : désactivé non assignable ; réactivation sans perte d'historique.
- TASK-044 : implémenter suppression logique avec confirmation et motif. CA : confirmation, deleted_at/deleted_by/reason, idempotence.
- TASK-045 : gérer tâches et runs actifs lors d'une désactivation/suppression. CA : détection et transmission au contrat E3/E4 ; aucun abandon silencieux.

**TS-035 — Instructions**
- TASK-046 : créer agent_instruction_versions et la migration associée. CA : numéro, contenu, hash, auteur, date, commentaire et FK agent ; sur l'agent, référence nullable vers la version active (FK vers `agent_instruction_versions`) ; absence de version active autorisée ; migration réversible.
- TASK-047 : implémenter création immuable et lecture des versions. CA : version suivante, UPDATE/DELETE refusés, hash SHA-256 vérifié à la lecture ; action/API explicite et journalisée pour activer une version existante appartenant à l'agent ; créer une version ne l'active jamais.
- TASK-048 : implémenter comparaison et restauration des instructions. CA : comparaison de deux versions ; restauration = nouvelle version inactive, sans altérer l'ancienne ni changer la référence active ; activation éventuelle séparée.
- TASK-049 : tester concurrence, immutabilité et intégrité des versions. CA : numérotation monotone, pas de perte concurrente, hash et restauration sans mutation de l'historique ; création inactive par défaut ; activation explicite et changement de référence active ; création et restauration ne modifient jamais implicitement la référence active. Aucun test au niveau run : la version consommée par un run relève de TS-023 et TS-040.

**TS-036 — Permissions**
- TASK-050 : définir le catalogue des capacités, scopes et règles deny-by-default. CA : identifiants stables, description, scope, risque ; zéro capacité par défaut.
- TASK-051 : créer les tables d'attribution et révocation des permissions. CA : agent/capacité/scope explicites ; acteur, dates et historique.
- TASK-052 : implémenter le service d'autorisation côté serveur. CA : capacité, scope et statut vérifiés ; refus par défaut ; écriture inaccessible aux outils.
- TASK-053 : tester les escalades de privilèges et l'audit des permissions. CA : auto-attribution, payload falsifié, capacité inconnue, scope et révocation testés.

**TS-037 — Configuration modèle**
- TASK-054 : définir AgentModelConfig et le contrat de catalogue fournisseur. CA : provider/model et secret par ID, aucun secret copié dans l'agent ; paramètres typés ; budget externe initial persisté explicitement à 0, distinct de null ou absent.
- TASK-055 : valider modèle, disponibilité fournisseur et politique paid_providers. CA : modèle absent/inactif refusé ; paid refusé si flag false ; aucun fallback payant.
- TASK-056 : protéger les secrets et tester l'historique de configuration modèle. CA : secrets masqués ; changement audité ; runs historiques inchangés.

**Ordre de réalisation recommandé**

TS-028 → TS-029 → TS-020 → TS-035 → TS-036 → TS-037 → TS-034. TS-020 précède TS-035 dans l'ordre de livraison, sans dépendance technique directe entre les deux.

1. TS-028 / TASK-034 à TASK-037 : socle de données.
2. TS-029 / TASK-038 et TASK-072 à TASK-075 : API et validations.
3. TS-020 / TASK-031 à TASK-033 : statuts runtime, après approbation de l'ADR exigé par sa DoR.
4. TS-035 / TASK-046 à TASK-049 : instructions versionnées.
5. TS-036 / TASK-050 à TASK-053 : permissions (revue sécurité obligatoire).
6. TS-037 / TASK-054 à TASK-056 : configuration modèle, après accord sur le contrat E5.
7. TS-034 / TASK-076 et TASK-044 à TASK-045 : cycle de vie, après contrats E3/E4.

**Definition of Ready E2**
- Contrats de dépendances E3/E4/E5/E6 identifiés et versionnés.
- Critères d'acceptation testables ; impact sécurité identifié.
- Une TASK peut être confiée isolément avec résultat et tests attendus.

**Definition of Done E2**
- Les 7 US (US-010 à US-016) et les 7 TS (TS-020, TS-028, TS-029, TS-034 à TS-037) sont acceptées manuellement par le PO/CEO, après vérification de tous leurs critères relevant d'E2. Des tâches terminées ne valent pas acceptation.
- Les 26 TASK sont terminées : TASK-031 à TASK-038, TASK-044 à TASK-056 et TASK-072 à TASK-076. TASK-039 à TASK-043 sont des identifiants historiques d'un autre périmètre, non comptés dans E2.
- Migrations réversibles, API OpenAPI documentée, audit présent.
- Aucun outil/agent ne peut s'auto-attribuer des permissions.
- Statuts runtime produits uniquement par le worker.
- Instructions immuables, versionnées et activées explicitement ; référence active exposée.
- Configuration modèle et budget externe initial à 0 persistés ; paid guard testé.
- Tests backend, sécurité et intégration des contrats E2 verts ; documentation synchronisée.
- Contrats d'intégration E3/E4/E5/E6 documentés et validés avec leurs responsables.

**Clôture E2** : E2 est acceptée sur ses propres livrables. La livraison complète d'E3, E4, E5 et E6 n'est pas une condition de clôture, et la DoD d'E2 n'exige aucun test d'interface (E8/E34).


## E34 — Expérience utilisateur premium & cockpit opérateur

> **Objectif :** livrer progressivement une expérience desktop-first premium, avec thèmes clair et sombre de premier rang, navigation cohérente et cockpit opérateur. E34 est piloté dans Notion sous l'identifiant canonique **E34**. Notion reste la source de vérité ; ce tableau est son miroir technique. **E8 conserve la propriété fonctionnelle du MVP UI** (contenu métier, parcours minimum, intégration API/SSE et critères de disponibilité) ; E34 apporte le système visuel, le shell UX et la montée en qualité des mêmes surfaces, sans créer de seconde implémentation des écrans E8. E34 ne modifie pas les frontières backend/runtime d'E2.

### User stories

- **US-072 — Fondations visuelles et thèmes · ✅ :** tokens sémantiques, thèmes clair/sombre et préférences persistées.
- **US-073 — Navigation et shell applicatif · ✅ :** structure desktop-first, navigation et états globaux cohérents.
  - Navigation progressive vers Overview, Agents, Workflows, Tasks, Activity, Analytics et Settings : seules les destinations réellement livrées et routables sont affichées et activées. Chaque entrée est ajoutée avec la livraison de son écran (ex. Agents après TASK-063).
  - Aucun lien mort ni placeholder trompeur : aucune entrée visible ne mène vers une page inexistante, vide ou non implémentée.
  - Shell responsive ; route active identifiable ; navigation clavier ; gestion des erreurs et des pages inconnues ; changement de route sans rechargement global.
- **US-074 — Cockpit Overview :** synthèse opérationnelle issue des données réelles du backend.
- **US-075 — Expérience de gestion des agents · ✅ :** liste, détail, création, édition et actions sûres.
- **US-076 — Tâches et workflows :** vues de suivi, détail et interactions d'exécution.
- **US-077 — Activité, analytics et paramètres :** flux d'activité, coûts/usage et préférences.

### Technical stories et tâches

| TS | Périmètre | Tâches principales |
|---|---|---|
| TS-078 ✅ | Design tokens, composants et thèmes | TASK-057 audit UI (🟦 PR #40) ; TASK-058 tokens/thèmes (🟦 PR #42) ; TASK-059 primitives accessibles (🟦 PR #45) |
| TS-079 ✅ | Shell applicatif et navigation | TASK-060 (🟦 PR #56) |
| TS-080 | Composition Overview et données de synthèse | TASK-061 à TASK-062 |
| TS-081 ✅ | Interfaces de gestion des agents | TASK-063 (🟦 PR #58) ; TASK-064 (🟦 PR #63, #66) |
| TS-082 | Tâches, workflows et interactions d'exécution | TASK-065 à TASK-066 |
| TS-083 | Activity, analytics et visualisations | TASK-067 à TASK-068 ; TASK-071 pour Settings |
| TS-084 | Qualité UI, accessibilité et performance | TASK-069 tests/accessibilité CI ; TASK-070 mesures/optimisations |

**TS-079 — critères** : navigation clavier complète ; routes livrées accessibles et route active indiquée ; shell non rechargé entièrement à chaque navigation ; menu adapté desktop/tablette ; tests limités aux routes livrées et routables à chaque étape ; aucune destination non livrée ni lien mort présenté comme accessible.

**TASK-060 — critères** : shell global, navigation, route active, page 404 et responsive tablette implémentés ; accès clavier vérifié. Les tests couvrent uniquement les routes livrées et routables à cette étape (notamment Overview) et les liens de navigation visibles. Aucune route non livrée n'apparaît comme accessible ni ne produit de lien mort.
*Dépend de* : TS-079, audit des routes et composants existants. Les API métier ne sont requises que pour les vues qui en dépendent. E1 et TS-014 sont obligatoires avant toute exposition distante, mais ne bloquent ni le développement ni l'usage strictement local.

### Frontière de responsabilité E8 / E34

- **E8 est propriétaire des fonctionnalités UI MVP** : US-060 Overview, US-061 Agents, US-062/063 Tasks et US-064 Audit Logs, ainsi que des contrats API/SSE minimums TS-060/TS-061.
- **E34 est propriétaire de la qualité d'expérience transverse** : tokens, thèmes, composants, navigation/shell, responsive desktop/tablette/mobile, accessibilité, performance et cohérence visuelle. TS-079 fait évoluer le shell minimal E8/TS-062 ; il ne crée pas un second shell.
- **Correspondance sans duplication :** US-074 affine l'Overview E8/US-060 ; US-075 affine les pages Agents E8/US-061 ; US-076 affine les vues Tasks E8/US-062/US-063. Ces stories E34 ajoutent des critères UX et ne recréent ni les règles métier, ni les endpoints, ni les parcours fonctionnels déjà livrés par E8.
- **US-077** étend le journal d'audit minimum E8/US-064 vers un Activity feed et ajoute Analytics/Settings ; ces extensions ne sont pas des doublons du périmètre MVP E8.
- **Règle d'implémentation :** réutiliser les pages, composants, routes et contrats existants ; toute évolution de contrat API est portée par l'Epic backend concerné et validée avant consommation par l'UI.

### Stratégie de parallélisation E2 / E34

- **Voie E2 backend :** commencer par TS-028 (modèle et migrations), puis TS-029 (API). TS-020 peut avancer en analyse de contrats sans redéfinir le modèle Agent ; TS-034 à TS-037 suivent leurs dépendances métier et de sécurité.
- **Voie E34 fondations :** TASK-057 et TS-078 auditent l'UI existante et définissent les tokens/primitives sans modifier les contrats backend. TS-079 fait évoluer le shell E8 existant ; il ne doit pas introduire une navigation ou un layout concurrent.
- **Voie E34 écrans :** préparer les contrats de lecture, états de chargement/erreur/vide et mocks typés ; brancher les écrans sur les endpoints réels après validation de TS-029. Aucun état métier/runtime ne doit être simulé en production.
- **Travail parallèle autorisé :** E2 et les fondations E34 peuvent progresser simultanément. Les écrans Agents dépendent des contrats API E2 ; les écrans Tasks/Workflows dépendent des contrats E3/E4 et doivent rester sur des adaptateurs/mocks de développement clairement isolés jusque-là.
- **Intégration :** isoler les worktrees/branches par agent et attribuer un propriétaire par fichier partagé. Pas de modification concurrente des composants shell, tokens ou contrats API.
- **Garde-fous :** API backend autoritaire pour validation, permissions, quotas, budgets et statuts ; aucun secret dans le navigateur ; aucun accès distant ou multi-utilisateur avant E1 et TS-014. E34 n'autorise ni migration Supabase ni remplacement de la stack.

### Ordre recommandé

1. E2 : TS-028 puis TS-029 (socle de données et API).
2. E34 : TASK-057, TS-078 et TS-079 (audit, système visuel, shell), en parallèle du socle E2.
3. E2 : TS-020, puis TS-035, TS-036 et TS-037 ; enfin TS-034, après les contrats E3/E4.
4. E34 : TS-080 à TS-083, avec branchement progressif aux contrats backend disponibles.
5. E34 : TS-084 en transversal, avec tests d'accessibilité et mesures de performance avant acceptation.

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
- **CA1** : dequeue atomique via `FOR UPDATE SKIP LOCKED` ; priorité et ordre FIFO respectés.
- **CA2** : au moment d'accepter un run, E4 vérifie qu'une version d'instructions active existe pour l'agent ; sinon le run est refusé avec une erreur explicite et aucun run exécutable n'est créé.
- **CA3** : l'identifiant immuable exact de la version active est copié dans le run et sert de référence pour toute son exécution ; une activation ultérieure ne change pas la version épinglée.
- **CA4** : dépendances et idempotence respectées.
- *Dépend de* : TS-035 (référence active et identifiant immuable) ; contrat d'intégration E2/E4/E6.

### TS-024 — Baux, heartbeat et reprise · M · M · ⬜
Baux PostgreSQL avec `lease_until` renouvelé par heartbeat, détection d'expiration, réattribution atomique, backoff exponentiel borné, compteur de tentatives et état terminal `failed` après épuisement.
- **CA1** : chaque run en cours possède un bail avec `lease_until` et un worker propriétaire identifiable.
- **CA2** : le worker renouvelle le bail à intervalle défini ; un bail expiré est détecté au-delà d'une marge de tolérance documentée.
- **CA3** : un run dont le bail expire peut être réattribué atomiquement à un worker, sans deux propriétaires actifs simultanés.
- **CA4** : la reprise applique un backoff configurable et borné ; les tentatives sont comptabilisées de façon persistante.
- **CA5** : après le nombre maximal de tentatives, le run passe à l'état terminal `failed`, avec code et message d'erreur exploitables et audit.
- **CA6** : les effets de bord sont protégés par idempotence ou déduplication ; la reprise après crash ne produit pas de double effet.
- **CA7** : les transitions runtime de l'agent respectent TS-020 ; l'agent ne passe `offline` que sur absence de heartbeat du worker au-delà du seuil, jamais sur une panne du fournisseur LLM.
- *DoR* : contrat de bail, fréquence de heartbeat, marge d'expiration, backoff, nombre maximal de tentatives et garanties d'idempotence définis avec E4/E6 ; états run et agent alignés avec TS-020.
- *Tests* : renouvellement, expiration, réattribution concurrente, `kill -9` du worker, backoff, tentatives maximales, passage à `failed`, absence de double effet, reprise du heartbeat, panne LLM distincte d'`offline`.
- *Dépend de* : TS-023 (persistance des runs), TS-020 (états runtime).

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
- **CA1** : le runtime charge la version d'instructions par l'identifiant immuable épinglé dans le run ; il ne relit pas la référence active de l'agent pendant l'exécution.
- **CA2** : si l'identifiant épinglé est absent ou invalide, le run est refusé ou échoue explicitement, sans substituer une autre version.
- **CA3** : prompt système, contexte de tâche et appels d'outils validés (schéma strict) sont assemblés ; arrêt sur livrable, erreur ou limite atteinte.
- **CA4** : un changement de version active pendant un run n'altère pas le contexte de ce run.
- *Dépend de* : TS-023 (version épinglée), TS-035 (stockage immuable et référence active) ; contrat E2/E4.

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

## Stories transversales (sans EPIC)

Outillage commun à AI Company OS et Wealth Quest, volontairement rattaché à aucune EPIC fonctionnelle.

### TS-075 — Identifiants canoniques et synchronisation GitHub ↔ Notion fiable
Résolution des enregistrements par `Canonical ID` dans le projet concerné, statuts terminaux propres à chaque base ([ADR-0018](adr/0018-canonical-id-and-per-database-statuses.md)). Statut Notion : Done.

### TS-085 — Séparer livraison technique et acceptation métier dans la sync Notion · M · S · 🟦 PR #50
- **CA1** : une tâche nommée par une PR `qa:ok` et incluse dans une release `develop → main` passe à Done.
- **CA2** : une US ou TS ne passe jamais automatiquement à Done, avec ou sans tâches, même si toutes ses tâches sont Done.
- **CA3** : les US/TS restent ouvertes jusqu'à validation explicite de tous leurs critères par le PO/CEO dans Notion.
- **CA4** : les bugs conservent la clôture automatique QA + release (Closed).
- **CA5** : tests automatisés : stories avec et sans tâches, tâches toutes Done, fermeture des bugs.
- **CA6** : docs d'intégration et ADR alignés ; scripts synchronisés dans les deux dépôts.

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
