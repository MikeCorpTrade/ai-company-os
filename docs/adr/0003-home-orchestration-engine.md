# ADR-0003 — Moteur d'orchestration maison

- **Statut** : Accepté
- **Date** : 2026-12-13
- **Décideur** : CEO (sur proposition du CTO)

## Contexte

Les frameworks multi-agents (LangGraph, CrewAI, AutoGen) imposent leur propre modèle d'état et de persistance. Or les statuts, les limites et les approbations doivent refléter l'état réel en BDD.

## Décision

- Un moteur maison fondé sur des machines à états explicites (Task, TaskRun, Agent), persistées dans PostgreSQL.
- Les workflows complexes pourront utiliser LangGraph (P4+) derrière une interface `WorkflowRunner`. Le domaine ne dépend jamais d'un framework.

## Conséquences

- (+) Contrôle total des limites, de l'idempotence et de la reprise.
- (−) Le moteur est à écrire et à tester ; son périmètre est volontairement petit.
