# Vague 4 — Préparation

*Rédigé le 2026-12-31 par le CTO. L'[ADR-0021](adr/0021-task-run-llm-audit-contracts.md)
est accepté, précisé par l'[ADR-0023](adr/0023-po-backlog-corrections.md). Feu vert du CEO le 2026-12-31 pour un
démarrage contrôlé. Mis à jour le 2027-01-01.*

## 1. État du backlog

Les écarts relevés le 2026-12-31 et le 2027-01-01 sont corrigés dans Notion par le PO, puis revérifiés par le CTO
pour les stories de la vague 4, US-012, US-013, US-070 et TS-034. Les règles retenues sont dans l'ADR-0023.

| Story | État |
|---|---|
| TS-070 | Mergée dans `develop` (PR #75) ; `qa:ok` posé |
| TS-021 | Mergée dans `develop` (PR #77) ; `qa:ok` posé |
| TASK-141 | Mergée dans `develop` (PR #81) ; `qa:ok` posé |
| TS-031 | Mergée dans `develop` (PR #82) ; `qa:ok` posé |
| TS-022 | Mergée dans `develop` (PR #84) ; `qa:ok` posé |
| TS-072 | Mergée dans `develop` (PR #85) ; `qa:ok` posé |

Développement terminé. Release vers `main` : PR #87. Reste l'acceptation des stories par le PO.

## 2. Questions encore ouvertes pour le PO

1. **US-020** : fixer les longueurs du titre et de la description (200 et 10 000 caractères dans TS-021).
2. **TS-026** : les limites de délégation, d'appels LLM, de messages, de sous-tâches et de tokens n'ont plus de story.
3. **US-024** : écrire qu'un prérequis annulé ne débloque pas la tâche (ADR-0021 §2).
4. **Tâches manquantes** : TS-030, US-030, US-031 et US-071.
5. **TS-085** : encore In Review.

## 3. Clôture d'E2 et d'E34

- **E2** : US-013 et TS-034 ont leur nouveau CA5 et n'attendent plus TASK-045. Le code livré le remplit ; le blocage
  d'une assignation concurrente est testé. Le PO peut les accepter, puis clore E2.
- **Limite** : réactiver un agent efface l'auteur et le motif de sa désactivation ; ils restent
  dans `audit_log` pour les désactivations faites depuis TS-072.
- **E34** reste ouverte, sans bloquer E3. L'historique est porté par TASK-142, après TASK-077. TASK-063 ne
  l'exige plus : `qa:ok` peut être posé sur la PR #58 après un test du CEO.

## 4. Plan de la vague 4

Trois flux, une seule PR avec migration à la fois, une seule suite de tests lourde à la fois.

### Ordre

| Étape | Flux A (E3) | Flux B (E5) | Flux C (E9) |
|---|---|---|---|
| 1 | TS-021 (migration) | TS-031 | TS-070 |
| 2 | — | TS-031 (fin) | TASK-141, rôle applicatif (droits, migration) |
| 3 | TS-022 (migration) | — | Préparation de TS-072, sans migration |
| 4 | — | — | TS-072 (migration) |

### Flux A : tâches

| | TS-021 | TS-022 |
|---|---|---|
| **Branche** | `feature/TS-021_machine-etats-taches` | `feature/TS-022_historique-taches` |
| **Fichiers** | `domain/tasks/` (nouveau), migration 0008 (`business_units`, `tasks`, `deliverables`), tests | `domain/tasks/`, migration `task_events`, tests |
| **Risques** | Codes de Business Unit déjà utilisés dans les permissions ; matrice difficile à changer ensuite | Mutation sans événement ; donnée sensible dans un événement |
| **Tests** | Toutes les paires d'états, livrable absent, versions concurrentes, migration aller et retour | Rollback commun, ordre, idempotence, refus de `UPDATE` et `DELETE` avec `aicos_app` |

### Flux B : LLM

- **Branche** : `feature/TS-031_llm-provider`. Aucune migration.
- **Fichiers** : `llm/` (nouveau : interface, adaptateur, faux fournisseur), `config.py` (l'enum
  `LLMProvider` change de nom), `pyproject.toml` et `uv.lock` (`httpx` passe en dépendance d'exécution), tests.
- **Risques** : fuite de clé dans une erreur ou un log ; adresse de fournisseur non contrôlée ; réessais
  multipliés avec ceux d'E4 ; appel réseau réel par erreur.
- **Tests** : faux serveur HTTP local (401, 429, 5xx, délai dépassé, réponse invalide), réessais bornés,
  masquage des clés, aucun accès réseau externe, faux fournisseur refusé hors `test`.

### Flux C : logs et audit

| | TS-070 | Rôle applicatif | TS-072 |
|---|---|---|---|
| **Branche** | `feature/TS-070_logs-structures` | `feature/TASK-141_role-applicatif` | `feature/TS-072_audit-chaine` |
| **Fichiers** | Module de logs, `api/app.py`, `api/__main__.py`, `worker/`, `pyproject.toml` (structlog, licence à vérifier), tests | `compose.yaml`, `.env.example`, `config.py`, migration des droits, script pour les bases existantes, CI, `docs/security/strategy.md` | `governance/audit.py`, `api/services.py`, routes `agents`, `instructions`, `permissions` et `model_config`, migration `audit_log`, commande de vérification, tests |
| **Risques** | Secret journalisé ; `correlation_id` perdu entre API et worker | API bloquée sur une base existante si le script n'est pas lancé ; droits oubliés sur une nouvelle table | Régression sur toutes les écritures d'E2 ; ajouts sérialisés |
| **Tests** | Format JSON, propagation, masquage | Base neuve et base existante, refus de `UPDATE` et `DELETE`, stack Compose complète | Ajouts concurrents, ligne altérée ou supprimée, audit en échec = mutation annulée, restauration |

### Conflits et conditions

- `config.py`, `pyproject.toml` et `uv.lock` sont touchés par les flux B et C : la seconde PR se remet à
  jour depuis `develop` avant sa revue.
- TS-070 et TS-072 touchent `api/services.py`, l'un après l'autre.
- **Disque** : 2,7 Go libres, sous le seuil d'alerte de 3 Go. À dégager avant tout build Docker (cible : 5 Go).
- **Fin de vague** : checks verts, migrations testées dans les deux sens, puis vérification du CEO. E4
  démarre à la vague 5, sur un nouveau feu vert.

## 5. Décisions du CEO

1. **ADR-0021 : validé le 2026-12-31.** Le CEO valide chaque livrable avant qu'une tâche soit terminée.
2. **Rôle PostgreSQL séparé : accepté le 2026-12-31.** Un second mot de passe dans `.env`. La
   mise à niveau d'une base existante est automatique au prochain `make up` : aucun script à lancer à la main.
3. **Feu vert de la vague 4 : donné le 2026-12-31, pour un démarrage contrôlé.** TS-070 part seule ; les flux A et B
   suivent après son bilan et les corrections du PO.

4. **Fournisseur LLM (TS-030)** : Cloudflare Workers AI en principal, Groq en secours, choix révisable. À vérifier avant
   l'activation : [comparaison des offres gratuites](llm-offres-gratuites.md).
5. **Arbitrages du 2027-01-01** (ADR-0023) : relance par le CEO, ou par un agent qui a `tasks.retry` sur la Business
   Unit ; `hq` par défaut ; audit avant/après limité à une liste de champs ; désactivation en une seule transaction,
   sans file (TASK-143 annulée).
6. **TS-021 : démarrée le 2026-12-31** à la demande du CEO (PR #77), après le merge de TS-070 ; mergée le 2027-01-01.
