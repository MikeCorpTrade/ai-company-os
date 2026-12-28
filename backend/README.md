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
| `AICOS_WORKER_HEARTBEAT_FILE` | aucun | Fichier touché à chaque tour du worker (healthcheck Docker) |

Aucune variable secrète n'a de valeur par défaut : si elle manque, le démarrage échoue.

`AICOS_DATABASE_URL` est une URL PostgreSQL standard (`postgresql://user:motdepasse@hôte:5432/base`).
Le driver est [asyncpg](https://github.com/MagicStack/asyncpg) (Apache-2.0), choisi dans
`aicos.db` : psycopg et psycopg2 sont sous LGPL, refusée par défaut ([licences](../docs/licenses.md)).

## Migrations (Alembic)

`alembic.ini` ne contient aucune URL : `migrations/env.py` lit `AICOS_DATABASE_URL`. Chaque
migration doit être réversible ; la CI enchaîne `upgrade head`, `downgrade base`, `upgrade head`.

```bash
uv run alembic upgrade head              # applique les migrations
uv run alembic downgrade base            # les annule toutes
uv run alembic check                     # signale un écart entre les modèles et la base
uv run alembic revision -m "objet"       # nouvelle migration (écrire upgrade ET downgrade)
```

Un nouveau module de modèles doit être importé dans `migrations/env.py`. `alembic check` ne compare
pas les contraintes `CHECK` : `tests/test_agent_migrations.py` compare la table migrée et le modèle
dans le catalogue PostgreSQL.

Dans Docker Compose, le service `migrate` exécute `alembic upgrade head` avant l'API et le worker.

## Tests

`make test` et `uv run pytest` exigent un vrai PostgreSQL (avec pgvector) : s'il est absent ou
injoignable, les tests concernés **échouent**, ils ne sont pas ignorés. Les tests créent leurs
propres bases `aicos_pytest_…` sur le serveur de `AICOS_DATABASE_URL`, puis les suppriment ; la base
nommée dans l'URL n'est ni migrée ni modifiée. Le rôle utilisé doit être superutilisateur (création de
bases et de l'extension `vector`), comme celui de l'image Docker.

PostgreSQL jetable, en mémoire et séparé de la stack Compose (même image que `compose.yaml`) :

```bash
PYTEST_PG_PASSWORD="$(openssl rand -hex 16)"
docker run -d --name aicos-pytest -e POSTGRES_USER=aicos \
  -e POSTGRES_PASSWORD="$PYTEST_PG_PASSWORD" \
  -p 127.0.0.1:55432:5432 --tmpfs /var/lib/postgresql/data \
  pgvector/pgvector:pg17@sha256:5b07d56d9dff59b4dcfa6bb385f1870c9c4a2f30389bab4444e8d361e0739061
export AICOS_DATABASE_URL="postgresql://aicos:${PYTEST_PG_PASSWORD}@127.0.0.1:55432/aicos"
make test                      # depuis la racine du dépôt, une fois PostgreSQL prêt
docker rm -f aicos-pytest      # quand les tests sont finis
```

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
