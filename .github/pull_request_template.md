## Story

<!-- IDs Notion lus par la synchronisation : la tâche (TASK-NNN), ou la story si elle n'a pas de tâche.
     PR d'une story avec tâches : la story ET les tâches travaillées, ex. « Notion: TS-004, TASK-007, TASK-008 ». -->
Notion: 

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
- [ ] Miroir `docs/backlog.md` cohérent (statut technique seulement ; « Done » est posé dans Notion par le CEO)
- [ ] Aucune donnée fictive, aucun bouton inactif
