# ADR-0004 — File de jobs sur PostgreSQL au lieu d'ARQ et Valkey

- **Statut** : Accepté
- **Date** : 2026-12-13
- **Décideur** : CEO (sur proposition du CTO)

## Contexte

Le cahier des charges proposait ARQ + Valkey. ARQ est en mode maintenance seule (README et PyPI) et sa compatibilité avec Valkey n'est pas testée officiellement. Les tâches doivent être persistantes et récupérables, et la RAM est rare sur free tier.

## Décision

- La file est une table `task_runs` consommée par `SELECT … FOR UPDATE SKIP LOCKED`.
- Chaque run est tenu par un **bail** (`lease_until`) renouvelé par heartbeat. Un bail expiré entraîne une replanification avec `attempt+1` et un backoff.
- Chaque run porte une **clé d'idempotence** ; les effets de bord passent par des outils idempotents ou par des approbations à usage unique.
- `LISTEN/NOTIFY` sert au réveil immédiat du worker et au SSE.
- Valkey est **reporté** : il sera ajouté seulement en cas de besoin réel (rate limit distribué, plusieurs instances).
- Solution de repli : Procrastinate (MIT, également sur Postgres).

## Conséquences

- (+) Le métier et la file sont dans la même transaction : aucune désynchronisation possible.
- (+) Un service de moins à opérer.
- (−) Le débit est limité (des dizaines de jobs par seconde au plus), ce qui est largement suffisant ici.
- (−) Le code de concurrence doit être couvert par des tests de crash.
