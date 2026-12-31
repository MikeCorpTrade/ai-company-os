# Vague 4 — Préparation

*Rédigé le 2026-12-31 par le CTO. L'[ADR-0021](adr/0021-task-run-llm-audit-contracts.md)
est accepté. Feu vert du CEO le 2026-12-31 pour un démarrage contrôlé.*

## 1. État du backlog

**Préparation PO des TS-021, TS-031, TS-070 et TS-072 documentée et répercutée dans Notion.** La tâche PostgreSQL séparée TASK-140 est créée et reliée à TS-022 et TS-072. Le démarrage reste contrôlé, selon l'ordre et les prérequis ci-dessous.

Vérifié dans Notion, en lecture seule :

| Contrôle | Résultat |
|---|---|
| Critères des 25 stories d'E3, E4, E5 et E9 | Tous remplis, globalement testables |
| TASK-017 à TASK-030 rattachées | Oui : 017, 021 à 023 en E3 ; 018 à 020 en E34 ; 024 à 030 en E4 |
| Tâches d'US-022 à US-026, E5 et E9 | Créées (TASK-130 à 140), sauf TS-030, US-030, US-031 et US-071 |
| Doublon TASK-019 et 020 avec TASK-065 | Tranché : 019 et 020 bloquées, remplacées par TASK-065 |
| Les 25 tâches d'E2 | Toutes Done |
| Liens et corps des pages | Écarts ci-dessous |

Corps de page lus : les six EPICs (E2, E3, E4, E5, E9, E34), TS-021, TS-022, TS-023, TS-026, TS-031, TS-034,
TS-070, TS-072, US-013, US-022, TASK-023, TASK-045, TASK-063 et TASK-135. Les autres n'ont pas été lus.

## 2. Écarts à transmettre au PO

### Avant la vague 4 — points PO traités

1. **Corps des TS** : les corps de TS-021, TS-022, TS-031, TS-070 et TS-072 ont été synchronisés avec leurs critères, DoR, DoD et stratégies de test dans Notion.
2. **TS-021** : le modèle minimal Business Units, le contrat de livrable et la relance explicite après `failed` sont précisés. `cancelled` est terminal ; une relance exige une permission dédiée, des préconditions serveur et une trace de l'acteur, du motif et de la tentative. Elle n'est pas réservée par défaut au seul CEO.
3. **TS-022** : Vague 4 limitée à la persistance et à l'émission transactionnelle append-only des événements. API de lecture, pagination et timeline reportées en Vague 5 ; aucune API publique d'historique en Vague 4.
4. **TS-031** : tool-calling intégré au périmètre et aux critères ; `llm_calls` et sa persistance reportés en Vague 5. Le faux fournisseur est limité aux tests et aux environnements de développement explicitement configurés, jamais activé par défaut en production. La mesure RAM/CPU n'est pas un livrable de TS-031 Vague 4 ; usage retourné par le provider et erreurs/latence opérationnelles restent observables sans table `llm_calls`.
5. **Rôle PostgreSQL séparé** : TASK-140 créée dans le backlog, reliée à TS-022 et TS-072. Elle porte le rôle runtime minimal distinct du rôle migration/admin, les grants, la séparation des credentials Compose et les tests positifs/négatifs.
6. **TS-072** : le vérificateur doit détecter l'altération, la suppression intermédiaire et la troncature terminale au moyen d'un checkpoint/attestation de fin de chaîne. Les données en clair sont limitées aux métadonnées techniques minimales ; aucun avant/après de profil ni payload métier sensible en clair.

### Avant la vague 5

7. **US-022 à US-026** : dépendances et DoR vides. La DoD est vide aussi sur US-022.
8. **Liens** : relier TASK-130, 132 et 134 à TS-022.
9. **US-021** : aucune tâche active ne porte l'API de lecture. En créer une.
10. **US-020** : fixer les longueurs du titre et de la description.
11. **US-022 (CA2)** : nommer la capacité requise ; proposition : `tasks.read` sur la Business Unit.
12. **US-024** : confirmer qu'un prérequis annulé ne débloque pas la tâche.
13. **TS-026** : corps et TASK-028 disent « bloque », le CA2 dit « termine » ; l'ADR propose `failed`. Les
    limites de délégation, d'appels LLM, de messages, de sous-tâches et de tokens n'ont plus de story.
14. **TS-027** : stratégie de test vide.

### Plus tard

15. **TASK-045** : encore reliée à TS-034 et US-013, à relier à E3. Son CA2 demande de « transmettre au
    domaine E3 », dont elle fait maintenant partie.
16. **Tâches manquantes** : TS-030, US-030, US-031, US-071, et l'écran d'US-070.
17. **TASK-077** dépend aussi d'E6 (TS-042) : l'historique complet arrivera tard.
18. **TS-085** est encore In Review ; la page du projet affiche encore « Planning / Phase 0 ».

## 3. Clôture d'E2 et d'E34

### E2 : nouveau CA5 proposé pour US-013 et TS-034

> CA5 : dans une seule transaction, E2 enregistre sur l'agent le nouvel état, l'auteur, la date et le
> motif de la désactivation ou de la suppression, et bloque aussitôt toute nouvelle assignation, même
> concurrente. E2 ne modifie ni tâche ni run : leur traitement s'ajoute à cette même transaction avec
> TASK-045 (E3, avec E4), selon l'ADR-0021.

- Déplacer vers TASK-045 les tests « agent avec tâches actives » et la vérification des tâches et des runs.
- Le code livré remplit ce texte. Le blocage d'une assignation concurrente est testé ; je n'ai pas trouvé
  de test d'échec de la transaction, il est prévu avec TASK-045. Au PO de dire s'il l'exige avant.
- Limite : réactiver un agent efface l'auteur et le motif de sa désactivation ; ils ne restent que dans
  les logs d'audit, et ne seront durables qu'avec TS-072.
- L'ADR est validé : une fois le texte adopté, le PO peut accepter US-013 et TS-034, puis clore E2.

### E34 : reste ouverte, sans bloquer E3

- Retirer de TASK-063 l'historique et la dépendance à TASK-077.
- Créer une tâche d'interface « Afficher l'historique d'un agent » dans E34, dépendante de TASK-077.
- TASK-063 demande aussi d'indiquer que l'historique est indisponible : ce n'est pas livré. Le mettre dans
  la nouvelle tâche (recommandé) ou demander une petite PR.
- Ne pas poser `qa:ok` sur la PR #58 avant ce changement.

## 4. Plan de la vague 4

Trois flux, une seule PR avec migration à la fois, une seule suite de tests lourde à la fois.

### Ordre

| Étape | Flux A (E3) | Flux B (E5) | Flux C (E9) |
|---|---|---|---|
| 1 | TS-021 (migration) | TS-031 | TS-070 |
| 2 | — | TS-031 (fin) | Rôle applicatif (droits, migration) |
| 3 | TS-022 (migration) | — | Préparation de TS-072, sans migration |
| 4 | — | — | TS-072 (migration) |

### Flux A : tâches

| | TS-021 | TS-022 |
|---|---|---|
| **Branche** | `feature/TS-021_machine-etats-taches` | `feature/TS-022_historique-taches` |
| **Fichiers** | `domain/tasks/` (nouveau), migration 0008 (`business_units`, `tasks`, `deliverables`), tests | `domain/tasks/`, migration `task_events`, tests |
| **Risques** | Codes de Business Unit déjà utilisés dans les permissions ; matrice difficile à changer ensuite | Mutation sans événement ; donnée sensible dans un événement |
| **Tests** | Matrice complète des transitions, livrable absent/invalide, permissions et relance explicite autorisée/refusée avec traçabilité, concurrence, migration aller/retour | Atomicité mutation+événement, rollback, ordre, idempotence, redaction et refus `UPDATE`/`DELETE` avec le rôle runtime |

### Flux B : LLM

- **Branche** : `feature/TS-031_llm-provider`. Aucune migration et aucune table `llm_calls` en Vague 4.
- **Fichiers** : `llm/` (interface, adaptateur OpenAI-compatible, tool-calling et faux fournisseur), `config.py`,
  `pyproject.toml` et `uv.lock` (`httpx` en dépendance d'exécution), tests.
- **Contrat tool-calling** : descriptions d'outils, validation des arguments, exécution via le contrat E6,
  limites, erreurs normalisées et propagation de `correlation_id`/`run_id`.
- **Risques** : fuite de clé dans une erreur ou un log ; adresse de fournisseur non contrôlée ; réessais
  multipliés avec ceux d'E4 ; appel réseau réel par erreur.
- **Tests** : faux serveur HTTP local (401, 429, 5xx, délai dépassé, réponse invalide), tool-calling nominal/refusé,
  validation des arguments, réessais bornés, masquage des clés, aucun accès réseau externe en CI ; faux fournisseur
  réservé aux tests et au dev explicitement configuré.

### Flux C : logs et audit

| | TS-070 | Rôle applicatif | TS-072 |
|---|---|---|---|
| **Branche** | `feature/TS-070_logs-structures` | `feature/TASK-140_role-postgresql` | `feature/TS-072_audit-chaine` |
| **Fichiers** | Module de logs, `api/app.py`, `api/__main__.py`, `worker/`, `pyproject.toml` (structlog, licence à vérifier), tests | `compose.yaml`, `.env.example`, `config.py`, grants/migrations des rôles, script pour bases existantes, CI, `docs/security/strategy.md` | `governance/audit.py`, `api/services.py`, routes `agents`, `instructions`, `permissions` et `model_config`, migration `audit_log`, commande de vérification, commande de checkpoint/attestation, tests |
| **Risques** | Secret journalisé ; `correlation_id` perdu entre API et worker | API bloquée sur une base existante si le script n'est pas lancé ; droits oubliés sur une nouvelle table | Régression sur toutes les écritures d'E2 ; ajouts sérialisés |
| **Tests** | Format JSON, propagation `correlation_id` vers worker/provider/tool, redaction | Base neuve et existante, rôle runtime non-superuser/non-owner, absence de DDL et refus `UPDATE`/`DELETE` sur `task_events` et `audit_log`, secrets séparés, stack Compose complète | Ajouts concurrents, altération, suppression intermédiaire et troncature terminale détectées par checkpoint, audit en échec = mutation annulée, restauration |

### Conflits et conditions

- `config.py`, `pyproject.toml` et `uv.lock` sont touchés par les flux B et C : la seconde PR se remet à
  jour depuis `develop` avant sa revue.
- TS-070 et TS-072 touchent `api/services.py`, l'un après l'autre.
- **Disque** : 2,7 Go libres, sous le seuil d'alerte de 3 Go. À dégager avant tout build Docker (cible : 5 Go).
- **Fin de vague** : checks verts, migrations testées dans les deux sens, puis vérification du CEO. E4
  démarre à la vague 5, sur un nouveau feu vert.

## 5. Décisions du CEO

1. **ADR-0021 : validé le 2026-12-31.** Le CEO valide chaque livrable avant qu'une tâche soit terminée.
2. **Rôle PostgreSQL séparé : accepté le 2026-12-31 et porté par TASK-140.** Rôle runtime minimal distinct du rôle migration/admin ; credentials séparés dans Compose et migration/script pour les bases existantes. Le runtime n'est ni superuser ni owner et ne dispose pas de droits DDL ou UPDATE/DELETE sur `task_events` et `audit_log`.
3. **Feu vert de la vague 4 : donné le 2026-12-31, pour un démarrage contrôlé.** TS-070 part seule ; les flux A et B
   suivent après son bilan et les corrections du PO.

4. **Fournisseur LLM (TS-030)** : Cloudflare Workers AI en principal, Groq en secours, choix révisable. À vérifier avant
   l'activation : [comparaison des offres gratuites](llm-offres-gratuites.md).
