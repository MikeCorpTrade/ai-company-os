# ADR-0023 — Arbitrages PO sur les contrats E2/E3/E4, LLM, audit et historique

- **Statut** : Accepté
- **Date** : 2027-01-01
- **Décideur** : CEO
- **Remplace partiellement** : ADR-0021 §§2, 5, 6, 8 et 10 pour les points explicitement redéfinis ci-dessous. Le reste d'ADR-0021 demeure applicable.

## 1. Relance et Business Unit (E3 / TS-021)

- Après `failed`, la relance est une action explicite autorisée côté serveur.
- Le CEO est toujours autorisé à relancer. Un agent ne peut relancer que s'il possède `tasks.retry` sur la Business Unit de la tâche.
- La même tâche repasse à `pending`. L'acteur, le motif, la date et le numéro de relance sont tracés. Aucun retry implicite.
- E4 crée le nouveau run en Vague 5.
- La BU est facultative à la saisie ; sans choix, la tâche est rattachée à `hq`. Toute tâche persistée a une BU et l'accès/l'isolation sont vérifiés côté serveur.

## 2. Cycle de vie agent transactionnel (E2 / E3 / E4 / TASK-045)

- Dans une transaction unique, E2 enregistre sur l'agent l'état, l'auteur, la date et le motif et bloque toute nouvelle assignation, y compris concurrente.
- Dans cette même transaction, E3 passe les tâches `assigned` et `in_progress` de l'agent à `blocked`, avec le motif. `waiting_approval` reste inchangée.
- Dans cette transaction, E4 enregistre une demande d'arrêt durable pour chaque run non terminé ; le worker la traite ensuite.
- Si une étape échoue, rien n'est enregistré. Répéter l'opération ne change rien.
- E2 ne modifie directement ni les tâches ni les runs. E3 reste propriétaire des tâches ; E4 reste propriétaire des runs.
- Il n'y a pas de commande/outbox générique TASK-143 : cette tâche est annulée. La coordination est portée par TASK-045 dans la transaction commune.

## 3. Événements de tâches et privilèges PostgreSQL (E3 / E9)

- TS-022 et TASK-023 couvrent chaque mutation existante à la livraison : création, assignation, statut, livrable, validation, rejet, annulation et relance. Toute mutation ajoutée plus tard écrit son événement dans sa propre story.
- Le rôle runtime n'a que SELECT et INSERT sur `agent_status_events`. TS-022 et TS-072 appliquent et testent la même règle sur leurs tables respectives. Un script migre les bases existantes.
- Le rôle runtime reste ni superuser, ni propriétaire, et sans DDL ; les identifiants runtime et migration restent séparés.

## 4. LLM et outils (E5 / E6)

- Le faux fournisseur est limité à `AICOS_ENV=test` et refusé partout ailleurs.
- TS-031 transmet les définitions d'outils et renvoie les appels demandés, typés et validés par schéma. L'exécution des outils relève d'E6.
- La table `llm_calls` est créée après TS-023, sans contenu des messages.

## 5. Audit et intégrité (E9 / TS-072 / TASK-140)

- Avant/après conservés pour : état, niveau, département, superviseur, budget, modèle et ses réglages, capacité, Business Unit, identifiant de version.
- Pour nom, poste, description, responsabilités, objectifs et avatar : nom du champ seulement.
- Les secrets, tokens, credentials, prompts/instructions bruts, données personnelles sensibles et payloads métier sensibles sont expurgés.
- La troncature est détectée par comparaison avec un checkpoint (numéro et hash) conservé hors de la base.

## 6. Historique d'un agent (E34)

- TASK-142 porte tout l'affichage de l'historique et ses états ; elle est reliée à US-070 et TS-083.
- TASK-063 ne porte que la recherche, la liste et le détail de l'agent ; elle ne porte pas l'historique et ne dépend pas de TASK-077.

## 7. Gouvernance

Ces décisions précisent le backlog et les contrats. Elles ne constituent ni une preuve d'implémentation, ni une acceptation automatique d'une US ou TS. Les statuts Notion restent inchangés, sauf les changements explicitement demandés par le PO.
