# ADR-0009 — Mémoire : recherche plein texte PostgreSQL d'abord

- **Statut** : Accepté
- **Date** : 2026-12-13
- **Décideur** : CEO (sur proposition du CTO)

## Contexte

Le besoin d'une recherche sémantique n'est pas encore démontré, et aucune base vectorielle payante n'est acceptable.

## Décision

- Mémoire à 4 niveaux (agent, département, BU, global) dans `memory_items`, avec des ACL.
- Recherche par `tsvector` (configuration `simple` + `unaccent`, adaptée au français et à l'anglais).
- pgvector (déjà disponible dans l'image) ne sera activé que si une mesure montre un besoin réel. Les embeddings seront alors calculés localement ou par un fournisseur gratuit.

## Conséquences

- (+) Zéro composant supplémentaire.
- (−) Recherche moins pertinente sur les synonymes : on l'accepte jusqu'à ce qu'une mesure prouve le besoin.
