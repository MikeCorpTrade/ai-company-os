# Audit backlog — corrections PO du 2027-01-01

## Résumé

Les corrections demandées par le PO ont été reportées dans Notion et dans le miroir GitHub. Les décisions de référence sont consignées dans [ADR-0023](adr/0023-po-backlog-corrections.md), qui précise les parties concernées d'ADR-0021.

Ce document est un état de backlog/documentation, pas une preuve d'implémentation ou d'acceptation métier.

## Corrections appliquées

- **TS-021** : retry CEO toujours autorisé ; agent uniquement avec `tasks.retry` sur la BU de la tâche ; même tâche remise à `pending`, nouveau run créé par E4 en Vague 5 ; BU facultative à la saisie avec défaut `hq`, obligatoire en base.
- **TS-034 / US-013 / TASK-045** : transaction E2/E3/E4 commune. E2 persiste état/auteur/date/motif et bloque les nouvelles assignations ; E3 bloque `assigned` et `in_progress`, sans toucher à `waiting_approval` ; E4 persiste une demande d'arrêt pour chaque run non terminé, traitée par le worker. Échec d'une étape = rollback ; répétition sans effet.
- **TASK-143** : annulée, renommée avec préfixe « Annulée » et statut Notion `Blocked`.
- **TS-022 / TASK-023** : événements pour les mutations présentes à la livraison ; les mutations futures écrivent leur événement dans leur propre story.
- **TASK-141** : runtime non-superuser/non-owner, sans DDL ; SELECT/INSERT uniquement sur `agent_status_events`. TS-022 et TS-072 appliquent la même règle à leurs tables ; script de migration des bases existantes.
- **TS-031 / TASK-135** : faux fournisseur uniquement sous `AICOS_ENV=test`, refusé partout ailleurs ; définitions d'outils transmises et appels validés par schéma ; exécution par E6.
- **TS-032 / TASK-136** : `llm_calls` créée après TS-023, sans contenu des messages.
- **TS-072 / TASK-140** : allowlist explicite before/after ; champs descriptifs limités au nom du champ ; checkpoint externe numéro/hash pour détecter la troncature.
- **US-012** : CA4 simplifié, restriction des valeurs déléguée à TASK-140.
- **TASK-063 / TASK-142** : TASK-063 sans historique ni dépendance TASK-077 ; TASK-142 porte l'affichage complet et ses états, reliée à US-070 et TS-083.
- **US-021** : TASK-144 créée pour l'API de lecture.
- **US-022 à US-026** : dépendances, DoR et DoD renseignées ; validation/rejet de livrable CEO-only.
- **TASK-028** : dépassement → run `failed`.
- **TS-027** : stratégie de tests renseignée.
- **TS-041 à TS-043 et TS-050 à TS-051** : critères, DoR, DoD et tests renseignés ; Canonical IDs déjà présents et conservés.

## Gouvernance et statuts

Aucun statut existant n'a été modifié, à l'exception de TASK-143 passée à `Blocked` comme demandé. TS-021 conserve son statut Notion actuel `In Review` ; ses propriétés GitHub ont été corrigées pour pointer vers la PR #77 et `feature/TS-021_machine-etats-taches`. La PR #77 est en brouillon : le statut `In Review` est donc à réconcilier lors d'une décision de statut séparée, car la consigne générale interdisait les changements de statut hors TASK-143.

Aucune US/TS n'a été acceptée. Aucun code applicatif n'a été modifié. TASK-142 et TASK-144 restent des tâches Backlog.

## GitHub

Les PR #76, #78 et #79 n'ont pas été modifiées et ne doivent pas être mergées. Une nouvelle branche documentaire `docs/TS-011_backlog-alignment` est utilisée pour consolider les corrections dans une seule PR. Cette branche ne contient pas l'identifiant d'une story métier dans son nom.

## Passage à l'implémentation

Avant de déclarer la Vague 4 prête :
1. le CTO doit vérifier la cohérence des contrats et les implémenter ;
2. les tests PostgreSQL doivent démontrer atomicité, rollback, concurrence et privilèges ;
3. les règles d'audit doivent démontrer allowlist, redaction et checkpoint externe ;
4. les faux fournisseurs doivent être refusés hors `AICOS_ENV=test` ;
5. les critères des US/TS doivent être vérifiés puis acceptés manuellement par le CEO.

Les corrections de backlog ne valent pas validation de ces preuves.
