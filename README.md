# AI Company OS

Système d'exploitation d'entreprise piloté par des agents IA, sous contrôle stratégique, financier et décisionnel d'un CEO humain.

> **Statut : Phase 0 terminée (conception).** Il n'y a pas encore de code applicatif. La Phase 1 (MVP) démarre sur validation explicite du CEO.

## Principes

- **PostgreSQL est la source de vérité.** Les limites (permissions, budgets, quotas, délégation) sont appliquées par le backend, jamais par les prompts seuls.
- **Human-in-the-loop** : toute action sensible exige une approbation du CEO liée au hash de l'action exacte, expirante et à usage unique.
- **Budget 0 € par conception** : stack open source, fournisseurs payants désactivés par défaut (Cost Guard).
- **Croissance progressive** : 3 agents au MVP, puis une extension par phases validées.

## Documentation

| Sujet | Document |
|---|---|
| Vision, architecture, modèle de données, arborescence | [docs/architecture/overview.md](docs/architecture/overview.md) |
| Orchestration et modèles IA | [docs/architecture/orchestration-and-models.md](docs/architecture/orchestration-and-models.md) |
| Cost Guard | [docs/architecture/cost-guard.md](docs/architecture/cost-guard.md) |
| Sécurité | [docs/security/strategy.md](docs/security/strategy.md) |
| Hébergement et ARM64 | [docs/operations/hosting.md](docs/operations/hosting.md) |
| Licences | [docs/licenses.md](docs/licenses.md) |
| Roadmap, MVP, risques | [docs/roadmap.md](docs/roadmap.md) |
| Backlog (EPICs, US, TS) — miroir de Notion | [docs/backlog.md](docs/backlog.md) |
| Notion, GitHub, Claude Code, ChatGPT : rôles et synchronisation | [docs/NOTION_INTEGRATION.md](docs/NOTION_INTEGRATION.md) |
| Décisions d'architecture | [docs/adr/](docs/adr/) |
| Contribuer (workflow Git, CI) | [CONTRIBUTING.md](CONTRIBUTING.md) |
| Signaler une vulnérabilité | [SECURITY.md](SECURITY.md) |

## Stack cible

Next.js · TypeScript · Tailwind · shadcn/ui · Recharts — FastAPI · Pydantic · SQLAlchemy · Alembic — PostgreSQL (également utilisé comme file de jobs) — LLM via des adaptateurs OpenAI-compatible (Ollama optionnel) — Docker Compose.

## Licence

Tous droits réservés. Le code est public en lecture, mais aucune licence de réutilisation n'est accordée à ce stade.
