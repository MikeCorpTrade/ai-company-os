# ADR-0001 — Monorepo, backend Python unique, client TS généré

- **Statut** : Accepté
- **Date** : 2026-12-13
- **Décideur** : CEO (sur proposition du CTO)

## Contexte

Le système comporte un dashboard, une API et un worker. Dupliquer les modèles et les politiques entre l'API et le worker créerait des divergences, en particulier pour la sécurité.

## Décision

- Un monorepo `apps/dashboard`, `backend/`, `packages/api-client`, `infrastructure/`, `docs/`.
- Un **seul projet Python** (`backend/`, package `aicos`) avec deux points d'entrée : `aicos.api` et `aicos.worker`.
- Le client TypeScript est **généré depuis l'OpenAPI** de FastAPI (openapi-typescript) ; il n'y a pas de paquet `shared-types` écrit à la main.

## Conséquences

- (+) Les politiques (permissions, Cost Guard, approbations) sont écrites une seule fois.
- (+) Les contrats front/back ne peuvent pas diverger sans que la CI échoue.
- (−) L'API et le worker partagent les mêmes dépendances Python, donc des images un peu plus lourdes.
