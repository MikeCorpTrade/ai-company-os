## Story

<!-- US-NNN / TS-NNN / BUG-NNN, avec lien vers docs/backlog.md -->
Closes: 

## Ce qui change

-

## Comment c'est testé

- [ ] Tests unitaires
- [ ] Tests E2E (si UI)
- [ ] Vérifié manuellement :

## Checklist sécurité

- [ ] Aucun secret, clé ou donnée personnelle ajouté
- [ ] Les entrées sont validées (Pydantic / zod)
- [ ] Contrôle d'accès et scope de BU vérifiés côté backend
- [ ] Les actions sensibles passent par une approbation (hash, expiration, usage unique)
- [ ] Aucun contournement du Cost Guard ; aucun appel à un service payant
- [ ] Les contenus externes sont traités comme données non fiables

## Checklist qualité

- [ ] Migration Alembic (si schéma modifié)
- [ ] Documentation et ADR à jour
- [ ] Backlog mis à jour (statut de la story)
- [ ] Aucune donnée fictive, aucun bouton inactif
