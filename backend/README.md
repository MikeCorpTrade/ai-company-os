# Backend `aicos`

Un seul projet Python (ADR-0001), géré avec [uv](https://docs.astral.sh/uv/), avec deux points
d'entrée : l'API FastAPI (`aicos-api`) et le worker (`aicos-worker`).

## Configuration

Variables d'environnement préfixées `AICOS_` (ou fichier `.env`, jamais commité) :

| Variable | Défaut | Rôle |
|---|---|---|
| `AICOS_DATABASE_URL` | **aucun (obligatoire, secret)** | URL PostgreSQL |
| `AICOS_ENV` | `dev` | `dev`, `test` ou `prod` |
| `AICOS_API_HOST` / `AICOS_API_PORT` | `127.0.0.1` / `8000` | Écoute de l'API |
| `AICOS_WORKER_POLL_INTERVAL_SECONDS` | `1.0` | Intervalle de polling du worker |

Aucune variable secrète n'a de valeur par défaut : si elle manque, le démarrage échoue.

## Commandes

```bash
uv sync                          # installe Python 3.13 et les dépendances (uv.lock)
uv run ruff check .              # lint
uv run ruff format --check .     # format
uv run mypy src tests            # typage strict
uv run pytest --cov              # tests + couverture ≥ 80 % de domain/ et governance/ (comme la CI)

AICOS_DATABASE_URL=... uv run aicos-api      # API sur http://127.0.0.1:8000/healthz
AICOS_DATABASE_URL=... uv run aicos-worker   # worker (Ctrl+C ou SIGTERM pour l'arrêter)
```
