# ADR-0020 — Statuts des agents, heartbeat du worker et reprise des runs

- **Statut** : Proposé (validé techniquement par le CTO, en attente de l'approbation du CEO)
- **Date** : 2026-12-29
- **Décideur** : CEO (sur proposition du CTO)
- **Précise** : ADR-0004 (baux et heartbeat des runs)

## Contexte

TS-020 exige un statut d'agent qui reflète l'activité réelle, jamais forcé à la main. Le PO a fixé
le sens des statuts : `offline` signifie seulement que le worker n'émet plus de heartbeat ; une
panne du fournisseur LLM n'y mène jamais ; un échec terminal donne un run `failed` et un agent
`error`. Il reste à fixer la matrice des transitions, le contrat de heartbeat, les seuils et ce
qu'E4 (TS-023, TS-024) et E6 (TS-040) devront respecter.

Deux difficultés :

- un worker arrêté ne peut pas écrire lui-même que ses agents sont `offline` ;
- la boucle actuelle du worker ne bat qu'entre deux tours : un appel LLM long passerait pour une panne.

## Décision

### 1. Deux signaux distincts

| Signal | Porte sur | Sert à |
|---|---|---|
| **Heartbeat du worker** (`workers.last_heartbeat_at`) | Le processus | Calculer `offline` |
| **Bail du run** (`task_runs.lease_until`) | Un run et son propriétaire | Reprendre un run abandonné |

- Chaque démarrage du worker crée une ligne `workers` avec un nouvel identifiant.
- Un fil d'exécution dédié émet le heartbeat, renouvelle les baux et touche le fichier du
  healthcheck Docker, même pendant un appel LLM. Un run figé est arrêté par les délais d'appel
  (TS-031) et la durée maximale d'un run (TS-026), pas par le heartbeat.
- Toutes les comparaisons de dates utilisent l'horloge de PostgreSQL.

### 2. Calcul de `offline`

- Le worker de référence d'un agent est celui qui tient son run actif, sinon n'importe quel worker vivant.
- `agents.status` garde le dernier état écrit par le runtime. L'API renvoie `offline` si le
  heartbeat de référence dépasse le seuil, sinon l'état écrit. Listes, filtres et détail utilisent
  la même expression SQL : `offline` apparaît même si aucun worker ne tourne.
- Au retour d'un worker, il enregistre d'abord le passage à `offline` (date réelle : dernier
  heartbeat + seuil), puis l'état recalculé depuis les runs : `idle` sans run actif, `waiting` si un
  run attend sa reprise, `blocked` s'il attend une décision.
- Un agent neuf est `offline` ; le premier worker vivant le prend en charge et le passe à `idle`.

### 3. Matrice des transitions

| De \ vers | idle | thinking | working | waiting | blocked | error | offline |
|---|---|---|---|---|---|---|---|
| **idle** | — | ✔ | ✘ | ✔ | ✘ | ✔ | ✔ |
| **thinking** | ✔ | — | ✔ | ✔ | ✔ | ✔ | ✔ |
| **working** | ✔ | ✔ | — | ✔ | ✔ | ✔ | ✔ |
| **waiting** | ✔ | ✔ | ✔ | — | ✔ | ✔ | ✔ |
| **blocked** | ✔ | ✔ | ✘ | ✘ | — | ✘ | ✔ |
| **error** | ✔ | ✘ | ✘ | ✘ | ✘ | — | ✔ |
| **offline** | ✔ | ✘ | ✘ | ✔ | ✔ | ✘ | — |

- `thinking` : appel LLM en cours. `working` : outil en cours. `waiting` : approbation, réponse,
  quota ou nouvel essai prévu. `blocked` : arrêt qui demande une décision humaine.
- `idle → waiting` : quota épuisé avant le premier appel. `idle → error` : run refusé au démarrage,
  par exemple si sa version d'instructions épinglée est invalide.
- `error` ne mène qu'à `idle` (échec traité) ou `offline`. Un nouveau run part toujours de `idle`.
- Rester dans le même état n'est pas une transition et ne crée pas d'événement.
- **Un agent a au plus un run actif** (en cours, en attente ou bloqué) ; les autres restent en file.
  Sans cette règle, un statut unique ne pourrait pas être exact.

### 4. Écriture et historique

- Une seule fonction du domaine change le statut : elle verrouille l'agent, vérifie la matrice,
  puis écrit le statut et l'événement dans la même transaction. Une transition interdite est refusée.
- `agent_status_events` : agent, ancien et nouveau statut, source, raison, `correlation_id`, date
  réelle et date d'enregistrement. Un trigger refuse `UPDATE` et `DELETE`.
- Aucun endpoint ne modifie le statut. Un changement de statut n'incrémente pas la version du profil.

### 5. Contrat pour E4 et E6

- **Propriété** : prendre un run écrit son propriétaire, son bail et incrémente `attempt` de façon
  atomique. Toute écriture sur le run vérifie propriétaire et `attempt` : un ancien propriétaire ne
  peut plus rien enregistrer.
- **Perte du bail** : un worker qui n'a pas pu renouveler son bail arrête le run avant l'échéance.
- **Reprise** : un run au bail expiré passe à `waiting`, puis repart après un délai. Sans tentative
  restante, il passe à `failed`.
- **Panne du fournisseur** : les réessais courts à l'intérieur d'un appel (TS-031) ne changent rien.
  Au-delà, le run et l'agent passent à `waiting`, et la tentative suivante est comptée.
- **Échec terminal** : le run passe à `failed` et l'agent à `error` dans la même transaction. Le
  worker termine le traitement (audit, tâche), puis remet l'agent à `idle`.
- **Effets de bord** : clé d'idempotence obligatoire (TS-025). Le bail seul ne garantit pas
  l'absence de double effet sur un système externe.

### 6. Valeurs initiales

| Réglage | Valeur | Story |
|---|---|---|
| Intervalle du heartbeat | 10 s | TS-020 |
| Seuil `offline` | 30 s, soit trois battements | TS-020 |
| Durée du bail | 60 s, renouvelé à chaque battement | TS-024 |
| Marge avant reprise | 10 s | TS-024 |
| Tentatives maximales | 3 | TS-024 |
| Délai entre tentatives | 10 s, doublé à chaque essai, plafonné à 5 min, avec aléa | TS-024 |

Elles sont configurables. Le démarrage échoue si le seuil est inférieur à deux intervalles, ou si le
bail n'est pas supérieur au seuil.

### 7. Répartition

- **TS-020** livre `workers`, `agent_status_events`, la matrice, le calcul de `offline`, le fil de
  heartbeat et la prise en charge des agents. Comme `task_runs` n'existe pas encore, tout agent pris
  en charge est `idle`.
- **TS-023 et TS-024** livrent les runs, les baux et la reprise. **TS-040** émet `thinking` et `working`.

## Options écartées

- **Écrire `offline` depuis l'API ou une tâche planifiée** : un second producteur de statuts, qui
  mentirait s'il s'arrêtait lui aussi.
- **Un seul signal pour le worker et le run** : un agent sans run n'aurait aucun heartbeat.
- **Verrou consultatif PostgreSQL au lieu d'un heartbeat** : il ne donne ni date ni seuil réglable.

## Conséquences

- (+) `offline` est exact même quand tout le runtime est arrêté.
- (+) E4 et E6 disposent d'un contrat avant d'être développés.
- (−) `offline` s'affiche jusqu'à 30 s après la panne, et un run est repris après environ 70 s.
- (−) L'événement `offline` n'est enregistré qu'au retour d'un worker.
- (−) `error` peut être très bref : la trace durable est dans l'historique et sur le run `failed`.
- (−) Un agent qui attend une approbation ne traite pas d'autre run. À revoir si l'usage le demande.
