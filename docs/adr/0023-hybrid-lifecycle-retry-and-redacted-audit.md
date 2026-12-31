# ADR-0023 — Arbitrages CEO : cycle de vie hybride, permissions de retry et audit expurgé

- **Statut** : Accepté
- **Date** : 2026-12-31
- **Décideur** : CEO
- **Supersède** : la proposition ADR-0022 portée par la PR #78 (non fusionnée)
- **Précise / remplace partiellement** : ADR-0021 §§1, 2, 5 et 8 ; les autres décisions d'ADR-0021 restent applicables.

## Contexte

Les arbitrages CEO du 2026-12-31 lèvent cinq contradictions du backlog : autorité de relance, rattachement Business Unit, contenu before/after de l'audit, coordination du cycle de vie E2/E3/E4 et état UI lorsque l'historique est indisponible.

## Décisions

### 1. Relance d'une tâche (E3 / TS-021)

- La relance après `failed` est une action explicite côté serveur, autorisée par la permission dédiée `tasks.retry`.
- Cette capacité n'est pas réservée au CEO. Toute identité à laquelle la permission a été attribuée peut la demander.
- Le serveur vérifie l'état, les préconditions et le scope avant toute mutation.
- Chaque demande crée une nouvelle tentative liée à l'échec d'origine et trace acteur, motif, date, numéro de tentative et corrélation. Aucun retry implicite n'est autorisé.

### 2. Business Unit facultative (E3 / TS-021)

- Une tâche peut être créée, assignée et gérée sans Business Unit.
- Si une BU est renseignée, l'identifiant, les permissions et l'isolation sont vérifiés côté serveur.
- L'existence du modèle BU ne rend pas obligatoire son association à chaque tâche.

### 3. Cycle de vie hybride (E2 / E3 / E4 / TASK-045)

- Chaque domaine reste propriétaire de ses données et de ses transitions : E2 pour l'agent, E3 pour les tâches, E4 pour les runs.
- La mutation locale d'un domaine et l'enregistrement de sa demande durable de traitement sont atomiques dans la transaction PostgreSQL de ce domaine.
- La demande durable (commande/outbox) porte au minimum un identifiant stable, l'opération, la cible, le motif, un `correlation_id`, une clé d'idempotence, l'horodatage et l'état de traitement.
- Les consommateurs E3/E4 exécutent les opérations asynchrones via leurs contrats publics, dans leurs transactions locales. Ils doivent tolérer redelivery et reprise sans double effet ; résultat, refus et échec sont persistés et corrélés.
- Les effets externes ne sont jamais exécutés dans une transaction PostgreSQL ouverte. Les transactions ne sont pas distribuées entre E2, E3 et E4.
- TASK-143 implémente la persistance atomique de la demande durable dans E2 ; TASK-045 orchestre sa consommation et le traitement des tâches/runs actifs côté E3/E4. E3 ne modifie pas directement `task_runs`, E4 ne modifie pas directement `tasks`.
- Les tests couvrent rollback de la mutation locale et de la demande durable, redelivery, doublons, reprise, concurrence et échec d'un consommateur.

### 4. Audit before/after et minimisation (US-012 / TS-072)

- L'audit conserve les valeurs before/after uniquement pour les champs explicitement allowlistés et non sensibles.
- Les champs sensibles — secrets, tokens, credentials, données personnelles sensibles, prompts/instructions bruts et payloads métier sensibles — sont masqués ou expurgés avant persistance.
- Les empreintes de valeurs sensibles ne sont pas conservées. Les références et hashes d'artefacts restent autorisés lorsqu'ils ne révèlent pas le contenu.
- `audit_log` demeure append-only et chaîné ; les tests vérifient à la fois la conservation des champs non sensibles autorisés et l'absence des valeurs sensibles.
- Cette décision supersède la proposition ADR-0022 de la PR #78, qui excluait toutes les valeurs before/after, et ajuste ADR-0021 §8. Elle ne modifie pas les règles d'intégrité cryptographique/checkpoint de TS-072.

### 5. État UI d'historique indisponible (E34)

- Le comportement d'interface « Historique indisponible » est isolé dans TASK-142.
- TASK-063 affiche uniquement les événements réellement fournis par TASK-077 ; TASK-142 gère les états d'indisponibilité, d'absence d'événements et d'erreur.
- Aucune timeline ni donnée simulée n'est autorisée.

## Conséquences et vérifications requises

- Les contrats d'E2/E3/E4 doivent documenter le schéma de demande durable, l'idempotence, la corrélation, les règles de redelivery et la gestion des échecs avant implémentation.
- Les tests de permissions doivent couvrir les acteurs avec et sans `tasks.retry`, ainsi que les tâches avec et sans BU.
- Les tests d'audit doivent couvrir l'allowlist, la redaction, la chaîne de hash, les checkpoints et la restauration.
- Les décisions de cet ADR clarifient le backlog ; elles ne prouvent pas l'implémentation et ne valent pas acceptation automatique d'une US ou TS.
