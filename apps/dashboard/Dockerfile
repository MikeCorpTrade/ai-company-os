# Image du dashboard Next.js (TS-004). Construite depuis la RACINE du dépôt (workspace pnpm) :
#   docker build -f apps/dashboard/Dockerfile -t aicos-dashboard .
# Le contexte est filtré par apps/dashboard/Dockerfile.dockerignore.
# Multi-stage : l'image finale ne contient que la sortie « standalone » de Next.js (serveur
# Node et dépendances strictement nécessaires), sans pnpm ni dépendances de développement.

# node:24-slim (Debian bookworm), index multi-arch amd64/arm64 épinglé par digest.
ARG NODE_IMAGE=node:24-bookworm-slim@sha256:57701ab7c5e907b8a28c043c4ae5dad66156fc2016bc05602f07d688cf2c0202

FROM ${NODE_IMAGE} AS build
ENV NEXT_TELEMETRY_DISABLED=1 \
    COREPACK_ENABLE_DOWNLOAD_PROMPT=0 \
    CI=1
# pnpm à la version de package.json (« packageManager »), via corepack.
RUN corepack enable
WORKDIR /repo
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
COPY apps/dashboard/package.json apps/dashboard/
# Lockfile figé, aucun script d'installation (pnpm-workspace.yaml : allowBuilds).
RUN pnpm install --frozen-lockfile --ignore-scripts --filter @aicos/dashboard \
    && pnpm store prune
COPY apps/dashboard apps/dashboard
# Origine de l'API vue par le NAVIGATEUR, figée au build (CSP connect-src).
ARG NEXT_PUBLIC_API_URL=http://localhost:8000
ENV NEXT_PUBLIC_API_URL=${NEXT_PUBLIC_API_URL}
RUN pnpm -C apps/dashboard build

FROM ${NODE_IMAGE}
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    HOSTNAME=0.0.0.0 \
    PORT=3000
WORKDIR /app
# Fichiers en lecture seule pour l'utilisateur d'exécution (propriété root).
COPY --from=build /repo/apps/dashboard/.next/standalone ./
COPY --from=build /repo/apps/dashboard/.next/static ./apps/dashboard/.next/static
# Utilisateur non root fourni par l'image node (uid 1000).
USER node
EXPOSE 3000
HEALTHCHECK --interval=10s --timeout=3s --start-period=15s --retries=3 \
    CMD ["node", "-e", "fetch('http://127.0.0.1:3000/').then((r) => process.exit(r.ok ? 0 : 1), () => process.exit(1))"]
CMD ["node", "apps/dashboard/server.js"]
