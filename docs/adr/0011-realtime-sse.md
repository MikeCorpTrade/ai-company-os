# ADR-0011 — Temps réel par SSE et LISTEN/NOTIFY

- **Statut** : Accepté
- **Date** : 2026-12-13
- **Décideur** : CEO (sur proposition du CTO)

## Contexte

Le dashboard doit refléter l'état réel en direct (statuts, tâches, approbations).

## Décision

- Un endpoint SSE `/api/events` côté FastAPI, alimenté par `LISTEN/NOTIFY` PostgreSQL.
- Les événements ne transportent que des identifiants et des types ; le client relit les données via REST, toujours sous contrôle d'accès.

## Conséquences

- (+) Pas de WebSocket ni de broker supplémentaire.
- (−) Communication à sens unique, ce qui suffit au dashboard.
