# ADR-0021 — Contrats entre agents, tâches, runs, LLM, outils et audit

- **Statut** : Accepté (validé par le CEO le 2026-12-31, rôle PostgreSQL séparé compris)
- **Date** : 2026-12-31
- **Décideur** : CEO (sur proposition du CTO)
- **Précise** : ADR-0004 (file de jobs), ADR-0005 (LLM), ADR-0007 (Cost Guard), ADR-0020 (statuts et reprise)

## Contexte

E3 (tâches), E4 (runs), E5 (LLM) et E9 (audit) vont avancer en parallèle, avant E6 (runtime). Sans
contrat, deux EPICs écriraient les mêmes données. Trois points bloquent déjà :

- un agent désactivé peut avoir des tâches et un run en cours (TASK-045, CA5 de TS-034 et US-013) ;
- l'audit actuel est écrit après le commit : un arrêt du processus perd l'événement ;
- l'API et le worker utilisent le rôle propriétaire de la base : lui retirer `UPDATE` ou `DELETE`
  (TS-022 CA4, TS-072 CA1) n'aurait aucun effet.

## Décision

### 1. Un seul propriétaire par donnée

| EPIC | Possède et écrit | Ne fait jamais |
|---|---|---|
| **E2** | `agents` : profil, état métier, permissions, choix du modèle | Changer une tâche ou un run |
| **E3** | `tasks`, `task_events`, `task_dependencies`, `deliverables` | Écrire dans `task_runs` |
| **E4** | `task_runs` : file, bail, tentatives, arrêt, résultat ; change le statut runtime de l'agent par `change_status`, comme E6 | Écrire directement dans `tasks` |
| **E5** | Catalogue, adaptateurs, routage, coûts, quotas, `llm_calls` | Changer un run, une tâche ou un agent |
| **E6** | Boucle d'exécution, outils, `tool_calls` | Contourner E4, E5 ou `authorize` |
| **E7** | `action_requests`, `approvals` | Valider un livrable (E3) |
| **E9** | `audit_log`, logs, lecture agrégée de l'historique | Recopier ou corriger les données d'un autre |

Règles communes :

- Un domaine en appelle un autre par une fonction Python publique qui reçoit la **session de
  l'appelant**. Tout est validé ou annulé ensemble. Pas de bus d'événements ni de table d'attente.
- Une opération qui touche plusieurs domaines est écrite dans un service applicatif
  (`aicos.application`). Les domaines ne s'importent pas en boucle.
- `LISTEN/NOTIFY` (TS-027) est un signal de réveil, jamais une source de vérité.
- **Aucune transaction ouverte pendant un appel réseau** (LLM ou outil externe).

### 2. Machine à états des tâches (E3)

| De \ vers | backlog | pending | assigned | in_progress | waiting_approval | blocked | completed | failed | cancelled |
|---|---|---|---|---|---|---|---|---|---|
| **backlog** | — | CEO | ✘ | ✘ | ✘ | ✘ | ✘ | ✘ | CEO |
| **pending** | CEO | — | CEO | ✘ | ✘ | ✘ | ✘ | ✘ | CEO |
| **assigned** | ✘ | CEO | — | E4 | ✘ | CEO, E3 | ✘ | ✘ | CEO |
| **in_progress** | ✘ | ✘ | ✘ | — | E4 | CEO, E3, E4 | ✘ | E4 | CEO, E4 |
| **waiting_approval** | ✘ | ✘ | CEO | ✘ | — | E3 | CEO | ✘ | CEO |
| **blocked** | ✘ | CEO | CEO | E4 | ✘ | — | ✘ | ✘ | CEO, E4 |
| **failed** | ✘ | CEO | ✘ | ✘ | ✘ | ✘ | ✘ | — | ✘ |

`completed` et `cancelled` n'ont aucune sortie. « CEO » : commande de l'API. « E3 » : règle interne.
« E4 » : fonction d'E3 appelée par le moteur. Un outil d'agent (E6) ne fait que créer des sous-tâches.

- `backlog` : à préciser. `pending` : prête, sans agent. `assigned` : confiée, run demandé.
- `failed` est terminal pour le moteur ; seul le CEO peut relancer la tâche (`failed → pending`).
- **Création** : toujours en `backlog`. Si un agent est fourni, les transitions suivantes ont lieu
  dans la même transaction, ou la création est refusée.
- **Réassigner** : même état, nouvel agent, un événement. Interdit en `in_progress` : bloquer
  d'abord la tâche, ce qui demande l'arrêt du run.
- **Livrable** : un run réussi dépose un livrable et passe la tâche à `waiting_approval`. Seul le
  CEO mène à `completed`, et seulement avec un livrable. Cette validation est distincte des
  approbations d'actions d'E7, pendant lesquelles la tâche reste `in_progress` et le run `waiting`.
- **Rejet** : commentaire obligatoire, retour à `assigned` ; `blocked` si l'agent n'est plus disponible.
- **Dépendances** : seul un prérequis `completed` compte. S'il est annulé, le CEO retire le lien. Les
  liens ne changent qu'en `backlog` ou `pending`.
- **Sous-tâches** : la tâche mère n'est `completed` que si chaque sous-tâche est `completed` ou `cancelled`.
- **Concurrence** : chaque commande du CEO porte `expected_version` ; une version périmée donne 409.
- **Événement** : chaque mutation écrit son `task_event` dans la même transaction.
- **Business Unit** : `tasks.business_unit_id` est obligatoire (ADR-0002). La migration de TS-021 crée
  une table `business_units` minimale, avec `hq` et les codes déjà présents dans les permissions.
- **Droit d'être assigné** : l'agent est actif et possède `tasks.read` sur la Business Unit de la
  tâche. `authorize` ne convient pas ici : il exige un agent déjà en train d'agir.

### 3. Runs (E4)

États : `queued`, `running`, `waiting`, `blocked`, puis `succeeded`, `failed` ou `cancelled` (terminaux).

| Fonction d'E4 | Appelée par | Effet |
|---|---|---|
| `enqueue` | E3, à chaque entrée dans `assigned` | Vérifie agent, version d'instructions active et modèle utilisable ; épingle la version ; crée le run |
| `request_stop` | E3 (annulation, blocage, réassignation) | `running` : demande d'arrêt enregistrée. Autres états non terminés : `cancelled` aussitôt, et agent `idle` s'il s'agissait de son run actif |
| `has_active_run` | E3 | Le CEO ne peut pas faire quitter `blocked` à une tâche, sauf pour l'annuler, tant que son run n'est pas terminé |

- **Run refusé** : aucun run n'est créé et la tâche passe à `blocked` avec le motif (par exemple
  `no_active_instructions`). Le CEO corrige puis réassigne : aucune commande « lancer » n'est nécessaire.
- **Prise d'un run** : choisir un candidat sans verrou, puis verrouiller l'agent, la tâche et le run
  (`SKIP LOCKED`), revérifier, et appeler E3 pour passer la tâche à `in_progress`. Un index unique partiel
  garantit un seul run actif par agent ; un autre, un seul run non terminé par tâche.
- **Tentatives** : `attempt` augmente à chaque prise et identifie le propriétaire (ADR-0020). Le
  plafond de 3 porte sur un compteur d'**échecs** séparé : attendre un quota n'est pas un échec.
- **Limite dépassée** (TS-026) : run `failed`, code stable, aucun réessai.
- **Fin d'un run** : run, tâche, statut de l'agent et audit changent dans une même transaction.

### 4. Annulation d'une tâche

1. Le CEO annule. Sans run actif, ou si `request_stop` l'a clos aussitôt, la tâche passe à `cancelled`.
2. Si le run tourne, E3 enregistre la demande (auteur, date, motif) et l'API répond « annulation
   en cours ». La tâche garde son état.
3. Le worker vérifie la demande avant chaque appel LLM et chaque outil. Il clôt le run en `cancelled`
   et appelle E3, qui passe la tâche à `cancelled`, dans la même transaction.

Un run à arrêter ne peut finir que `cancelled` : un résultat tardif est refusé. L'appel LLM en cours
n'est pas coupé ; son délai maximal borne l'attente. Si le worker est mort, le run est clos à
l'expiration du bail, sans réessai. Répéter l'annulation ne change rien.

### 5. Agent désactivé ou supprimé (TASK-045)

Une seule transaction, dans cet ordre :

1. **E2** enregistre sur l'agent l'état, l'auteur, la date et le motif. Aucune nouvelle assignation
   n'est possible, même concurrente (`lock_assignable`).
2. **E3** traite les tâches de l'agent :

| Tâche | Effet |
|---|---|
| `assigned`, `in_progress` | `blocked`, motif `agent_disabled` ou `agent_deleted` ; l'agent reste indiqué |
| `waiting_approval` | Inchangée : le livrable existe déjà |
| Autres états | Inchangée |

3. **E4** reçoit `request_stop` pour chaque run non terminé.
4. **E9** ajoute l'entrée d'audit, avec les identifiants des tâches et des runs touchés.

Si une étape échoue, rien n'est enregistré, pas même la désactivation. Il n'y a donc pas de
« demande » à stocker, relire ou perdre. Répéter l'opération ne change rien.

- Un run encore actif peut finir son appel LLM, mais son résultat est refusé et `authorize` refuse
  déjà tout outil à un agent désactivé.
- Transférer une tâche = la réassigner depuis `blocked`, sur décision du CEO.
- Réactiver l'agent ne relance rien : le CEO débloque chaque tâche.
- `change_status` refuse un agent supprimé : E4 clôt alors le run sans changer le statut de l'agent.

### 6. Interface LLM (E5)

- `LLMProvider` reçoit une requête typée (messages, outils, limites, délai) et renvoie une réponse
  typée (texte, appels d'outils, usage, latence) ou une erreur normalisée : `auth`, `rate_limited`,
  `quota_exhausted`, `timeout`, `unavailable`, `invalid_request`, `provider_error`.
- L'erreur indique si un réessai est utile et, si elle est connue, la date de reprise.
- **Qui réessaie** : E5 fait des réessais courts et bornés dans un appel. Au-delà, E4 décide.
- **Ordre d'un appel** : E6 → routeur → Cost Guard et quotas → adaptateur. Aucun repli payant implicite.
- **Quota épuisé** : refus avant l'appel ; run et agent `waiting` jusqu'à la date de reprise.
- `llm_calls` enregistre run, tentative, modèle, tokens, latence et coût, jamais les messages. La
  table référence `task_runs` : elle est créée **après TS-023**, pas avec TS-031.
- Le fournisseur factice reste refusé hors `AICOS_ENV=test` (TS-007).
- La clé d'un fournisseur est désignée par une référence et lue par l'adaptateur seul.

### 7. Outils (E6)

Avant chaque effet, dans la même transaction : propriétaire et `attempt` du run, demande d'arrêt,
`authorize`, puis clé d'idempotence. Un effet externe exige en plus une approbation d'E7.

### 8. Audit (E9)

- `audit.append(session, event)` écrit dans la **transaction de la mutation**. Si l'audit échoue, la
  mutation est annulée. Cela remplace l'écriture après commit de TS-029.
- **Va dans `audit_log`** : les commandes du CEO, les décisions, l'échec définitif d'un run, une limite
  dépassée, un refus de capacité (dans sa propre transaction). Les autres transitions restent dans
  `task_events` et `agent_status_events`.
- **Contenu** : identifiants, états et valeurs courtes. Instructions, livrables et messages y figurent
  par référence et SHA-256. Les champs du profil gardent leur avant/après (US-012 CA4).
- **Chaîne** : `hash = SHA-256(hash précédent ‖ JSON canonique)`. JSON canonique : UTF-8, clés triées,
  sans espaces ni nombres flottants, dates UTC, numéro de format. Premier hash précédent : 32 octets nuls.
- **Concurrence** : un verrou consultatif sérialise les ajouts ; le numéro d'ordre est attribué sous ce verrou.
- **Limite** : une chaîne seule ne révèle pas la suppression de ses dernières lignes. La commande de
  vérification affiche le dernier numéro et son hash, et accepte une valeur de référence conservée ailleurs.
- **`correlation_id`** : créé par l'API à chaque requête, jamais repris du client. Il est copié dans
  les événements, le run, les logs et l'audit ; le worker reprend celui du run.

### 9. Ordre des verrous

Agent → tâches (par `id`) → runs (par `id`) → chaîne d'audit. Les verrous consultatifs d'E2 (hiérarchie,
heartbeat) se prennent avant l'agent. Aucune fonction ne remonte cet ordre : une
commande sur une tâche assignée lit son agent, le verrouille, puis verrouille la tâche et revérifie l'agent.

### 10. Rôle PostgreSQL applicatif

- L'API et le worker se connectent avec un rôle `aicos_app`, ni propriétaire ni superutilisateur. Seul
  le service `migrate` garde le rôle propriétaire.
- `aicos_app` n'a que `SELECT` et `INSERT` sur `audit_log`, `task_events` et `agent_status_events`. Les
  triggers existants restent, en seconde barrière.
- Effet pour le CEO : un second mot de passe dans `.env`, et un script pour les bases existantes.

### 11. Répartition

| Vague | Livre |
|---|---|
| 4 | TS-021, TS-022 (sans runs ni API publique) ; TS-031 (sans table) ; TS-070, rôle applicatif, TS-072 |
| 5 | TS-023 et TS-024 ; US-020 à US-022, qui branchent `enqueue` ; `llm_calls`, TS-032, TS-033 |
| Ensuite | US-023 à US-026, TASK-045, puis E6 et TASK-077 |

Avant TS-023, assigner une tâche ne crée pas de run. Les tests de TASK-045 doivent couvrir l'échec de
chaque étape (tout est annulé) et la désactivation concurrente d'une assignation et d'une prise de run.

## Options écartées

- **Demande de cycle de vie stockée puis traitée par E3** : une file de plus, et une période où l'agent
  est désactivé mais ses tâches ne sont pas bloquées. Utile seulement avec plusieurs bases.
- **Refuser de désactiver un agent qui a un run** : empêche d'arrêter un agent quand c'est le plus utile.
- **Attendre la fin du run avant de désactiver** : l'API dépendrait d'un worker peut-être arrêté.
- **Audit écrit après commit** : perte possible, incompatible avec TS-072.
- **Triggers seuls, sans rôle séparé** : le propriétaire de la table peut les désactiver.

## Conséquences

- (+) Chaque transition a un seul auteur ; E3, E5 et E9 peuvent avancer sans se bloquer.
- (+) Aucune demande de cycle de vie ne peut se perdre.
- (−) Les ajouts à l'audit passent un par un : acceptable ici (quelques écritures par seconde).
- (−) Désactiver un agent très chargé verrouille toutes ses tâches un court instant.
- (−) Une annulation peut attendre la fin d'un appel LLM ou l'expiration du bail (environ 70 s).
- (−) Un agent en attente de quota ne traite pas d'autre tâche (règle d'un seul run actif, ADR-0020).
- (−) Le rôle applicatif demande une action manuelle sur les installations existantes.
