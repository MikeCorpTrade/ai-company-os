# Architecture — vue d'ensemble

*Phase 0 — validé par le CEO le 2026-12-13.*

## 1. Vision

AI Company OS est un **système d'exploitation d'entreprise** composé de trois blocs :

- un backend qui fait autorité (PostgreSQL) ;
- un moteur d'exécution d'agents sous contraintes ;
- un dashboard CEO.

Des agents IA exécutent des tâches réelles et traçables dans des limites (permissions, budgets, quotas, profondeur de délégation) **appliquées par le backend**, jamais par les prompts seuls. Le CEO humain est le seul à approuver les actions sensibles, au moyen d'approbations liées cryptographiquement à l'action exacte.

L'organisation démarre petite (3 agents) et grandit par phases validées. Chaque activité commerciale est une Business Unit (BU) logiquement isolée.

### Points challengés en Phase 0

1. **ARQ est en mode maintenance seule** → la file de jobs repose sur PostgreSQL ([ADR-0004](../adr/0004-postgres-job-queue.md)).
2. **Oracle Always Free a été divisé par deux en juin 2026** (2 OCPU, 12 Go), avec un risque de récupération des instances inactives → développement en local d'abord ([hosting](../operations/hosting.md)).
3. **Un LLM local sur CPU est lent** → le système est conçu pour l'exécution asynchrone.
4. **Les free tiers LLM ont des quotas et des conditions sur les données** → le Cost Guard gère des quotas, pas seulement des euros.

## 2. Architecture technique

| Couche | Choix | Remarque |
|---|---|---|
| Dashboard | Next.js (App Router) + TS + Tailwind + shadcn/ui + Recharts | Client pur de l'API, aucune logique métier |
| API | Python 3.13 + FastAPI + Pydantic v2 | REST + SSE, OpenAPI → client TS généré |
| Domaine | Package Python `aicos` | Partagé par l'API et le worker, indépendant des frameworks |
| BDD | PostgreSQL 17 (pgvector disponible, non utilisé au MVP), SQLAlchemy 2 async, Alembic | Source de vérité unique |
| File / jobs | PostgreSQL : `task_runs` + `FOR UPDATE SKIP LOCKED` + baux + `LISTEN/NOTIFY` | [ADR-0004](../adr/0004-postgres-job-queue.md) |
| Cache / rate-limit | Valkey reporté (P4-P6), seulement si le besoin est réel | BSD-3 |
| LLM | Interface `LLMProvider`, adaptateur OpenAI-compatible, routeur | [ADR-0005](../adr/0005-llm-provider-layer.md) |
| Orchestration | Moteur maison ; LangGraph optionnel derrière `WorkflowRunner` | [ADR-0003](../adr/0003-home-orchestration-engine.md) |
| Temps réel | SSE alimenté par `LISTEN/NOTIFY` | [ADR-0011](../adr/0011-realtime-sse.md) |
| Reverse proxy | Caddy uniquement sur VPS | [ADR-0010](../adr/0010-deployment-local-first.md) |
| Infra | Docker Compose (profils `core`, `llm-local`, `proxy`), images multi-arch | |
| Observabilité | structlog JSON, `/healthz` `/readyz`, tables `agent_runs`/`llm_calls`, métriques psutil | Prometheus/Grafana en P6 |

## 3. Diagramme

```
                       ┌──────────────── CEO (navigateur) ─────────────────┐
                       │                                                   │
                 [Caddy – VPS uniquement : TLS, même origine, headers sécu]
                       │ /                                  │ /api, /api/events (SSE)
              ┌────────▼────────┐                  ┌────────▼─────────────────────┐
              │ dashboard (Next)│ ── fetch typé ──▶│ api (FastAPI)                │
              │ aucun secret    │                  │ auth, RBAC, validation,       │
              └─────────────────┘                  │ approbations, SSE             │
                                                   └───────┬───────────────┬──────┘
                                                           │ SQL           │ LISTEN
                                         ┌─────────────────▼───────────────▼───────┐
                                         │ PostgreSQL : métier + file task_runs +   │
                                         │ audit (append-only) + mémoire (FTS)      │
                                         └─────────────────▲───────────────▲───────┘
                                                           │ SKIP LOCKED   │ NOTIFY
                                                   ┌───────┴───────────────┴──────┐
                                                   │ worker (même package aicos)  │
                                                   │ moteur d'agents, Cost Guard, │
                                                   │ registre d'outils, limites   │
                                                   └───────┬──────────────┬───────┘
                                       HTTP (allowlist)    │              │ (P4+) exécution isolée
                                   ┌───────────────────────▼───┐   ┌──────▼──────────────────────┐
                                   │ LLM Router                │   │ sandbox conteneur sans       │
                                   │ ├ Ollama local (opt.)     │   │ réseau, rootless, CPU/RAM    │
                                   │ ├ OpenAI-compatible free  │   │ limités                      │
                                   │ └ payant : DÉSACTIVÉ      │   └─────────────────────────────┘
                                   └───────────────────────────┘
```

## 9. Modèle de données

Conventions :

- identifiants UUID v7 ;
- colonnes `created_at` et `updated_at` partout ;
- **`business_unit_id NOT NULL` sur toute donnée scopée**. La direction centrale est la BU spéciale `HQ` ([ADR-0002](../adr/0002-postgres-source-of-truth.md)).

| Domaine | Tables |
|---|---|
| Identité / accès | `users`, `sessions`, `roles`, `role_bindings` (sujet humain ou agent → rôle → BU) |
| Organisation | `business_units`, `departments`, `org_positions` |
| Agents | `agents`, `agent_instruction_versions` (immuables ; l'agent référence sa version active, ou aucune), `agent_permissions` (écriture CEO seulement), `agent_tool_grants`, `agent_model_configs`, `agent_status_events` (ajout seul), `workers` (heartbeat) |
| Travail | `projects`, `tasks` (`idempotency_key`, `delegation_depth`, livrable requis), `task_dependencies`, `task_runs` (file : `lease_until`, `attempt`, `heartbeat_at` ; version d'instructions épinglée), `task_events`, `deliverables` |
| Exécution IA | `agent_runs`, `llm_calls` (tokens, latence, coût estimé, quota), `tool_calls` (entrée, sortie, décision de politique) |
| Communication | `conversations`, `messages`, `notifications` |
| Gouvernance | `action_requests` (payload canonique, `payload_sha256`), `approvals` (`expires_at`, `consumed_at`), `audit_log` (append-only, chaîné par hash) |
| Mémoire | `memory_items` (scope, type, `tsvector`, ACL), `documents` |
| Finance | `ledger_entries` (`nature` ∈ {réel, prévisionnel, estimé}), `budgets`, `spend_requests`, `provider_quotas` |
| Business (P3) | `products`, `customers`, `kpis`, `kpi_values`, `business_plans`, `hiring_proposals`, `launch_proposals` |

### Statuts

- **Agent** : `idle`, `thinking` (appel LLM en cours), `working` (outil en cours), `waiting` (approbation, réponse ou quota), `blocked`, `error`, `offline` (exclusivement : plus de heartbeat du worker). Une panne du fournisseur LLM est un signal de santé distinct, qui ne rend pas à elle seule l'agent `offline` : run et agent `waiting` pendant un retry ; après un échec terminal, run `failed` et agent `error`, puis agent `idle` si le worker reste sain. Ces statuts sont posés **uniquement par le runtime** ([ADR-0020](../adr/0020-agent-status-and-worker-heartbeat.md)).
- **Tâche** : `backlog`, `pending`, `assigned`, `in_progress`, `waiting_approval`, `blocked`, `completed` (exige un livrable ou un résultat documenté), `failed`, `cancelled`.
- **Run** : l'état terminal d'échec est `failed`, distinct de l'état runtime `error` de l'agent (TS-020, TS-024).

## 10. Relations

```
business_units 1─* projects 1─* tasks *─* tasks (task_dependencies)
business_units 1─* departments 1─* agents ─* agent_instruction_versions
agents *─* business_units (via agent_permissions / role_bindings)
agents 1─* agents (superviseur)            tasks 1─* tasks (sous-tâches)
tasks 1─* task_runs 1─* agent_runs 1─* llm_calls / tool_calls
tasks 1─* deliverables     tasks 1─1 conversations 1─* messages
action_requests 1─* approvals (une décision valide max, single-use)
tool_calls ─? action_requests     ledger_entries *─1 business_units
memory_items *─1 scope (agent|department|business_unit|global)
audit_log ← toutes les mutations (acteur, cible, avant/après, hash précédent)
```

## 11. Organisation initiale

Phase 1 : 3 agents réels, tous dans la BU `HQ`.

1. **COO / Chief of Staff** : reçoit les demandes du CEO, les décompose, assigne et fait le reporting.
2. **Head of Strategy** : recherche et analyse sur des documents fournis. La recherche web arrive en P2.
3. **CTO-agent** : specs, revues d'architecture, rédaction technique. Il n'exécute pas de code avant la sandbox (P4).

Le CFO-agent arrive en P5, en lecture seule du ledger. Les autres postes passeront par l'AI Hiring System (P3).

## 12. Arborescence

```
ai-company-os/
  apps/dashboard/              # Next.js
  backend/                     # un seul projet Python (uv), deux points d'entrée
    src/aicos/
      api/  worker/  domain/  governance/  agents/
      providers/  tools/  memory/  db/
    migrations/  tests/
  packages/api-client/         # TS généré depuis OpenAPI
  infrastructure/docker/ caddy/ scripts/ monitoring/
  docs/architecture/ adr/ security/ operations/
  compose.yaml  compose.override.yaml  .env.example
```

Voir [ADR-0001](../adr/0001-monorepo-structure.md).
