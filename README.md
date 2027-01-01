# AI Company OS

Système d'exploitation d'entreprise piloté par des agents IA, sous contrôle stratégique, financier et décisionnel d'un CEO humain.

> **Statut : Phase 1 (MVP) en cours.** Livrés : le socle technique (E0) et la gestion des agents, API et écrans (E2, sauf ce qui dépend des tâches et des runs, et une partie d'E34). Les agents n'exécutent encore aucun travail : tâches, moteur d'exécution et fournisseurs LLM restent à développer (E3 à E6). Usage local uniquement, sans authentification. Détail : [PROGRESS.md](PROGRESS.md).

## Principes

- **PostgreSQL est la source de vérité.** Les limites (permissions, budgets, quotas, délégation) sont appliquées par le backend, jamais par les prompts seuls.
- **Human-in-the-loop** : toute action sensible exige une approbation du CEO liée au hash de l'action exacte, expirante et à usage unique.
- **Budget 0 € par conception** : stack open source, fournisseurs payants désactivés par défaut (Cost Guard).
- **Croissance progressive** : 3 agents au MVP, puis une extension par phases validées.

## Ce qui fonctionne aujourd'hui

Dans le dashboard, sur `http://127.0.0.1:3000/agents` :

- créer, modifier, rechercher et filtrer des agents ;
- écrire leurs instructions, comparer les versions, en activer ou en restaurer une ;
- accorder et révoquer des permissions, par capacité et Business Unit ;
- désactiver, réactiver ou supprimer un agent, avec un motif.

Le choix d'un modèle LLM est prêt, mais le catalogue reste vide tant que le fournisseur n'est pas choisi (TS-030).

## Documentation

| Sujet | Document |
|---|---|
| État d'avancement | [PROGRESS.md](PROGRESS.md) |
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

## Démarrer la stack

Prérequis : Docker Engine et le plugin Compose (pas Docker Desktop, voir [licences](docs/licenses.md)).

```bash
cp .env.example .env        # puis remplacer les deux mots de passe (openssl rand -hex 32, deux fois)
docker compose --profile core up -d --build --wait   # db, migrations, api, worker, dashboard
curl http://127.0.0.1:8000/healthz                   # API ; dashboard sur http://127.0.0.1:3000
docker compose --profile core down                   # arrêt (-v efface aussi la base)
```

- `make up` et `make down` sont les raccourcis des commandes de démarrage et d'arrêt.
- Le service `migrate` applique les migrations, puis prépare le rôle PostgreSQL `aicos_app`, avant le
  démarrage de l'API et du worker.
- **Installation antérieure au 2027-01-01** : ajouter `POSTGRES_APP_PASSWORD` au fichier `.env`, avec une
  nouvelle valeur, puis lancer `make up`. Les données sont conservées.
- Seuls l'API et le dashboard sont publiés, sur `127.0.0.1` uniquement ; PostgreSQL ne l'est pas.
  En développement, `docker compose -f compose.yaml -f compose.dev.yaml --profile core up -d`
  le publie sur `127.0.0.1:5432` (pour `psql` ou `uv run alembic …` depuis l'hôte).
- L'API et le dashboard n'acceptent que les noms `localhost` et `127.0.0.1` (TS-014) : toute autre
  adresse reçoit une erreur 403. Après une mise à jour du code, garder `--build`.
- Profils `llm-local` (Ollama) et `proxy` (Caddy, VPS) : réservés, encore sans service
  ([ADR-0010](docs/adr/0010-deployment-local-first.md)).

## Licence

Tous droits réservés. Le code est public en lecture, mais aucune licence de réutilisation n'est accordée à ce stade.
