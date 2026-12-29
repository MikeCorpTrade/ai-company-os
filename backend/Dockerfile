# Image du backend (API et worker, TS-004). Construite depuis backend/ :
#   docker build -t aicos-backend backend
# Multi-stage : uv n'est présent que dans l'étape de build ; l'image finale ne contient que
# Python, l'environnement virtuel (dépendances de prod du lockfile) et les migrations.

# python:3.13-slim (Debian trixie), index multi-arch amd64/arm64 épinglé par digest.
ARG PYTHON_IMAGE=python:3.13-slim-trixie@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f

FROM ${PYTHON_IMAGE} AS build
# uv épinglé (même version que la CI) ; aucun cache pip ni uv conservé.
ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    UV_NO_CACHE=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/app/.venv
RUN pip install uv==0.14.0
WORKDIR /src
# Dépendances d'abord (couche réutilisée tant que le lockfile ne change pas), puis le projet.
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
RUN uv sync --frozen --no-dev --no-editable

FROM ${PYTHON_IMAGE}
# AICOS_NETWORK_MODE=container autorise l'écoute sur 0.0.0.0, donc sur le réseau interne (TS-014).
ENV PATH=/app/.venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    AICOS_NETWORK_MODE=container \
    AICOS_API_HOST=0.0.0.0
RUN groupadd --system --gid 10001 aicos \
    && useradd --system --uid 10001 --gid aicos --no-create-home --shell /usr/sbin/nologin aicos
WORKDIR /app
COPY --from=build /app/.venv /app/.venv
COPY alembic.ini ./
COPY migrations ./migrations
USER 10001:10001
EXPOSE 8000
# Sonde de l'API ; le worker la remplace dans compose.yaml (fichier de battement de cœur).
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2).status == 200 else 1)"]
CMD ["aicos-api"]
