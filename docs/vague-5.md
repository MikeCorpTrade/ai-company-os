# Vague 5 — Plan

*Rédigé le 2027-01-02 par le CTO. Plan validé et feu vert du CEO le 2027-01-02. Contrats :
[ADR-0020](adr/0020-agent-status-and-worker-heartbeat.md), [ADR-0021](adr/0021-task-run-llm-audit-contracts.md)
et [ADR-0023](adr/0023-po-backlog-corrections.md).*

## Objectif

Créer, lister et assigner des tâches par l'API, avec une file d'exécution fiable et des garde-fous de coût.

## Ordre des PR

| # | Story | Contenu | Migration |
|---|---|---|---|
| 1 | TS-023 (TASK-024) | File `task_runs`, version d'instructions épinglée, prise atomique, demande d'arrêt | Oui |
| 2 | TS-024 (TASK-025, TASK-026) | Baux, reprise après crash, trois échecs au plus | Oui |
| 3 | US-020 (TASK-017) | API de création : priorité, échéance, idempotence, audit | Oui |
| 4 | US-021 (TASK-144) | API de lecture : filtres, recherche, pagination, historique | Index |
| 5 | US-022 (TASK-130) | Assigner et réassigner, ce qui crée le run | Non prévue |
| 6 | TS-032 (TASK-136) | Routeur, garde des coûts, `llm_calls` sans contenu des messages | Oui |
| 7 | TS-033 (TASK-137) | Quotas gratuits, refus avant l'appel | Oui |
| 8 | TASK-045 | Désactiver ou supprimer un agent bloque ses tâches et arrête ses runs | Non prévue |

Les PR 6 et 7 peuvent avancer en parallèle des PR 3 à 5. Une seule PR avec migration et une seule suite de tests
lourde à la fois.

## Décisions du CEO (2027-01-02)

1. **TASK-045 entre dans la vague 5.** L'ADR-0021 §11 la plaçait après ; son contrat (§5) ne change pas. Sans elle,
   désactiver un agent laisserait ses tâches assignées et ses runs en file.
2. **Parent et dépendances sortent d'US-020 (CA2)** et vont dans US-023 et US-024, qui les font respecter. La partie
   « dépendances » de TS-023 (CA4) suit US-024. **Le PO reporte ce changement dans Notion avant la PR 3.**
3. **Aucun écran dans cette vague.** TASK-018 (formulaire) et TASK-065 (liste et kanban) passent en vague 6, avec
   TS-030 et E6.
4. **Longueurs** : titre de 200 caractères au plus, description de 10 000 (valeurs de TS-021).

## Limites connues

- **Pas de modèle** : le catalogue LLM est vide jusqu'à TS-030. Une tâche assignée passe donc à `blocked`, avec le motif.
- **Pas d'exécution** : la boucle d'agent arrive avec E6 (TS-040). D'ici là, le worker ne prend aucun run hors des tests.

## Risques

| Risque | Réponse |
|---|---|
| Double exécution ou interblocage | Ordre des verrous de l'ADR-0021 §9 ; tests de concurrence et `kill -9` du worker |
| Dépassement de quota | Réservation atomique avant chaque appel |
| Disque : 4,4 Go libres, cible de 5 Go | Builds Docker séquentiels ; arrêt sous 3 Go |

## Questions encore ouvertes pour le PO

1. **TS-026** : la story existe, mais ses critères ne couvrent plus les limites de délégation, d'appels LLM, de
   messages, de sous-tâches et de tokens. À trancher avant la PR 6 (TS-032).
2. **US-024** : écrire qu'un prérequis annulé ne débloque pas la tâche (ADR-0021 §2).
3. **Tâches manquantes** : TS-030, US-030, US-031 et US-071.
