# ADR-0010 — Déploiement local d'abord, Compose identique, multi-arch

- **Statut** : Accepté
- **Date** : 2026-12-13
- **Décideur** : CEO (sur proposition du CTO)

## Contexte

Le matériel n'est pas défini. Oracle Always Free est réduit (2 OCPU / 12 Go) et présente des risques de récupération et de frais.

## Décision

- P1 à P5 en local, sans exposition réseau.
- Un seul `compose.yaml` avec des profils (`core`, `llm-local`, `proxy`), utilisé tel quel en local et sur VPS ; les différences passent par `.env`.
- Les images sont multi-arch (amd64 et arm64) et publiées sur GHCR.
- Caddy n'est ajouté que sur VPS (TLS automatique, même origine pour `/` et `/api`).
- L'hébergeur de production sera choisi en P6.

## Conséquences

- (+) Aucun coût et aucun risque d'exposition en phase de construction.
- (−) Pas d'accès distant au dashboard avant P6, sauf décision contraire (WireGuard).
