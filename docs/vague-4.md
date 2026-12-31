# Vague 4 — Préparation

*Rédigé le 2026-12-31 par le CTO. L'[ADR-0021](adr/0021-task-run-llm-audit-contracts.md)
est accepté. Feu vert du CEO le 2026-12-31 pour un démarrage contrôlé.*

## 1. État du backlog

**Prêt pour TS-021, TS-031, TS-070 et TS-072, sous réserve des points « avant la vague 4 » ci-dessous.**
TS-022 et TS-072 attendent en plus la tâche du rôle PostgreSQL séparé, accepté par le CEO le 2026-12-31.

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

### Avant la vague 4

1. **Corps périmés** : TS-021, TS-022, TS-031, TS-070 et TS-072 gardent un ancien texte, différent des
   critères du champ dédié. Le remplacer, ou écrire que seul le champ fait foi.
2. **TS-021** :
   - CA4 : préciser que `cancelled` est définitif et que seul le CEO relance une tâche `failed` ;
   - ajouter la table `business_units` minimale et le modèle de livrable, dont dépend le CA3.
3. **TS-022** : reporter l'API et la lecture paginée à US-020 et US-021 ; la vague 4 n'a pas d'API publique.
4. **TS-031 et TASK-135** :
   - ajouter les appels d'outils (tool-calling) aux critères de TS-031, ils ne sont que dans la tâche ;
   - déplacer `llm_calls` vers TS-032 : la table dépend de `task_runs`, créée en vague 5 ;
   - CA5 : limiter le faux fournisseur aux tests, comme le code actuel ;
   - dire si la mesure de RAM et de CPU est abandonnée.
5. **Rôle PostgreSQL séparé** : TS-022 (CA4) et TS-072 (CA1) l'exigent, aucune tâche ne le porte. En créer une dans E9.
6. **TS-072** :
   - CA5 : une chaîne seule ne révèle pas la suppression de ses dernières lignes ; ajouter « avec une valeur de référence » ;
   - CA6 : confirmer que l'avant/après du profil reste en clair, comme le demande US-012 (CA4).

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
| **Branche** | `feature/TS-070_logs-structures` | `feature/TASK-NNN_role-applicatif` (ID à créer par le PO) | `feature/TS-072_audit-chaine` |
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
2. **Rôle PostgreSQL séparé : accepté le 2026-12-31.** Un second mot de passe dans `.env` et un script à lancer
   une fois sur la base existante.
3. **Feu vert de la vague 4 : donné le 2026-12-31, pour un démarrage contrôlé.** TS-070 part seule ; les flux A et B
   suivent après son bilan et les corrections du PO.

4. **Fournisseur LLM (TS-030)** : Cloudflare Workers AI en principal, Groq en secours, choix révisable. À vérifier avant
   l'activation : [comparaison des offres gratuites](llm-offres-gratuites.md).
5. **Précisions du 2026-12-31** : relance d'une tâche échouée par le CEO seul, sans permission dédiée ; faux
   fournisseur LLM limité aux tests ; plus de valeurs de profil dans l'audit ([ADR-0022](adr/0022-audit-without-profile-content.md)).
6. **TS-021 : démarrée le 2026-12-31** à la demande du CEO (PR #77), après le merge de TS-070 (PR #75).
