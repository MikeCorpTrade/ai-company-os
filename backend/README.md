# Backend `aicos`

Un seul projet Python (ADR-0001), géré avec [uv](https://docs.astral.sh/uv/), avec deux points
d'entrée : l'API FastAPI (`aicos-api`) et le worker (`aicos-worker`).

## Configuration

Variables d'environnement préfixées `AICOS_` (ou fichier `.env`, jamais commité) :

| Variable | Défaut | Rôle |
|---|---|---|
| `AICOS_DATABASE_URL` | **aucun (obligatoire, secret)** | URL PostgreSQL : rôle `aicos_app` pour l'API et le worker, rôle propriétaire pour Alembic et `aicos-db-role` |
| `AICOS_APP_DATABASE_PASSWORD` | **aucun (obligatoire pour `aicos-db-role`, secret)** | Mot de passe à donner à `aicos_app` ; jamais transmis à l'API ni au worker |
| `AICOS_ENV` | `dev` | `dev`, `test` ou `prod` |
| `AICOS_LOG_LEVEL` | `info` | `debug`, `info`, `warning` ou `error` ; les erreurs sortent toujours |
| `AICOS_LOG_STREAM` | `stderr` | Sortie des logs techniques : `stderr` ou `stdout` |
| `AICOS_LLM_KEY_<RÉFÉRENCE>` | aucun (secret) | Clé d'un fournisseur LLM, désignée par sa référence : `groq` lit `AICOS_LLM_KEY_GROQ` |
| `AICOS_NETWORK_MODE` | **aucun (obligatoire pour l'API)** | `local` : écoute sur la boucle locale seulement. `container` : fixé par l'image Docker, écoute sur le réseau interne |
| `AICOS_API_HOST` / `AICOS_API_PORT` | `127.0.0.1` / `8000` | Écoute de l'API |
| `AICOS_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Noms acceptés dans l'en-tête `Host`, sans port ni joker |
| `AICOS_ALLOWED_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000` | Origines acceptées dans l'en-tête `Origin`, en plus de celle de l'API |
| `AICOS_WORKER_POLL_INTERVAL_SECONDS` | `1.0` | Intervalle de polling du worker |
| `AICOS_WORKER_HEARTBEAT_INTERVAL_SECONDS` | `10` | Intervalle du heartbeat du worker en base |
| `AICOS_WORKER_OFFLINE_AFTER_SECONDS` | `30` | Silence du worker au bout duquel les agents sont `offline` ; au moins deux intervalles |
| `AICOS_RUN_LEASE_SECONDS` | `60` | Durée du bail d'un run, renouvelé à chaque heartbeat ; supérieure au seuil `offline` |
| `AICOS_RUN_LEASE_MARGIN_SECONDS` | `10` | Délai après l'échéance du bail avant la reprise du run |
| `AICOS_RUN_MAX_FAILURES` | `3` | Nombre d'échecs qui clôt un run en `failed` |
| `AICOS_RUN_BACKOFF_BASE_SECONDS` / `AICOS_RUN_BACKOFF_MAX_SECONDS` | `10` / `300` | Attente avant un nouvel essai, doublée à chaque échec, et son plafond |
| `AICOS_WORKER_HEARTBEAT_FILE` | aucun | Fichier touché à chaque heartbeat enregistré (healthcheck Docker) |

Aucune variable secrète n'a de valeur par défaut : si elle manque, le démarrage échoue.

**Garde du mode local (TS-014)** : l'API refuse de démarrer sans `AICOS_NETWORK_MODE` valide, ou si
elle écoute hors de la boucle locale en mode `local`. Le worker et Alembic, qui n'écoutent sur aucun
port, ne l'exigent pas. Toujours lancer l'API par `aicos-api` : `uvicorn --host …` choisirait
l'adresse d'écoute sans passer par ce contrôle. De même, ne lancer l'image Docker que par Compose :
`docker run -p 8000:8000` publierait l'API sur toutes les interfaces.

`AICOS_DATABASE_URL` est une URL PostgreSQL standard (`postgresql://user:motdepasse@hôte:5432/base`).
Le driver est [asyncpg](https://github.com/MagicStack/asyncpg) (Apache-2.0), choisi dans
`aicos.db` : psycopg et psycopg2 sont sous LGPL, refusée par défaut ([licences](../docs/licenses.md)).

## Logs (TS-070)

L'API et le worker écrivent une ligne JSON par événement (`aicos.logs`, avec structlog) :

```bash
docker compose logs --no-log-prefix api | grep '"correlation_id": "<identifiant>"'
```

- **Champs présents sur chaque ligne** : `timestamp` (UTC), `level`, `service`, `environment`, `event`
  (code stable), `logger`, `correlation_id`, `run_id` et `agent_id` (`null` s'ils ne s'appliquent pas).
- **Corrélation** : l'API crée un identifiant par requête, ignore celui du client et le renvoie dans
  `X-Correlation-ID`. Les logs et l'audit de la requête le portent. Le worker ouvrira
  `correlation_context` avec l'identifiant du run, quand les runs existeront (E4).
- **Rien de sensible** : seuls les champs autorisés dans `aicos.logs` sont écrits, les autres sont
  masqués. Une exception est réduite à son type et à ses emplacements, sans message. L'adresse demandée,
  ses paramètres et l'adresse IP du client ne sont pas journalisés.
- **Écrire un log** : `logger.error("database.error", extra={"sqlstate": code})`, jamais de donnée dans
  le message (Ruff refuse un message construit avec une donnée).
- **Hors format** : une erreur de configuration (avant la mise en place des logs) et Alembic (`migrate`)
  restent en texte. L'audit n'est pas dans les logs : il est en base (`audit_log`).

## API agents (TS-029)

Contrat complet : `/docs` ou `/openapi.json` sur l'API lancée.

| Opération | Effet |
|---|---|
| `POST /agents` | Crée un agent `offline`, version 1 (201, en-tête `Location`) |
| `GET /agents` | Liste triée par identifiant. Filtres : `status`, `department`, `level`, `supervisor_id`, `search`, `include_deleted`. Pagination : `limit` (1 à 100) et `cursor`, à reprendre de `next_cursor` (`null` sur la dernière page) |
| `GET /agents/{id}` | Détail ; 404 si l'agent est supprimé, sauf `include_deleted=true` |
| `PATCH /agents/{id}` | Modifie les champs présents ; `null` efface un champ facultatif |

- **Version** : `PATCH` exige `expected_version`, la version lue. Si elle est périmée : 409 avec
  `current_version`. Des valeurs identiques ne changent ni la version ni l'audit ; un corps sans
  aucun champ à modifier est refusé (422).
- **Erreurs** : toujours `{"code", "message", "fields": [{"field", "message"}], "current_version"}`.
  Le `code` est stable ; aucune valeur reçue n'est renvoyée.
- **Écritures** : `application/json` seulement (415 sinon), 1 Mio au maximum (413). Aucun CORS.
- **Pas de login avant E1** : l'API reste locale. L'acteur audité est fixé côté serveur
  (`ceo-local`). Toute requête dont `Host` ou `Origin` n'est pas autorisé
  reçoit 403 (`host_not_allowed`, `origin_not_allowed`), contre le DNS rebinding (TS-014).

### Statut runtime (TS-020)

[ADR-0020](../docs/adr/0020-agent-status-and-worker-heartbeat.md) : matrice, heartbeat et seuils.

- **Lecture seule** : `status` est posé par le worker. Aucun endpoint ne le modifie.
- **`offline`** : calculé à la lecture. Un agent dont le run est en cours dépend du worker qui le tient ;
  les autres, de n'importe quel worker. Une panne du fournisseur LLM ne rend jamais un agent `offline`.
  Un agent neuf l'est aussi, jusqu'au prochain heartbeat (10 s au plus), puis passe à `idle`.
- **Historique** : table `agent_status_events`, en ajout seul. Une panne du worker y est inscrite à
  son retour, à la date réelle. Limite : si un autre worker est resté actif, rien n'est inscrit.
- **Écrire un statut** (runtime seulement) : `aicos.domain.agents.change_status`, seule fonction
  autorisée ; elle vérifie la matrice et ajoute l'événement dans la même transaction.

### Cycle de vie (TS-034)

| Opération, sous `/agents/{id}` | Effet |
|---|---|
| `POST /disable` | Désactive, avec `reason` ; réversible |
| `POST /enable` | Réactive, avec `reason`, sans rien relancer |
| `POST /delete` | Suppression logique et définitive, avec `reason` et `confirm: true` |

- **`state`** (`active`, `disabled`, `deleted`) est décidé par le CEO ; il est indépendant de `status`,
  posé par le runtime. `GET /agents?state=…` filtre dessus.
- **Désactivé** : `authorize` refuse toute action (`agent_disabled`). L'agent reste visible et modifiable.
- **Suppression refusée** (409 `agent_has_subordinates`) tant que l'agent supervise un agent non
  supprimé. Rien n'est effacé en base ; le nom redevient disponible.
- **Répétée**, une opération ne change rien : premier acteur, première date et premier motif gardés.
- **Confier un travail** (E3, E4) : appeler `AgentRepository.lock_assignable` dans la transaction de
  l'assignation. Il refuse un agent désactivé ou supprimé et empêche qu'il le devienne entre-temps.
- **Pas encore traité** : tâches et runs en cours lors d'une désactivation (TASK-045), faute de tables.

### Instructions versionnées (TS-035)

| Opération, sous `/agents/{id}/instructions` | Effet |
|---|---|
| `POST` | Crée la version suivante (`content`, `comment` facultatif), **non active** |
| `GET` | Liste sans les contenus, la plus récente d'abord ; `limit` et `cursor` |
| `GET /{version_id}` | Version complète |
| `GET /compare?from=…&to=…` | Différences ligne à ligne entre deux versions ; un passage modifié de plus de 1 000 lignes est rendu d'un bloc |
| `POST /{version_id}/restore` | Nouvelle version non active, avec le même contenu |
| `PUT /active` | Active `version_id`, seule façon de changer la version active |

- **Immuable** : aucune route ne modifie ni ne supprime une version ; un trigger le refuse en base.
- **Intégrité** : le SHA-256 est vérifié à chaque lecture d'un contenu. Version altérée : 500
  `instruction_integrity_error`, et elle ne peut être ni restaurée ni activée.
- **Version active** : `active_instruction_version_id` de l'agent, `null` s'il n'y en a pas. C'est
  l'identifiant à épingler dans un run (TS-023, TS-040). L'activer ne change pas la `version` du profil.
- **Audit** : le hash est journalisé, jamais le contenu. 50 000 caractères au maximum.

### Permissions (TS-036)

| Opération | Effet |
|---|---|
| `GET /capabilities` | Catalogue des capacités, avec leur risque et leur périmètre |
| `GET /agents/{id}/permissions` | Permissions effectives ; `history=true` ajoute les révoquées ; `limit` et `cursor` |
| `POST /agents/{id}/permissions` | Accorde `capability` dans `business_unit`, avec `reason` |
| `POST /agents/{id}/permissions/{permission_id}/revoke` | Révoque, avec `reason` ; définitif |
| `GET /agents/{id}/permissions/check` | Résultat du contrôle et motif du refus, sans rien modifier |

- **Refus par défaut** : un agent neuf n'a aucune capacité. Le catalogue est dans le code
  (`aicos.governance.capabilities`) ; en ajouter une exige une revue de sécurité.
- **Contrôle** : `aicos.domain.agents.permissions.authorize`, à appeler avant chaque action d'un
  outil. Il vérifie la capacité, la Business Unit exacte et que l'agent est `thinking` ou `working`.
- **Écriture** : `permission_admin`, importé par la seule route de l'API (un test le vérifie). Le
  worker et les outils ne doivent jamais y avoir accès.
- **Historique** : un trigger refuse toute suppression et toute modification autre qu'une révocation.
- **Business Unit** : code libre jusqu'à la table `business_units` (E3). Une permission vers une unité
  inexistante est acceptée ; elle deviendrait utilisable si une unité prenait ce code. La migration
  d'E3 devra donc vérifier les permissions existantes.

### Modèle LLM et budget (TS-037)

| Opération | Effet |
|---|---|
| `GET /models` | Catalogue, avec l'état de chaque modèle (`available` ou motif du refus) |
| `GET /agents/{id}/model` | Configuration active, ou `null`, et son état actuel |
| `PUT /agents/{id}/model` | Choisit `model_id`, `temperature` (0 à 2) et `max_output_tokens` |
| `GET /agents/{id}/model/history` | Configurations successives ; `limit` et `cursor` |

- **Catalogue vide au départ** et sans route d'écriture : le fournisseur reste à choisir (TS-030), et
  l'ajout d'un fournisseur avec sa clé relève d'US-030. Aucun secret n'est stocké ici.
- **Payant toujours refusé** (`aicos.governance.cost_guard`), même pour un modèle déjà choisi. Aucun
  modèle de remplacement n'est jamais pris.
- **Avant un run** : `aicos.domain.agents.model_config.usable_model` renvoie la configuration à
  utiliser et à épingler, ou lève `ModelRefusedError`.
- **Immuable** : chaque changement crée une configuration ; un trigger protège les anciennes et les
  noms du catalogue.
- **Budget externe** : `external_budget_cents` de l'agent, 0 au départ et jamais `null`. Aucune route
  ne le modifie.

### Audit (TS-072)

Chaque commande qui change quelque chose ajoute une ligne à `audit_log`, **dans la même transaction** : si
l'audit échoue, la commande est annulée. Une commande refusée ou sans effet n'écrit rien.

- **Écrire** : `await audit.append(session, event)`, en dernier dans la transaction (le verrou de la chaîne
  est le dernier pris, ADR-0021 §9). Toute nouvelle commande du CEO ajoute le sien dans sa story.
- **Conservé** : `id`, `occurred_at`, `correlation_id`, `actor`, `action`, `target`, `version`, `reason`,
  `context` (repères inchangés) et `changes` (avant/après).
- **Valeurs** : seuls les champs de `KEPT_FIELDS` (`governance/audit.py`) gardent leur avant/après. De tout
  autre champ, même futur, seul le nom est écrit, dans `changed_without_value` : nom, poste, description,
  responsabilités, objectifs, avatar, commentaire d'instructions.
- **Motif** : gardé, avec les secrets reconnaissables masqués, comme dans `task_events`. Ne jamais y saisir de secret.
- **Ajout seul** : `aicos_app` n'a que `SELECT` et `INSERT` ; un trigger refuse `UPDATE` et `DELETE` à tous.

**Chaîne, format 1** : `hash = SHA-256(hash précédent ‖ JSON canonique)`.

- Hash précédent : ses 32 octets. Pour la première ligne (genèse), 32 octets nuls.
- JSON canonique : objet `{"event":…,"format":1,"seq":…}` en UTF-8, clés triées à tous les niveaux, sans
  espace, caractères non ASCII tels quels. Aucun nombre flottant : une température est écrite en texte (`"0.7"`).
  Dates en UTC.
- `seq` commence à 1 et augmente de 1, sans trou : il est attribué sous un verrou consultatif, qui
  sérialise les ajouts jusqu'à la fin de chaque transaction.

**Vérifier** (stack démarrée, lecture seule) :

```bash
make audit                            # contrôle la chaîne, puis affiche sa fin : numéro:hash
make audit CHECKPOINT=42:3f1c…        # compare aussi à une fin de chaîne notée auparavant
```

La commande (`aicos-audit-verify`) s'arrête au premier écart et donne sa ligne. Codes de sortie : 0 intacte,
1 écart, 2 contrôle impossible.

- **Checkpoint** : noter la valeur affichée **hors de la base** (carnet, gestionnaire de mots de passe), après
  une décision importante et avant chaque sauvegarde. Sans elle, la suppression des dernières lignes, ou une chaîne
  entièrement refaite par le propriétaire de la base, ne se voit pas.
- **Restauration** : après avoir restauré une sauvegarde, lancer la commande avec le dernier checkpoint noté
  avant elle. Un checkpoint plus récent que la sauvegarde signale une fin de chaîne supprimée : c'est attendu.
- **Limite** : `aicos_app` peut ajouter une fausse ligne correctement chaînée. La chaîne prouve que le passé n'a pas
  changé, pas que chaque ligne est vraie.
- Les lignes d'audit d'avant TS-072, écrites dans les logs de l'API, ne sont pas reprises.

## Fournisseurs LLM (TS-031)

`aicos.llm` contient le contrat commun (`contracts.py`), l'adaptateur des API compatibles OpenAI et un
fournisseur factice. **Aucun fournisseur n'est encore branché** : le routeur et le Cost Guard (TS-032)
devront précéder tout appel, et l'activation attend TS-030.

- `chat` rend une réponse complète ; `stream` rend des morceaux de texte, puis cette même réponse.
- **Outils** : chaque `ToolDefinition` porte un modèle Pydantic strict. Un appel inconnu, mal formé ou
  tronqué est refusé ; un appel valide est rendu typé. L'autoriser et l'exécuter relèvent d'E6.
- **Délai** : 60 s au plus pour tout l'appel, réessais compris.
- **Réessais** : deux au plus, pour un débit dépassé ou une panne, jamais une fois la réponse commencée.
  Si l'attente demandée dépasse 5 s, l'erreur est rendue avec `retry_at` et E4 décide.
- **Secrets** : la configuration ne contient qu'une référence. Adresse en HTTPS, sauf vers la machine
  elle-même ; aucune redirection suivie.
- **Logs** : une ligne par appel (`llm.call`, `llm.call_failed` ou `llm.call_aborted`) avec fournisseur,
  modèle, tokens, durée et corrélation. Jamais de message, de réponse, de clé ni de texte d'erreur du
  fournisseur.
- **Non enregistré** : la table `llm_calls` sera créée après TS-023.

| `LLMError.kind` | Cause | `retryable` |
|---|---|---|
| `auth` | Clé absente, mal formée ou refusée | Non |
| `rate_limited` | Débit dépassé | Oui |
| `quota_exhausted` | Quota épuisé | Oui, à `retry_at` si elle est connue |
| `timeout` | Délai total dépassé | Oui |
| `unavailable` | Panne, connexion perdue ou flux interrompu | Oui |
| `invalid_request` | Requête refusée, ou capacité absente | Non |
| `provider_error` | Réponse invalide, trop grande ou redirigée | Seulement si la réponse était invalide |

La distinction entre quota et débit repose sur le code d'erreur du fournisseur : à vérifier avec
Cloudflare et Groq lors de TS-030.

## Tâches (TS-021, TS-022, US-020)

`aicos.domain.tasks.TaskRepository` est la seule porte
d'écriture ; la matrice complète est dans l'[ADR-0021 §2](../docs/adr/0021-task-run-llm-audit-contracts.md),
complétée par l'[ADR-0023 §1](../docs/adr/0023-po-backlog-corrections.md) pour la relance, et un test la compare au code (`transitions.py`).

- **Demandeur** : `ceo` (commande de l'API), `agent` (relance seulement), `rule` (règle interne) ou `runtime` (moteur, E4). Toute
  transition absente de la matrice est refusée sans rien modifier.
- **`blocked → in_progress`** : réservé au moteur, pour reprendre un run lui-même `blocked`. Sinon,
  la tâche repasse par `assigned`.
- **Version** : obligatoire pour le CEO et pour un agent ; une version périmée lève `TaskVersionConflictError`.
- **Motif** : obligatoire pour bloquer, échouer, annuler, rejeter un livrable et relancer.
- **Assignation** : agent actif, avec `tasks.read` sur la Business Unit de la tâche. Une
  désactivation ou une révocation simultanée attend la fin de l'assignation.
- **Livrable** : `result` (résumé) ou `document` (résumé et référence `https://` ou chemin relatif).
  Un seul attend une décision à la fois ; `completed` l'approuve, une nouvelle assignation le rejette.
- **Relance** : `failed → pending` ; l'agent assigné est retiré et `relaunch_count` augmente. Le CEO peut
  toujours relancer. Un agent passe par `retry_as_agent` : il doit être en train d'agir et avoir
  `tasks.retry` sur la Business Unit de la tâche. Il ne peut pas l'assigner : elle attend le CEO.
- **Business Unit** : facultative à la création ; sans choix, la tâche est rattachée à `hq`.
- **Business Units** : `hq` et les codes déjà présents dans les permissions, repris par la migration
  `0008`. Aucun écran ne permet encore d'en ajouter.

### Créer une tâche (US-020)

`POST /tasks`, avec un en-tête `Idempotency-Key` obligatoire (UUID choisi par l'appelant).

| Champ | Règle |
|---|---|
| `title` | Obligatoire, 1 à 200 caractères une fois les espaces de bord retirés |
| `description` | Facultatif, 10 000 caractères au plus |
| `expected_deliverable` | Facultatif, 2 000 caractères au plus |
| `priority` | `low`, `normal` (par défaut), `high` ou `urgent` ; le run la reprend |
| `due_at` | Facultatif, ISO 8601 avec fuseau horaire ; une date passée est acceptée |
| `business_unit` | Code existant, `hq` par défaut |
| `assignee_id` | Facultatif : agent actif avec `tasks.read` sur la Business Unit |

- **État** : `backlog`, jamais choisi par l'appelant. Avec un agent, la tâche passe à `assigned` et son run est créé
  dans la même transaction. Si l'agent ne peut pas travailler, elle passe à `blocked` avec le motif
  (`Run refusé : no_active_instructions`).
- **Idempotence** : la même clé et le même contenu rendent la tâche dans son état actuel (`200` au lieu de `201`),
  sans rien écrire. Un autre contenu donne `409 idempotency_key_reused`. Une demande refusée ne consomme pas sa clé.
  Les clés sont conservées avec les tâches, sans limite de durée.
- **Refus** : `unknown_business_unit`, `invalid_assignee` (absent, désactivé ou non autorisé) ; rien n'est enregistré.
- **Audit** : `task.created` garde l'état, la Business Unit et l'agent ; des autres champs, le nom seulement.
- **À venir** : lecture (US-021), assignation (US-022), sous-tâches et dépendances (US-023, US-024).

### Historique (`task_events`)

- Chaque mutation du repository écrit son événement dans la même transaction : les deux sont validés ou
  annulés ensemble. Une commande refusée n'en écrit aucun.
- **Types** : `created`, `assigned`, `cancelled`, `relaunched`, `status_changed` (toute autre
  transition), `deliverable_submitted`, `deliverable_approved` et `deliverable_rejected`. Approuver ou
  rejeter un livrable écrit deux événements : la décision, puis la transition.
- **Run** : `run_id` désigne le run à l'origine d'une transition du moteur (migration `0012`).
- **Contenu** : auteur, demandeur, statut et agent avant/après, livrable, version et relances de la
  tâche après la mutation, `correlation_id` s'il existe, heure UTC. L'ordre d'une tâche est celui de `id`.
- **Données sensibles** : ni titre, ni description, ni contenu de livrable. Le motif passe par
  `aicos.logs.mask_secrets` ; un secret écrit sans libellé ni format connu n'est pas détecté.
- **Ajout seul** : `aicos_app` n'a que `SELECT` et `INSERT`, et un trigger refuse aussi `UPDATE` et
  `DELETE` au propriétaire. Celui-ci, réservé aux migrations, peut encore vider la table ou retirer le trigger. Les tâches créées avant la migration `0010` n'ont pas d'événement pour leur passé.
- **Nouvelle mutation** : sa story ajoute l'écriture de son événement, et son type si besoin (migration).
  L'API de lecture arrive avec US-021.

## Runs (TS-023, TS-024)

La création d'une tâche avec un agent crée son run (US-020) ; US-022 fera de même à chaque assignation, et TS-040 branchera la prise des runs dans le worker.
D'ici là, **aucun run n'est pris** hors des tests ; baux et reprise sont déjà dans le heartbeat. Contrat : [ADR-0021 §3 et §4](../docs/adr/0021-task-run-llm-audit-contracts.md).

| Fonction | Rôle |
|---|---|
| `aicos.domain.runs.enqueue` | Crée le run d'une tâche assignée. Répétée pour le même agent, elle rend le run existant |
| `aicos.domain.runs.request_stop` | Clôt le run, ou enregistre la demande s'il tourne ; la première demande est conservée |
| `aicos.domain.runs.has_active_run` | Vrai tant que la tâche a un run non terminé, en file compris |
| `aicos.application.run_queue.claim_next_run` | Un worker prend un run, nouveau ou à reprendre ; la tâche passe à `in_progress` à la première prise |
| `aicos.application.run_recovery.recover_expired_run` | Met fin à la tentative d'un worker disparu ; appelée après chaque heartbeat |
| `aicos.application.run_recovery.report_failure` | Le worker propriétaire déclare un échec, réessayable ou définitif |
| `aicos.domain.runs.lease.lock_owned` | À appeler avant toute écriture sur un run tenu ; `LeaseLostError` s'il ne l'est plus |

- **Assignation d'abord** : `enqueue` exige une tâche `assigned` à cet agent (`TaskNotAssignedError`).
- **Refus** (`RunRefusedError.code`) : `no_active_instructions`, `instructions_altered` ou `model_<état>`
  (`model_not_configured`, `model_paid_refused`…). Aucun run n'est créé. Un agent désactivé ou supprimé lève
  l'erreur d'E2.
- **Version épinglée** : copiée à la création. `aicos_app` ne peut modifier ni la version, ni la tâche, ni
  l'agent, ni la priorité d'un run.
- **Ordre** : priorité décroissante, puis arrivée. Un run attend si son agent n'est pas `idle`, est désactivé
  ou a déjà un run actif, et si la tâche n'est plus `assigned` à cet agent.
- **Concurrence** : agent, tâche et run sont verrouillés avec `SKIP LOCKED` ; ce qu'une autre transaction tient est
  sauté, jamais attendu. Deux index uniques garantissent un run non terminé par tâche et un run actif par agent.
- **Statut de l'agent** : la prise ne le change pas (TS-040 écrira `thinking` et `working`) ; un échec le change.
- **Dépendances entre tâches** : elles arrivent avec US-024.

### Baux et reprise (TS-024)

[ADR-0020 §5 et §6](../docs/adr/0020-agent-status-and-worker-heartbeat.md).

- **Propriété** : un run `running` appartient au couple `worker_id` et `attempt` tant que `lease_until` n'est pas
  passé. Un bail échu n'est jamais ranimé, et l'ancien propriétaire ne peut plus rien écrire.
- **Reprise** : `AICOS_RUN_LEASE_MARGIN_SECONDS` après l'échéance, le run passe à `waiting` et l'agent aussi. Il est
  repris après `resume_at`, avec un `attempt` de plus et la même version d'instructions.
- **Compteurs** : `attempt` compte les prises, `failures` les échecs.
- **Échec définitif** (erreur non réessayable ou dernier essai) : run et tâche `failed`, agent `error` puis `idle`,
  ligne `run.failed` dans l'audit, dans une seule transaction. `error_code` et `error_message` restent sur le run.
- **Arrêt demandé** : le run finit `cancelled`, sans nouvel essai.
- **Tâche déjà bloquée** : elle garde son état et son motif, même si le run finit.
- **À venir** : un worker coupé de la base devra arrêter son travail avant l'échéance du bail (TS-040) ;
  l'idempotence des outils relève de TS-025.

## Migrations (Alembic)

`alembic.ini` ne contient aucune URL : `migrations/env.py` lit `AICOS_DATABASE_URL`. Chaque
migration doit être réversible ; la CI enchaîne `upgrade head`, `downgrade base`, `upgrade head`.

```bash
uv run alembic upgrade head              # applique les migrations
uv run alembic downgrade base            # les annule toutes
uv run alembic check                     # signale un écart entre les modèles et la base
uv run alembic revision -m "objet"       # nouvelle migration (écrire upgrade ET downgrade)
```

Un nouveau module de modèles doit être importé dans `migrations/env.py`. `alembic check` ne compare
pas les contraintes `CHECK` : `tests/test_agent_migrations.py` compare la table migrée et le modèle
dans le catalogue PostgreSQL.

Dans Docker Compose, le service `migrate` exécute `alembic upgrade head`, puis `aicos-db-role`, avant
l'API et le worker.

### Rôles PostgreSQL (TASK-141)

| Rôle | Utilisé par | Droits |
|---|---|---|
| `POSTGRES_USER` | `migrate` seulement | Propriétaire de la base |
| `aicos_app` | API et worker | Ceux du tableau suivant ; aucun DDL, aucun `DELETE`, ne possède rien |

| Tables | Droits de `aicos_app` |
|---|---|
| `agents`, `tasks`, `workers` | Lecture, ajout, modification |
| `agent_permissions` | Lecture, ajout ; modification des seules colonnes de révocation |
| `deliverables` | Lecture, ajout ; modification des seules colonnes de validation |
| `agent_instruction_versions`, `agent_model_configs`, `agent_status_events`, `audit_log`, `task_events` | Lecture, ajout |
| `business_units`, `llm_models`, `llm_providers` | Lecture |
| `alembic_version`, `schema_info` | Aucun |

- La migration `0009` crée le rôle et donne ses droits. `aicos-db-role` lui donne sa connexion et son mot
  de passe ; la relancer est sans risque, et c'est ainsi qu'une base existante est mise à niveau.
- **Nouvelle table** : sa migration accorde elle-même les droits nécessaires (`GRANT … TO aicos_app`), puis
  `tests/test_db_role.py` les déclare. Ce test échoue si une table est oubliée ou a un droit de trop.
- Un `SELECT … FOR UPDATE` ou `FOR SHARE` exige un droit de modification sur la table.
- Dans les tests, l'API, le worker et le repository des tâches n'ont que ces droits. Les autres tests de
  repository gardent le rôle propriétaire, pour prouver que les triggers refusent aussi ses écritures.

## Tests

`make test` et `uv run pytest` exigent un vrai PostgreSQL (avec pgvector) : s'il est absent ou
injoignable, les tests concernés **échouent**, ils ne sont pas ignorés. Les tests créent leurs
propres bases `aicos_pytest_…` sur le serveur de `AICOS_DATABASE_URL`, puis les suppriment ; la base
nommée dans l'URL n'est ni migrée ni modifiée. Le rôle utilisé doit être superutilisateur (création de
bases et de l'extension `vector`), comme celui de l'image Docker.

PostgreSQL jetable, en mémoire et séparé de la stack Compose (même image que `compose.yaml`) :

```bash
PYTEST_PG_PASSWORD="$(openssl rand -hex 16)"
docker run -d --name aicos-pytest -e POSTGRES_USER=aicos \
  -e POSTGRES_PASSWORD="$PYTEST_PG_PASSWORD" \
  -p 127.0.0.1:55432:5432 --tmpfs /var/lib/postgresql/data \
  pgvector/pgvector:pg17@sha256:5b07d56d9dff59b4dcfa6bb385f1870c9c4a2f30389bab4444e8d361e0739061
export AICOS_DATABASE_URL="postgresql://aicos:${PYTEST_PG_PASSWORD}@127.0.0.1:55432/aicos"
make test                      # depuis la racine du dépôt, une fois PostgreSQL prêt
docker rm -f aicos-pytest      # quand les tests sont finis
```

## Commandes

```bash
uv sync                          # installe Python 3.13 et les dépendances (uv.lock)
uv run ruff check .              # lint
uv run ruff format --check .     # format
uv run mypy src tests            # typage strict
uv run pytest --cov              # tests + couverture ≥ 80 % de domain/ et governance/ (comme la CI)

AICOS_NETWORK_MODE=local AICOS_DATABASE_URL=... uv run aicos-api   # API sur http://127.0.0.1:8000/healthz
AICOS_DATABASE_URL=... uv run aicos-worker   # worker (Ctrl+C ou SIGTERM pour l'arrêter)
```
