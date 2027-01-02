# Architecture Decision Records

Format MADR court. Un ADR n'est jamais modifié après son acceptation : on le remplace par un nouvel ADR (statut « Remplacé par ADR-NNNN »).

| ADR | Décision | Statut |
|---|---|---|
| [0001](0001-monorepo-structure.md) | Monorepo, backend Python unique, client TS généré | Accepté |
| [0002](0002-postgres-source-of-truth.md) | PostgreSQL source de vérité, BU HQ, scope obligatoire | Accepté |
| [0003](0003-home-orchestration-engine.md) | Moteur d'orchestration maison | Accepté |
| [0004](0004-postgres-job-queue.md) | File de jobs sur PostgreSQL (pas ARQ/Valkey) | Accepté |
| [0005](0005-llm-provider-layer.md) | Couche fournisseurs LLM OpenAI-compatible | Accepté (fournisseur MVP ouvert) |
| [0006](0006-hash-bound-approvals.md) | Approbations liées au hash | Accepté |
| [0007](0007-backend-enforced-cost-guard.md) | Cost Guard côté backend | Accepté |
| [0008](0008-capability-based-tools.md) | Outils à capacités, aucun accès hôte | Accepté |
| [0009](0009-memory-fts-first.md) | Mémoire FTS d'abord | Accepté |
| [0010](0010-deployment-local-first.md) | Local d'abord, Compose identique, multi-arch | Accepté |
| [0011](0011-realtime-sse.md) | SSE + LISTEN/NOTIFY | Accepté |
| [0012](0012-session-auth.md) | Sessions serveur | Accepté |
| [0013](0013-git-workflow-and-ci.md) | Workflow Git, protection, CI/CD | Accepté, hotfix remplacé par 0014, merge remplacé par 0024, merge vers `main` remplacé par 0019 |
| [0014](0014-notion-backlog-and-release-flow.md) | Backlog produit dans Notion, release `develop → main` uniquement | Accepté, identité des IDs précisée par 0018 |
| [0015](0015-secrets-in-branch-restricted-environments.md) | Secrets dans des environnements limités à `develop`, workflows `workflow_run` | Accepté |
| [0016](0016-release-and-qa-set-done.md) | « Done » dans Notion = release vers `main` + verdict QA (`qa:ok`) | Accepté, complétion et statuts précisés par 0018 |
| [0017](0017-claude-merges-on-ceo-call.md) | Claude merge seulement sur demande explicite du CEO, PR par PR | Remplacé par 0024 |
| [0018](0018-canonical-id-and-per-database-statuses.md) | Sync Notion : identité par `Canonical ID`, statuts terminaux propres à chaque base | Accepté |
| [0019](0019-merge-commit-releases.md) | Releases `develop → main` par commit de merge ; squash uniquement vers `develop` | Accepté |
| [0020](0020-agent-status-and-worker-heartbeat.md) | Statuts des agents, heartbeat du worker et reprise des runs | Accepté |
| [0021](0021-task-run-llm-audit-contracts.md) | Contrats entre agents, tâches, runs, LLM, outils et audit | Accepté, §§2/5/6/8/10 précisés par 0023 |
| 0022 | Non attribué : proposition sur l'audit des profils, retirée avant merge (PR #78) et reprise par 0023 §5 | Retiré |
| [0023](0023-po-backlog-corrections.md) | Arbitrages PO sur E2/E3/E4, LLM, audit et historique | Accepté |
| [0024](0024-claude-merges-when-green.md) | Claude crée ses PR et les merge dès qu'elles sont vertes | Accepté |
