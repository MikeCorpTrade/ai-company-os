# Backlog — AI Company OS

*Créé le 2026-12-13 (fin de Phase 0).*

> **Miroir du backlog Notion** (ADR-0014, [NOTION_INTEGRATION.md](NOTION_INTEGRATION.md)). Notion fait foi pour les champs produit (priorité, périmètre, critères d'acceptation, statut « Fait »). Claude Code lit ce fichier au lieu de Notion, peut y noter l'avancement technique (🟦, PR #N), mais ne modifie pas les champs produit et ne marque pas une story ✅ (« Done » d'une US/TS est posé à la main dans Notion après acceptation ; la sync ne clôt que les tâches et les bugs, ADR-0016). Qui modifie Notion met ce miroir à jour.

## Corrections PO — 2027-01-01

Les règles ci-dessous sont les décisions PO courantes et prévalent sur toute formulation antérieure contradictoire de ce miroir. Référence : [ADR-0023](adr/0023-po-backlog-corrections.md).

- **TS-021** : CEO toujours autorisé à relancer une tâche `failed`; agent autorisé uniquement avec `tasks.retry` sur la BU de la tâche. Même tâche → `pending`; acteur, motif, date, numéro de relance tracés ; aucun retry implicite ; nouveau run créé par E4 en Vague 5. BU facultative à la saisie, défaut `hq`, obligatoire en base ; accès/isolation côté serveur.
- **TS-034 / US-013 / TASK-045** : transaction commune E2/E3/E4 ; E2 écrit état/auteur/date/motif et bloque les nouvelles assignations ; E3 passe `assigned` et `in_progress` à `blocked` (pas `waiting_approval`) ; E4 enregistre la demande d'arrêt durable des runs non terminés, traitée par le worker. Échec d'une étape = rollback total ; répétition sans effet. TASK-143 est annulée/Blocked.
- **TS-022 / TASK-023** : événements pour les mutations existantes à la livraison (création, assignation, statut, livrable, validation, rejet, annulation, relance). Toute mutation future écrit son événement dans sa propre story.
- **TASK-141** : runtime non-superuser, non-owner, sans DDL ; SELECT/INSERT uniquement sur `agent_status_events`. TS-022 et TS-072 appliquent/testent la même règle sur leurs tables ; script de migration des bases existantes.
- **TS-031 / TASK-135** : faux fournisseur uniquement avec `AICOS_ENV=test`, refusé partout ailleurs. L'interface transmet les définitions d'outils et renvoie les appels demandés typés/validés par schéma ; E6 exécute les outils.
- **TS-032 / TASK-136** : `llm_calls` créée après TS-023, sans contenu des messages.
- **TS-072 / TASK-140** : before/after conservés pour état, niveau, département, superviseur, budget, modèle/réglages, capacité, BU et identifiant de version ; pour nom, poste, description, responsabilités, objectifs et avatar, nom du champ seulement. Troncature détectée par checkpoint (numéro/hash) hors base.
- **US-012 CA4** : audit avant/après, acteur et horodatage ; restriction des valeurs portée par TASK-140.
- **TASK-063 / TASK-142** : TASK-063 sans historique ni dépendance TASK-077. TASK-142 porte tout l'affichage de l'historique et ses états, reliée à US-070 et TS-083.
- **US-021** : TASK-144 porte l'API de lecture des tâches.
- **US-022 à US-026** : dépendances, DoR et DoD renseignées ; US-025 CA2 CEO-only.
- **TASK-028** : un dépassement passe le run à `failed`.
- **TS-027** : stratégie de tests renseignée.
- **TS-041 à TS-043 et TS-050 à TS-051** : critères, DoR, DoD et tests renseignés ; Canonical IDs conservés.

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
| E2 | Gestion des agents | P1 | US-010 → US-016, TS-020, TS-028, TS-029, TS-034 → TS-037, TASK-031 → TASK-038, TASK-044, TASK-046 → TASK-056, TASK-072 → TASK-076 |
| E3 | Gestion des tâches | P1 | US-020 → US-026, TS-021 → TS-022, TASK-017, TASK-021 → TASK-023, TASK-045, TASK-130 → TASK-134, TASK-144 |
| E4 | Moteur d'exécution | P1 | TS-023 → TS-027, TASK-024 → TASK-030 |
| E5 | Fournisseurs LLM | P1 | TS-030 → TS-033, US-030 → US-031, TASK-135 → TASK-137 |
| E6 | Runtime agent & outils | P1 | TS-040 → TS-043, US-040 → US-042 |
| E7 | Approbations (Human-in-the-loop) | P1 | US-050 → US-052, TS-050 → TS-051 |
| E8 | Dashboard CEO MVP | P1 | US-060 → US-064, TS-060 → TS-062 |
| E9 | Observabilité & audit | P1 | TS-070 → TS-072, US-070 → US-071, TASK-077, TASK-138 → TASK-140 |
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

### TS-014 — Garde de sécurité du mode local · P1 · ✅ PR #52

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

### US-011 — Consulter la liste et le profil d'un agent · M · M · ✅
En tant que CEO, je veux consulter la liste et le profil détaillé des agents, afin de comprendre leurs responsabilités, leur configuration et leur activité réelle.
- **CA1** : l'API expose une liste paginée avec recherche texte et filtres fonction/département, état métier et statut runtime.
- **CA2** : tri stable et pagination sans doublons entre pages.
- **CA3** : l'API expose le profil agent : identité, rôle, responsabilités, objectifs, superviseur, instructions actives et versions, modèle, permissions et statut runtime. Les références aux événements persistés de cycle de vie/statut (`agent_status_events`) sont rattachées à l'historique unifié porté par TASK-077 (E9) ; US-011 ne requiert pas de construire ni d'agréger cette timeline.
- **CA4** : agents supprimés exclus par défaut ; filtre explicite pour historique si autorisé.
- **CA5** : statuts et métriques exposés proviennent du backend, jamais de valeurs simulées.
- **CA6** : le contrat API définit explicitement les réponses chargement, vide, erreur et indisponibilité ; leur présentation UI relève d'E8/E34.
- *Dépend de* : TS-028, TS-029, TS-020, TS-035, TS-036, TS-037 ; présentation des états et écrans par E8/E34.

### US-012 — Modifier un agent · M · S · ✅
En tant que CEO, je veux modifier les attributs éditables d'un agent, afin d'adapter son rôle sans altérer ses données d'exécution ni son historique.
- **CA1** : modification partielle sans écraser les champs omis.
- **CA2** : champs runtime, identifiants, permissions et historique non modifiables par l'API générique.
- **CA3** : validation identique à la création ; conflits de version renvoient 409.
- **CA4** : audit avant/après, acteur et horodatage.
- **CA5** : instructions et modèle passent par leurs opérations dédiées ; mise à jour sans changement utile idempotente.

### US-013 — Désactiver ou supprimer un agent · M · S · 🟦 PR #65
En tant que CEO, je veux désactiver temporairement ou supprimer logiquement un agent, afin de gérer l'effectif sans perdre la traçabilité.
- **CA1** : désactivation réversible, empêche toute nouvelle assignation et conserve profil/historique.
- **CA2** : réactivation rétablit l'éligibilité mais ne redémarre pas arbitrairement un run.
- **CA3** : suppression logique nécessite confirmation explicite et motif ; `deleted_at/deleted_by` conservés.
- **CA4** : historique et références de tâches restent consultables ; aucune suppression physique en cascade.
- **CA5** : E2 enregistre sur l'agent l'état, l'auteur, la date et le motif, et bloque aussitôt toute nouvelle assignation, même concurrente. E2 ne modifie ni tâche ni run : leur traitement s'ajoute à cette même transaction avec TASK-045.
- **CA6** : répéter l'opération ne change rien.
- *Dépend de* : TS-028, TS-029, TS-034, TS-020 ; traitement des tâches/runs actifs par TASK-045 dans E3 avec coordination E4.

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

### US-016 — Configurer le modèle d'un agent · M · S · ✅
En tant que CEO, je veux choisir le fournisseur, le modèle et les paramètres autorisés d'un agent.
- **CA1** : E2 persiste une référence fournisseur/modèle conforme au contrat du catalogue E5 ; la disponibilité et le contenu du catalogue réel relèvent d'E5 et ne bloquent pas cette US.
- **CA2** : paramètres validés par schéma et bornes documentées.
- **CA3** : modèle payant refusé tant que `paid_providers`=false, même s'il est déjà référencé.
- **CA4** : secrets stockés dans le coffre/configuration fournisseur E5 et jamais copiés ni renvoyés dans le profil agent.
- **CA5** : changement de modèle audité ; les runs passés conservent leur configuration effective.
- **CA6** : fournisseur/modèle supprimé ou indisponible affiche un état explicite et n'entraîne aucun fallback payant implicite.
- *Dépend de* : TS-028, TS-029, TS-037 ; dépend du contrat catalogue E5 (TS-030 à TS-033)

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
- **CA1** : désactivation réversible et empêche toute nouvelle assignation à l'agent.
- **CA2** : réactivation restaure l'éligibilité sans effacer l'historique.
- **CA3** : suppression logique nécessite confirmation et renseigne `deleted_at/deleted_by/reason`.
- **CA4** : historique et références de tâches restent consultables ; aucune suppression physique en cascade.
- **CA5** : E2 enregistre sur l'agent l'état, l'auteur, la date et le motif, et bloque aussitôt toute nouvelle assignation, même concurrente. E2 ne modifie ni tâche ni run : leur traitement s'ajoute à cette même transaction avec TASK-045.
- **CA6** : répéter l'opération ne change rien.
- *Dépend de* : TS-028, TS-029, TS-020 ; TASK-045 pour le traitement transactionnel des tâches et runs actifs.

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
- TASK-045 : transférée à E3 (voir plus bas).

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
7. TS-034 / TASK-076 et TASK-044 : cycle de vie. TASK-045 suit dans E3, après les contrats E3/E4.

**Definition of Ready E2**
- Contrats de dépendances E3/E4/E5/E6 identifiés et versionnés.
- Critères d'acceptation testables ; impact sécurité identifié.
- Une TASK peut être confiée isolément avec résultat et tests attendus.

**Definition of Done E2**
- Les 7 US (US-010 à US-016) et les 7 TS (TS-020, TS-028, TS-029, TS-034 à TS-037) sont acceptées manuellement par le PO/CEO, après vérification de tous leurs critères relevant d'E2. Des tâches terminées ne valent pas acceptation.
- Les 25 TASK sont terminées : TASK-031 à TASK-038, TASK-044, TASK-046 à TASK-056 et TASK-072 à TASK-076. TASK-045 est comptée dans E3. TASK-039 à TASK-043 sont des identifiants historiques d'un autre périmètre, non comptés dans E2.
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
| TS-081 ✅ | Interfaces de gestion des agents | TASK-063 (🟦 PR #58, sans historique ni dépendance TASK-077) ; TASK-064 (🟦 PR #63, #66) |
| TS-082 | Tâches, workflows et interactions d'exécution | TASK-065 à TASK-066 ; TASK-018 (formulaire de création). TASK-019 et TASK-020 bloquées, remplacées par TASK-065 |
| TS-083 | Activity, analytics et visualisations | TASK-067 à TASK-068 ; TASK-071 pour Settings ; TASK-142 pour l'historique complet et ses états (US-070) |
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

E3 possède les tâches, leurs transitions et leurs événements ; elle passe par les contrats d'E4 pour les runs. Les écrans relèvent d'E34.

**Ordre (PO)** : Vague 4 : TS-021, TASK-141, TS-022, TS-072. TS-031 et TS-070 restent les fondations transverses de Vague 4. Vague 5 : TS-023 puis TS-024 (E4), US-020 à US-022 (E3), TS-032 et TS-033 (E5). TASK-045 est dans E3 et s'exécute dans la transaction de cycle de vie E2/E3/E4. Une seule suite lourde à la fois. Contrats : [ADR-0021](adr/0021-task-run-llm-audit-contracts.md), précisé par [ADR-0023](adr/0023-po-backlog-corrections.md).

*Textes de Notion au 2026-12-31. DoR, DoD et stratégie de test complètes : dans Notion.*

### TS-021 — Machine à états des tâches · M · M · ⬜
Statuts `backlog → pending → assigned → in_progress → waiting_approval/blocked → completed/failed/cancelled` ; transitions explicites testées de façon exhaustive.
- **CA1** : les états autorisés sont backlog, pending, assigned, `in_progress`, `waiting_approval`, blocked, completed, failed et cancelled.
- **CA2** : chaque transition est validée par une matrice explicite état source → état cible ; toute transition non autorisée est refusée sans mutation.
- **CA3** : completed exige un livrable ou résultat documenté et une validation requise satisfaite.
- **CA4** : relance après failed par action explicite côté serveur : CEO toujours autorisé ; agent uniquement avec `tasks.retry` sur la BU de la tâche. La même tâche repasse à `pending`, acteur/motif/date/numéro tracés ; aucun retry implicite. E4 crée le nouveau run en Vague 5.
- **CA5** : BU facultative à la saisie ; sans choix, rattachement à `hq`. Toute tâche enregistrée a une BU ; accès et isolation vérifiés côté serveur.
- **CA6** : transitions concurrentes ne peuvent écraser silencieusement une version plus récente ; conflit détecté et réponse explicite.
- **CA7** : contrat, erreurs et matrice des transitions sont documentés et couverts par tests unitaires et d'intégration.
- *Dépend de* : E2 fournit l'identité agent et permissions. E3 possède exclusivement les transitions de tâches. Coordination avec E4 uniquement pour les opérations qui touchent un run actif ; E4 demeure seul propriétaire des états de run. E7 fournit le contrat d'approbation humaine lorsque requis, sans déléguer à E7 les transitions métier de tâche.
- *Tâches* : TASK-021, TASK-022.

### TS-022 — Historique des tâches · M · S · ⬜
Chaque transition, assignation ou modification produit un `task_event` (acteur, avant/après).
- **CA1** : chaque mutation existante à la livraison (création, assignation, statut, livrable, validation, rejet, annulation, relance) produit un `task_event`. Les mutations ajoutées plus tard écrivent leur événement dans leur propre story.
- **CA2** : chaque événement contient `task_id`, type, acteur, horodatage UTC, valeurs avant/après utiles et `correlation_id` lorsqu'il existe.
- **CA3** : l'écriture de l'événement est atomique avec la mutation métier ; aucun changement réussi ne peut être persisté sans son événement correspondant.
- **CA4** : les événements sont append-only via le rôle runtime ; API de lecture et pagination sont reportées en Vague 5.
- **CA5** : les tests couvrent rollback, concurrence, ordre, idempotence et absence de fuite de données sensibles.
- *Dépend de* : TS-021 pour la matrice des transitions ; mutations E3 (création, assignation, priorité, échéance, dépendances, parent/enfant, validation, rejet, annulation). Les événements d'audit transverses restent la responsabilité de E9/TS-072 et ne remplacent pas `task_events`.
- *Tâches* : TASK-023.

### US-020 — Créer une tâche manuellement · M · S · ⬜
En tant que CEO, je veux créer une tâche (titre, description, priorité, responsable optionnel, livrable attendu), afin de donner du travail à l'organisation.
- **CA1** : création via API avec titre non vide après trim ; longueur minimale/maximale et champs obligatoires documentés.
- **CA2** : description, priorité, échéance, agent assigné, parent et dépendances sont optionnels et validés selon leur contrat ; aucune référence inexistante n'est acceptée.
- **CA3** : nouvelle tâche créée dans l'état initial défini par TS-021 ; l'appelant ne peut pas imposer un état interdit.
- **CA4** : création atomique avec `task_event` conformément à TS-022 ; échec d'événement = rollback de la tâche.
- **CA5** : permissions vérifiées côté serveur ; erreurs de validation et conflits documentés.
- **CA6** : idempotence de la requête de création et tests API/BDD.
- *Dépend de* : Vague 4 : TS-021 et TS-022 doivent être validées avant US-020. E2 fournit l'identité/permissions agent ; E3 possède la tâche et son état. Le formulaire UI reste dans E34/E8 et consomme l'API E3.
- *Tâches* : TASK-017, TASK-018 (E34).

### US-021 — Voir les tâches · M · M · ⬜
En tant que CEO, je veux une vue liste filtrable et une vue Kanban par statut, afin de suivre l'avancement. *(UI : US-062.)*
- **CA1** : API liste les tâches autorisées pour l'utilisateur courant avec pagination stable et tri déterministe.
- **CA2** : filtres documentés par statut, priorité, agent assigné, parent et période ; filtres combinables avec validation des paramètres.
- **CA3** : recherche textuelle sur les champs autorisés ; aucun filtre ne contourne l'isolation/permissions.
- **CA4** : chaque item expose les champs nécessaires à la liste (id, titre, statut, priorité, assignation, échéance, parent, `updated_at`) sans données sensibles.
- **CA5** : états vide, erreur et pagination sont représentables par le contrat API.
- **CA6** : tests de filtres combinés, tri, pagination, permissions et volumes.
- *Dépend de* : TS-021 et TS-022 ; E2 pour identité/permissions. E3 fournit uniquement le read API et les filtres métier. Liste visuelle et Kanban sont des responsabilités E34/E8 (TASK-065), pas de cette story backend.
- *Dépend de* : TS-021, TS-022, E2/permissions.
- *Tâches* : TASK-144 pour l'API de lecture ; TASK-019 et TASK-020 (bloquées, remplacées par TASK-065, E34) pour l'UI.

### US-022 — Assigner une tâche · M · S · ⬜
En tant que CEO, je veux assigner ou réassigner une tâche à un agent autorisé, afin de répartir le travail.
- **CA1** : une tâche peut être assignée ou réassignée à un agent existant et actif.
- **CA2** : les permissions/capacités sont vérifiées côté serveur ; une assignation non autorisée est refusée sans modifier la tâche.
- **CA3** : l'assignation conserve l'acteur, l'agent cible, l'horodatage et le motif éventuel dans `task_events`.
- **CA4** : une réassignation concurrente est protégée contre l'écrasement silencieux.
- **CA5** : API, erreurs et tests couvrent agent absent/inactif, permission refusée, assignation et réassignation.
- *Dépend de* : TS-021, TASK-130, TS-022, E2/TS-036.
- *DoR* : états, permissions, BU, concurrence et schéma task_events définis.
- *DoD* : API, contrôles serveur, audit, concurrence et tests positifs/négatifs livrés.
- *Tâches* : TASK-130.

### US-023 — Sous-tâches · M · M · ⬜
En tant que CEO, je veux décomposer une tâche en sous-tâches, afin de structurer le travail. La tâche parente n'est complétée que lorsque toutes ses sous-tâches sont terminées ou annulées.
- **CA1** : une tâche peut avoir plusieurs sous-tâches liées à une seule tâche parente.
- **CA2** : l'API refuse l'auto-parenté, les cycles et les rattachements incohérents.
- **CA3** : la hiérarchie est persistée et consultable de façon déterministe.
- **CA4** : une tâche parente ne peut passer completed que lorsque toutes ses sous-tâches sont completed ou cancelled.
- **CA5** : toute modification de hiérarchie et tout refus sont testés et historisés.
- *Dépend de* : TS-021, TASK-131, TS-022 et US-021.
- *DoR* : modèle parent/enfant, anti-cycle et règle de complétion parent définis.
- *DoD* : API hiérarchie, contrôles serveur, historisation et tests cycles/concurrence livrés.
- *Tâches* : TASK-131.

### US-024 — Dépendances entre tâches · S · M · ⬜
En tant que CEO, je veux déclarer des dépendances, afin qu'une tâche ne démarre pas avant ses prérequis. Les cycles sont refusés.
- **CA1** : une tâche peut déclarer une ou plusieurs dépendances vers des tâches existantes.
- **CA2** : les cycles sont détectés et refusés sans modifier le graphe existant.
- **CA3** : une tâche ayant des prérequis non terminés ne peut passer à assigned/in_progress.
- **CA4** : la disponibilité est recalculée après changement d'état d'un prérequis.
- **CA5** : les opérations concurrentes ne peuvent créer de cycle ; les dépendances sont exposées par l'API et historisées.
- *Dépend de* : TS-021, TASK-132, TS-022 et US-021.
- *DoR* : graphe, direction, anti-cycle, blocage des transitions et concurrence définis.
- *DoD* : API DAG, contrôle transactionnel, recalcul d'éligibilité et tests concurrence/historisation livrés.
- *Tâches* : TASK-132.

### US-025 — Valider ou rejeter un résultat · M · S · ⬜
En tant que CEO, je veux valider ou rejeter (avec un commentaire) le livrable d'une tâche, afin de contrôler la qualité. Un rejet renvoie la tâche en `assigned` avec le commentaire joint.
- **CA1** : un livrable soumis passe en `waiting_approval` et reste consultable avec sa version/référence.
- **CA2** : seul le CEO peut valider ou rejeter un livrable ; le rejet exige un commentaire.
- **CA3** : l'approbation passe la tâche à completed uniquement si le livrable est présent et les prérequis satisfaits.
- **CA4** : le rejet repasse la tâche à assigned et conserve le commentaire et la référence du livrable.
- **CA5** : décisions, acteur, horodatage et commentaire sont historisés ; décisions concurrentes ou répétées sont traitées de manière idempotente.
- *Dépend de* : TS-021, TASK-133, E7 pour identité/autorisation CEO, TS-022.
- *DoR* : contrat livrable, CEO-only, commentaire de rejet et prérequis de complétion définis.
- *DoD* : validation/rejet CEO-only, idempotence, conservation du livrable/commentaire, audit et tests de permissions/concurrence livrés.
- *Tâches* : TASK-133.

### US-026 — Annuler une tâche · M · S · ⬜
En tant que CEO, je veux annuler une tâche, afin d'arrêter un travail inutile. Le run en cours est interrompu proprement.
- **CA1** : une tâche annulable passe à cancelled avec acteur, horodatage et motif.
- **CA2** : l'annulation répétée est idempotente ; une tâche déjà terminale retourne un résultat explicite sans mutation incohérente.
- **CA3** : si un run est actif, E3 appelle le contrat d'annulation E4 et ne modifie jamais directement l'état du run.
- **CA4** : la tâche n'est déclarée annulée qu'après résultat explicite de la coordination requise ; refus/échec de l'arrêt est visible et historisé.
- **CA5** : tests couvrent absence/présence de run, concurrence, reprise après erreur et audit.
- *Dépend de* : TS-021, TASK-134, TS-022 et E4/TS-023.
- *DoR* : états annulables, contrat d'arrêt E4, ordre transactionnel, idempotence et audit définis.
- *DoD* : API annulation et coordination E4 livrées ; acteur/date/motif historisés ; tests avec/sans run, concurrence, refus et répétition.
- *Tâches* : TASK-134.

### TASKS E3

- TASK-144 : Exposer l'API de lecture des tâches pour US-021 : liste/détail, filtres combinables, recherche, tri/pagination stables, champs autorisés, isolation serveur et OpenAPI ; tests permissions, volumes, filtres et pagination.
- TASK-017 : Créer l'API de création manuelle d'une tâche et ses validations. CA : Payload invalide refusé ; tâche créée et auditée ; permissions contrôlées.
- TASK-021 : Définir la machine à états et les transitions autorisées. CA : Transitions illégales refusées ; completed exige un livrable.
- TASK-022 : Écrire les tests exhaustifs de transitions de tâches. CA : Toutes transitions permises/interdites testées.
- TASK-023 : Créer `task_events` pour les mutations existantes à la livraison : création, assignation, statut, livrable, validation, rejet, annulation et relance. Les mutations futures écrivent leur événement dans leur propre story.
- TASK-045 (E3 seulement) : dans la transaction de désactivation/suppression, E3 passe les tâches `assigned` et `in_progress` de l'agent à `blocked` avec motif ; `waiting_approval` reste inchangée. E4 enregistre dans cette transaction une demande d'arrêt durable pour chaque run non terminé, traitée ensuite par le worker. Si une étape échoue, rien n'est enregistré. Tests d'échec de chaque étape, répétition, assignation et prise de run concurrentes.
- TASK-130 : Implémenter l'assignation et la réassignation des tâches. CA : Assignation et réassignation via API typée ; vérification serveur de l'existence, de l'état actif et des permissions/capacités de l'agent ; refus sans mutation ; acteur, cible et horodatage historisés dans `task_events` ; contrôle des mises à jour concurrentes ; tests positifs et négatifs.
- TASK-131 : Gérer la hiérarchie des sous-tâches. CA : Créer, lister, rattacher et détacher des sous-tâches ; empêcher auto-parenté, cycles et hiérarchie invalide ; persister `parent_id` ; empêcher completion du parent tant qu'un enfant n'est ni completed ni cancelled ; historiser chaque changement ; tests de profondeur, cycles et concurrence.
- TASK-132 : Implémenter les dépendances entre tâches et le contrôle de DAG. CA : Créer, lire et supprimer des dépendances ; détecter et refuser tout cycle sans mutation partielle ; empêcher l'assignation/démarrage si un prérequis n'est pas terminé ; réévaluer l'éligibilité après transition du prérequis ; garantir l'intégrité sous concurrence ; tests DAG, cycles et course concurrente.
- TASK-133 : Implémenter la validation et le rejet des livrables. CA : Soumettre un livrable et passer à `waiting_approval` ; autoriser uniquement un acteur habilité à approuver/rejeter ; exiger un commentaire au rejet ; approbation vers completed seulement avec livrable et prérequis satisfaits ; rejet vers assigned en conservant commentaire et référence ; historiser la décision ; idempotence et concurrence testées.
- TASK-134 : Annuler une tâche et coordonner l'arrêt du run. CA : Annuler une tâche avec acteur, motif et horodatage ; opération idempotente ; si run actif, demander son arrêt via contrat E4 ; ne jamais écrire directement l'état du run ; résultat d'arrêt explicite ; ne pas annoncer une annulation complète tant que l'arrêt requis n'est pas confirmé ; refus/timeout récupérables et historisés ; tests absence/présence de run et concurrence.

## E4 — Moteur d'exécution

E4 possède tout le cycle de vie des runs. E3 ne modifie jamais `task_runs`.

*Textes de Notion au 2026-12-31. DoR, DoD et stratégie de test complètes : dans Notion.*

### TS-023 — File `task_runs` sur PostgreSQL · M · M · ⬜
Dequeue par `FOR UPDATE SKIP LOCKED`, priorité et ordre FIFO, respect des dépendances. ([ADR-0004](adr/0004-postgres-job-queue.md))
- **CA1** : dequeue atomique via FOR UPDATE SKIP LOCKED, priorité et ordre FIFO respectés.
- **CA2** : au moment d'accepter un run, E4 vérifie qu'une version d'instructions active existe pour l'agent ; sinon le run est refusé avec une erreur explicite et aucun run exécutable n'est créé.
- **CA3** : l'identifiant immuable exact de la version active est copié dans le run et devient la référence utilisée pour toute son exécution ; une activation ultérieure ne change pas la version épinglée.
- **CA4** : dépendances et idempotence respectées.
- *Dépend de* : TS-035 fournit la référence active et l'identifiant immuable ; contrat d'intégration E2/E4/E6.
- *Tâches* : TASK-024.

### TS-024 — Baux, heartbeat et reprise · M · M · ⬜
Baux PostgreSQL avec `lease_until` renouvelé par heartbeat, détection d'expiration, réattribution atomique, backoff exponentiel borné, compteur de tentatives et état terminal `failed` après épuisement.
- **CA1** : chaque run en cours possède un bail avec `lease_until` et un worker propriétaire identifiable.
- **CA2** : le worker renouvelle le bail à intervalle défini ; un bail expiré est détecté au-delà d'une marge de tolérance documentée.
- **CA3** : un run dont le bail expire peut être réattribué atomiquement à un worker, sans deux propriétaires actifs simultanés.
- **CA4** : la reprise applique un backoff configurable et borné ; les tentatives sont comptabilisées de manière persistante.
- **CA5** : après le nombre maximal de tentatives, le run passe à l'état terminal failed avec code/message d'erreur exploitable et audit.
- **CA6** : les effets de bord sont protégés par idempotence/déduplication ; la reprise après crash ne produit pas de double effet.
- **CA7** : les transitions runtime de l'agent respectent TS-020 ; l'agent ne passe offline que sur absence de heartbeat worker au-delà du seuil, jamais sur une panne fournisseur LLM.
- *DoR* : contrat de bail, fréquence de heartbeat, marge d'expiration, backoff, nombre maximal de tentatives et garanties d'idempotence définis avec E4/E6 ; états run et agent alignés avec TS-020.
- *Tests* : renouvellement, expiration, réattribution concurrente, `kill -9` du worker, backoff, tentatives maximales, passage à `failed`, absence de double effet, reprise du heartbeat, panne LLM distincte d'`offline`.
- *Dépend de* : TS-023 (persistance des runs), TS-020 (sémantique états runtime) ; contrat heartbeat/worker à valider avec E4/E6.
- *Tâches* : TASK-025, TASK-026.

### TS-025 — Idempotence · M · M · ⬜
Clé d'idempotence sur la création de tâches (y compris automatique) et sur les outils à effet de bord.
- **CA1** : chaque opération susceptible d'être rejouée possède une clé d'idempotence dans le périmètre et avec la durée de conservation documentés.
- **CA2** : la même clé et le même payload retournent le résultat initial sans répéter les effets de bord.
- **CA3** : la même clé avec un payload différent est rejetée explicitement.
- **CA4** : la réservation/consommation de la clé est atomique sous concurrence et persistée au-delà du redémarrage du worker.
- **CA5** : les clés sont isolées par acteur/agent/opération afin d'éviter les collisions entre tenants ou domaines.
- **CA6** : tests couvrent retry, crash, concurrence, payload divergent, expiration et absence de double effet.
- *Dépend de* : TS-023 pour l'identité persistée du run ; TS-024 pour la reprise après crash ; contrats E6 pour les appels d'outils avec effets de bord. E3 conserve sa propre idempotence sur mutations de tâches.
- *Tâches* : TASK-027.

### TS-026 — Limites d'exécution · M · M · ⬜
Durée, tentatives, concurrence et ressources d'un run, appliquées par le backend. Les autres limites de [cost-guard.md](architecture/cost-guard.md) (délégation, appels LLM, messages, sous-tâches, tokens) n'ont plus de critère dans Notion.
- **CA1** : chaque run possède des limites explicites de durée, nombre de tentatives et ressources contrôlées par le runtime ; valeurs par défaut et bornes sont configurables côté serveur.
- **CA2** : dépassement de durée entraîne une terminaison contrôlée avec code d'erreur stable et libération du lease.
- **CA3** : dépassement de tentatives suit TS-024 et mène à l'état terminal failed sans boucle infinie.
- **CA4** : limites de concurrence et capacité worker sont appliquées atomiquement ; aucune exécution supplémentaire n'est acceptée au-delà du plafond.
- **CA5** : les limites d'exécution sont distinctes des budgets/coûts/quota fournisseur E5.
- **CA6** : tests couvrent limites, timeout, annulation, crash et libération des ressources.
- *Dépend de* : TS-023 (persistance runs), TS-024 (leases/retry), TS-025 (idempotence) et contrat d'annulation E4. E5 reste propriétaire des quotas fournisseurs et budgets de consommation ; ne pas les dupliquer dans E4.
- *Tâches* : TASK-028.

### TS-027 — LISTEN/NOTIFY · M · S · ⬜
Réveil du worker et diffusion des événements vers le SSE.
- *Tests* : commit/rollback, notification après commit seulement, doublons, ordre/version, perte/reconnexion, snapshot/cursor de reprise, worker redémarré, concurrence, absence de données sensibles.
- **CA1** : le backend publie des notifications après commit des changements persistés, jamais avant commit.
- **CA2** : une notification contient au minimum `event_id/version`, `resource_type`, `resource_id` et timestamp ; elle ne transporte pas de données sensibles.
- **CA3** : les consommateurs traitent les doublons de façon idempotente et ne considèrent jamais la notification comme la source de vérité.
- **CA4** : après déconnexion/reconnexion, le client peut reprendre depuis un curseur ou relire un snapshot API afin de ne perdre aucun changement.
- **CA5** : la perte de notification, le redémarrage du worker ou une reconnexion ne corrompt pas l'état ; polling/snapshot permet la réconciliation.
- **CA6** : tests couvrent commit/rollback, doublons, ordre, perte, reconnexion et concurrence.
- *Dépend de* : TS-022 pour événements persistés ; TS-070 pour `correlation_id/logging`. PostgreSQL LISTEN/NOTIFY sert uniquement de signal de réveil : `task_events/audit` ou l'API snapshot demeurent la source de vérité.
- *Tâches* : TASK-029, TASK-030.

### TASKS E4

- TASK-024 : Implémenter la file PostgreSQL avec FOR UPDATE SKIP LOCKED. CA : Deux workers ne prennent jamais le même run.
- TASK-025 : Ajouter leases et heartbeats des workers. CA : Heartbeat renouvelle le bail ; bail expiré détecté et historisé.
- TASK-026 : Reprendre les runs après crash avec backoff et plafond de tentatives. CA : Test kill -9 ; reprise sans double effet de bord.
- TASK-027 : Ajouter des clés d'idempotence aux tâches et outils. CA : Même clé produit un seul effet ; réutilisation incohérente refusée.
- TASK-028 : Appliquer les limites d'exécution côté backend. CA : Dépassement bloque le run avec raison et audit.
- TASK-029 : Diffuser les changements via PostgreSQL LISTEN/NOTIFY. CA : Notification reçue ; reconnexion gérée ; état récupérable.
- TASK-030 : Tester l'intégration LISTEN/NOTIFY et la reconnexion SSE. CA : Tests stables en CI ; pas de doublon après reconnexion.

## E5 — Fournisseurs LLM

E5 possède les adaptateurs, le catalogue réel, le routage, les coûts et les quotas. E2 garde le choix du modèle par agent.

*Textes de Notion au 2026-12-31. DoR, DoD et stratégie de test complètes : dans Notion.*

### TS-030 — Choix du fournisseur MVP et revue de licence · M · S · ⬜
Décision CEO : free tier distant (Groq, OpenRouter, Gemini) et/ou modèle Ollama local. Lecture des CGU (usage des données), inscription dans [licenses.md](licenses.md).
- **CA1** : une décision documentée sélectionne le fournisseur et le modèle MVP sur la base de critères pondérés : compatibilité API, qualité/capacités, coût, latence, disponibilité, résidence/traitement des données, sécurité et contraintes opérationnelles.
- **CA2** : licences SDK/API et conditions d'utilisation des données sont vérifiées avec liens et date de consultation ; restrictions commerciales et de redistribution sont explicites.
- **CA3** : les hypothèses de coût, quotas, limites et risques de lock-in sont documentés.
- **CA4** : une option de repli est décrite mais aucun fallback payant automatique n'est autorisé sans décision produit explicite.
- **CA5** : décision technique CTO documentée et validation CEO enregistrée avant activation du fournisseur en production.
- *Dépend de* : TS-031 fournit l'interface d'intégration et les capacités attendues ; TS-032/033 fournissent les contraintes coûts/quotas. Cette décision précède toute activation réelle d'un fournisseur en production ; les tests de Vague 4 peuvent utiliser un faux fournisseur sans préjuger du choix final.

### TS-031 — Interface `LLMProvider` et adaptateur OpenAI-compatible · M · M · ⬜
Chat, tool-calling, timeouts, réessais bornés ; mesure des tokens, de la latence, de la RAM et du CPU ; enregistrement dans `llm_calls`.
- **CA1** : interface LLMProvider typée définit génération, streaming si supporté, métadonnées d'usage, erreurs normalisées, timeout et capacités du modèle.
- **CA2** : adaptateur OpenAI-compatible configurable via référence de secret, sans secret dans les objets agent, logs ou réponses API.
- **CA3** : l'interface transmet les définitions d'outils et renvoie les appels demandés, typés et validés par schéma ; l'exécution des outils relève d'E6.
- **CA4** : tests de conformité s'exécutent contre un faux serveur/faux fournisseur déterministe en CI ; aucun appel payant ni accès réseau externe n'est requis.
- **CA5** : faux fournisseur limité à `AICOS_ENV=test`, refusé partout ailleurs.
- **CA6** : timeout, retry borné et redaction sont testés.
- *Dépend de* : E2/US-016 et TS-037 fournissent le contrat de sélection/référence provider-model ; E4 fournit le contrat run ; E6 consomme LLMProvider dans le runtime. Vague 4 : interface et adaptateur testés exclusivement avec fournisseur factice déterministe.
- *Tâches* : TASK-135.

### TS-032 — Routeur et garde des coûts · M · M · ⬜
`llm_calls` est créée après TS-023 et ne conserve aucun contenu des messages.
Sélection selon l'agent et l'environnement. Un fournisseur `cost_class=paid` est refusé quand `paid_providers=false`, et ses clés ne sont pas chargées.
- **CA1** : sélection du provider/model déterministe à partir de la configuration explicite agent et des politiques serveur ; aucun fallback payant implicite.
- **CA2** : estimation et suivi des coûts utilisent les métadonnées d'usage fournisseur, avec devise/unité et version de tarif identifiées.
- **CA3** : budget agent et plafond d'exécution sont vérifiés avant/après appel selon le contrat ; dépassement bloque proprement avec raison stable.
- **CA4** : erreurs quota, rate limit, budget et indisponibilité sont distinctes et observables.
- **CA5** : les changements de tarifs n'altèrent pas rétroactivement les coûts enregistrés.
- **CA6** : tests couvrent routage, budget, dépassement, erreurs et absence de fallback.
- *Dépend de* : TS-031 (interface provider et usage normalisé) ; TS-033 (quotas free tiers) pour ne pas confondre quota et budget ; E4 contrôle ses propres timeouts/tentatives/ressources, E5 contrôle coûts et quotas fournisseur.
- *Tâches* : TASK-136.

### TS-033 — Quotas des free tiers · M · M · ⬜
`provider_quotas` : compteurs par minute et par jour ; refus préventif ; l'agent passe en `waiting` (quota).
- **CA1** : chaque free tier configuré possède limites, unité, fenêtre de reset, timezone si pertinente et source de vérité documentées.
- **CA2** : consommation est comptabilisée sans double comptage lors des retries/idempotence.
- **CA3** : seuils atteints produisent une réponse explicite et déterministe (wait, reject ou route autorisée), sans bascule payante implicite.
- **CA4** : reset et quota restant sont calculés de façon testable et ne sont pas présentés comme exacts lorsque le fournisseur ne les expose pas.
- **CA5** : tests couvrent limites, reset, concurrence, erreurs de fournisseur et absence de fallback payant.
- *Dépend de* : TS-031 pour l'interface et métadonnées d'usage ; TS-032 pour routage et garde de coûts. E4 ne gère que les limites d'exécution ; E5 possède les quotas et rate limits fournisseur.
- *Tâches* : TASK-137.

### US-030 — Configurer les fournisseurs · M · M · ⬜
En tant que CEO, je veux ajouter un fournisseur (URL, clé chiffrée, classe de coût, quotas), afin de brancher des modèles sans toucher au code. Les clés ne sont jamais réaffichées.
- **CA1** : catalogue serveur des providers et modèles supportés avec capacités déclarées (streaming, context window, modalities si pertinentes) et statut configuré/activé.
- **CA2** : une configuration d'agent référence un provider/model existant via identifiants stables ; les secrets restent dans le gestionnaire de secrets/configuration sécurisée, jamais dans l'objet agent ou les réponses API.
- **CA3** : provider/model inconnu, désactivé ou incomplet est refusé avec erreur explicite.
- **CA4** : la sélection est déterministe et ne déclenche aucun fallback payant implicite.
- **CA5** : modifications de catalogue/configuration sont autorisées uniquement aux rôles habilités et auditées.
- **CA6** : API et tests couvrent création/mise à jour, référence invalide, secret absent, permissions et redaction.
- *Dépend de* : Vague 4 TS-031 définit le contrat d'adaptateur. E2 reste propriétaire de la référence provider/model dans la configuration agent ; E5 est propriétaire du catalogue réel, adaptateurs, secret references et disponibilité. E4/E6 consomment le contrat, sans dupliquer la configuration.

### US-031 — Voir la santé des fournisseurs · S · S · ⬜
En tant que CEO, je veux voir si chaque fournisseur est joignable et son quota restant, afin de comprendre pourquoi un agent attend.
- **CA1** : pour chaque provider/model configuré, l'API expose un état parmi healthy, degraded, unavailable, `rate_limited`, unknown avec timestamp de dernière vérification.
- **CA2** : les erreurs de credential, quota, rate limit, timeout et indisponibilité sont distinguées sans exposer les détails secrets.
- **CA3** : quota restant et reset ne sont affichés que si la source fournisseur les fournit de manière fiable ; sinon la valeur est unknown.
- **CA4** : la vérification de santé est bornée en temps, mise en cache avec TTL documenté et n'effectue pas d'appel payant implicite.
- **CA5** : les permissions d'accès et la redaction sont appliquées.
- **CA6** : tests avec faux fournisseur couvrent états, timeout, quota, erreur et cache.
- *Dépend de* : TS-031 et TS-033 ; E5 possède la santé fournisseur. Ne pas confondre avec E9/TS-071 qui vérifie la santé de l'application, de PostgreSQL et du worker. Utiliser un faux fournisseur déterministe en CI.

### TASKS E5

- TASK-135 : Implémenter LLMProvider et l'adaptateur OpenAI-compatible. CA : interface typée chat/tool-calling ; transmission des définitions d'outils et retour des appels typés/validés par schéma ; exécution par E6 ; timeouts/retries bornés ; erreurs/usage normalisés ; aucun `llm_calls` en Vague 4 ; faux fournisseur uniquement `AICOS_ENV=test`, refusé partout ailleurs.
- TASK-136 : Implémenter le routage fournisseur et la garde des coûts. CA : sélection déterministe, aucun fallback payant implicite, garde de coûts et budget ; table `llm_calls` créée après TS-023, sans contenu des messages ; tests routage, budget, erreurs et absence de fallback.
- TASK-137 : Implémenter les quotas fournisseurs et free tiers. CA : Définir quotas par plan/provider et période ; comptabiliser atomiquement sous concurrence ; bloquer avant consommation externe au seuil atteint ; appliquer `paid_providers` sans fallback implicite ; reset de période documenté et testable ; erreurs stables ; tests seuil, dépassement, concurrence et reset.

## E6 — Runtime agent & outils

### TS-040 — Boucle d'exécution d'agent · M · L · ⬜
Prompt système versionné, contexte de la tâche, appels d'outils validés (schéma strict), arrêt sur livrable, erreur ou limite atteinte.
- **CA1** : le runtime charge la version d'instructions par l'identifiant immuable épinglé dans le run ; il ne relit pas la référence active de l'agent pendant l'exécution.
- **CA2** : si l'identifiant épinglé est absent ou invalide, le run est refusé ou échoue explicitement, sans substituer une autre version.
- **CA3** : prompt système, contexte de tâche et appels d'outils validés (schéma strict) sont assemblés ; arrêt sur livrable, erreur ou limite atteinte.
- **CA4** : un changement de version active pendant un run n'altère pas le contexte de ce run.
- *Dépend de* : TS-023 (version épinglée), TS-035 (stockage immuable et référence active) ; contrat E2/E4.

### TS-041 — Registre d'outils à capacités · M · M · ⬜
Chaque outil possède identifiant stable, schéma/version, capacité, scope BU, niveau de risque et exigence d'approbation. Le runtime vérifie côté serveur activation, capacité, permission et scope. Tests schéma invalide, BU, version et refus. ([ADR-0008](adr/0008-capability-based-tools.md))

### TS-042 — Outils MVP · M · M · ⬜
`create_subtask`, `post_message`, `write_deliverable`, `search_memory`, `request_approval` avec schémas d'entrée/sortie versionnés ; validation et autorisation côté serveur ; exécution via E6 ; résultats typés/corrélés/redigés. Tests nominal, schéma invalide, permission/BU refusée et erreur outil.

### TS-043 — Contenu non fiable · M · S · ⬜
Tout contenu externe est encapsulé/étiqueté comme donnée, jamais comme instruction de contrôle ; il ne peut changer permissions, registre, scope BU ou politique d'approbation. Toute action est revalidée côté serveur. Tests d'injection et de non-escalade.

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
Payload canonique versionné et SHA-256 couvrant action, arguments, acteur, scope BU, cible et corrélation ; approbation liée au hash exact, expirante et à usage unique ; altération invalide l'approbation. Tests canonicalisation, hash, expiration, unicité et concurrence. ([ADR-0006](adr/0006-hash-bound-approvals.md))

### TS-051 — Exécution sous approbation · M · M · ⬜
L'exécuteur recalcule le hash, vérifie expiration/usage unique et consomme atomiquement l'approbation ; une seule exécution concurrente est autorisée. L'acteur, outil, arguments, cible et scope doivent correspondre à la demande approuvée. Tests rejeu, altération, expiration, concurrence et permissions.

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

E9 possède les logs, les health checks, le journal d'audit et la lecture agrégée de l'historique.

*Textes de Notion au 2026-12-31. DoR, DoD et stratégie de test complètes : dans Notion.*

### TS-070 — Logs structurés · M · S · 🟦 PR #75
structlog JSON, identifiant de corrélation par requête et par run, aucun secret ni contenu sensible dans les logs.
- **CA1** : les logs sont structurés en JSON avec schéma stable et champs timestamp, level, service, environment, event, `correlation_id` et, lorsqu'applicable, `run_id/agent_id`.
- **CA2** : les requêtes entrantes et les runs disposent d'identifiants de corrélation propagés entre API, worker et adaptateurs.
- **CA3** : aucun secret, credential, token, contenu brut d'instruction ou donnée personnelle sensible n'est journalisé ; les champs sensibles sont masqués avant émission.
- **CA4** : niveaux et destinations sont configurables sans perdre les erreurs ; les logs sont exploitables dans Docker Compose.
- **CA5** : tests vérifient structure, propagation de corrélation et redaction.
- *Dépend de* : Socle transverse pouvant commencer en Vague 4. E3/E4/E5/E6 doivent propager les identifiants de corrélation dans leurs contrats ; TS-070 ne dépend pas de la livraison complète de ces EPICs pour son socle.
- *Tâches* : TASK-138.

### TS-071 — Health checks · M · S · ⬜
`/healthz` (liveness) et `/readyz` (BDD, worker, fournisseurs), utilisés par les healthchecks Compose.
- **CA1** : /healthz fournit un liveness léger ne dépendant pas de la disponibilité des fournisseurs externes.
- **CA2** : /readyz indique la capacité réelle à traiter du travail et vérifie PostgreSQL, migrations requises et worker ; l'état des fournisseurs configurés est exposé distinctement.
- **CA3** : les réponses sont stables, documentées et ne révèlent ni secrets ni détails internes sensibles.
- **CA4** : les healthchecks Docker Compose utilisent les endpoints adaptés.
- **CA5** : tests couvrent démarrage, arrêt, BDD indisponible, worker indisponible et fournisseur externe indisponible.
- *Dépend de* : TS-070 pour corrélation et logs. PostgreSQL et worker sont des dépendances de readiness ; les fournisseurs externes sont rapportés séparément et ne rendent pas le liveness faux.
- *Tâches* : TASK-139.

### TS-072 — Journal d'audit chaîné · M · M · ⬜
`audit_log` append-only (aucun UPDATE ni DELETE accordé au rôle applicatif), chaîné par hash, avec une commande de vérification de la chaîne.
- **CA1** : les événements d'audit sont append-only ; le rôle runtime n'a aucun droit UPDATE/DELETE sur `audit_log`.
- **CA2** : before/after conservés pour état, niveau, département, superviseur, budget, modèle et réglages, capacité, BU et identifiant de version ; pour nom, poste, description, responsabilités, objectifs et avatar, nom du champ seulement. Les valeurs sensibles sont expurgées.
- **CA3** : chaque entrée est liée cryptographiquement à la précédente ; l'algorithme, le canonical encoding et la gestion du genesis sont documentés.
- **CA4** : une commande vérifie l'intégrité de la chaîne et signale le premier index/identifiant invalide sans modifier les données.
- **CA5** : la troncature est détectée par comparaison avec un checkpoint (numéro et hash) conservé hors de la base ; tests couvrent append concurrent, altération, suppression, troncature, checkpoint, permissions et restauration.
- **CA6** : aucune instruction, clé ou donnée sensible n'est stockée en clair dans l'audit.
- *Dépend de* : TS-070 pour `correlation_id` et redaction ; événements métier des producteurs E2/E3/E4/E5/E6 intégrés via contrat d'audit stable. Le journal d'audit est distinct de `task_events` et ne les remplace pas.
- *Tâches* : TASK-140.

### US-070 — Historique d'exécution · M · S · ⬜
En tant que CEO, je veux voir les runs d'un agent ou d'une tâche (durée, appels LLM, tokens, outils, erreurs), afin de diagnostiquer.
- **CA1** : timeline agrège les événements persistés agent (E2), tâches pertinentes (E3 si exposées), runs/résultats (E4), usage LLM (E5), actions outils (E6) et audit (E9) avec source/type explicites ; aucun `task_id` requis dans le schéma de log.
- **CA2** : les adaptateurs LLM et outils propagent l'identifiant dans TS-031 et E6.
- **CA3** : tri récent d'abord déterministe, pagination stable et filtres par type/période.
- **CA4** : isolation agent et permissions serveur.
- **CA5** : secrets, prompts, instructions et contenus sensibles ne sont jamais exposés ; redaction appliquée.
- **CA6** : absence d'événements, source partiellement indisponible et erreur API sont distinguées ; aucune donnée factice en production.
- **CA7** : tests multi-sources, tri/pagination, isolation et redaction.
- *Dépend de* : TASK-077 pour l'API d'historique ; l'affichage et ses états sont portés par TASK-142 (E34), reliée à US-070 et TS-083.
- *Tâches* : TASK-077 (API), TASK-142 (UI E34).

### US-071 — Page santé système · S · S · ⬜
En tant que CEO, je veux voir le CPU, la RAM, l'état du worker et des fournisseurs, afin de dimensionner le matériel.
- **CA1** : l'écran distingue liveness de l'application, readiness à traiter des runs, état PostgreSQL, worker et état des fournisseurs configurés.
- **CA2** : affiche dernier contrôle, statut, durée et message non sensible pour chaque composant.
- **CA3** : les métriques CPU et mémoire du conteneur/API/worker sont affichées avec unité, source et timestamp si collectées ; sinon l'interface affiche explicitement indisponible, jamais une valeur simulée.
- **CA4** : les pannes fournisseur ne rendent pas le liveness de l'application indisponible ; elles sont présentées comme dépendance externe.
- **CA5** : aucun secret ni détail d'infrastructure sensible n'est exposé.
- **CA6** : tests couvrent états healthy/degraded/down, métriques manquantes, stale et permissions.
- *Dépend de* : TS-071 pour healthchecks API/BDD/worker ; TS-070 pour logs/corrélation. Les métriques CPU/RAM nécessitent une source réelle de collecte (à découper en tâche dédiée si absente) et ne doivent pas être considérées couvertes par TS-071 seule. Santé des providers appartient E5/US-031.

### TASKS E9

- TASK-142 (E34) : afficher l'historique complet de l'agent et tous ses états, relié à US-070 et TS-083 ; TASK-063 ne contient plus l'historique et ne dépend plus de TASK-077.
- TASK-143 : annulée, statut Notion Blocked ; ne pas planifier.
- TASK-077 : Exposer l'historique unifié d'un agent. CA : CA1 : API lecture seule exposant une timeline d'agent agrégée depuis les sources persistées propriétaires : E2 `agent_status_events`, E4 `task_runs`/résultats, E5 métriques d'appels LLM et usage, E6 événements d'outils/actions, E9 `audit_log`. CA2 : chaque élément expose type/source, timestamp UTC, identifiant stable et résumé ; runs : statut/durée/erreur/métriques disponibles ; appels LLM : provider/model, tokens/coût/latence uniquement si fournis par E5 ; outils : résultat/statut/erreur selon contrat E6. CA3 : tri récent d'abord déterministe, pagination stable et filtres documentés ; tie-breaker stable. CA4 : isolation stricte `agent_id` et permissions côté serveur. CA5 : secrets, prompts, instructions et données sensibles redigés ; aucun contenu brut sensible. CA6 : indisponibilité partielle d'une source, absence d'événements et erreur globale distinguées ; aucune donnée simulée. CA7 : OpenAPI et tests d'agrégation multi-sources, tri/pagination, isolation, redaction et erreurs.
- TASK-138 : Mettre en place les logs structurés et la corrélation. CA : Logs JSON avec schéma stable ; `correlation_id` propagé entre API, worker et adaptateurs ; `run_id/agent_id` lorsque disponibles ; niveaux et sorties configurables ; redaction centralisée des secrets, credentials, instructions et contenus sensibles ; tests de propagation et de redaction.
- TASK-139 : Implémenter liveness, readiness et healthchecks Compose. CA : /healthz expose uniquement la vivacité du processus ; /readyz vérifie PostgreSQL, migrations et worker ; état des fournisseurs configurés exposé distinctement sans faire dépendre la vivacité d'un fournisseur externe ; réponses stables sans secrets ; healthchecks Compose branchés sur le bon endpoint ; collecte de métriques CPU et mémoire du processus API et worker (valeur, unité, timestamp, source) avec état unknown si indisponible ; tests des états healthy/unhealthy et métriques manquantes.
- TASK-140 : Implémenter le journal d'audit append-only chaîné selon TS-072 : before/after allowlistés (état, niveau, département, superviseur, budget, modèle/réglages, capacité, BU, version) ; pour nom/poste/description/responsabilités/objectifs/avatar, nom du champ seulement ; redaction et checkpoint externe numéro/hash pour détecter la troncature.
- TASK-141 : rôles PostgreSQL runtime/migration ; runtime non-superuser/non-owner, sans DDL ; SELECT/INSERT uniquement sur `agent_status_events`, TS-022/TS-072 appliquent la même règle à leurs tables ; script de migration des bases existantes.
- TASK-143 : Annulée, statut Notion Blocked ; ne pas planifier.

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
