#!/usr/bin/env bash
# Build d'une image de release pour UNE architecture, sur un runner natif de cette architecture
# (TS-009). Utilisé par release-check.yml (dry-run, sans push) et release.yml (push par digest).
#
#   build-image.sh <backend|dashboard> <amd64|arm64> check
#   build-image.sh <backend|dashboard> <amd64|arm64> push <dépôt GHCR> <version> <fichier digest>
#
# Le build est identique dans les deux modes : même builder BuildKit épinglé, mêmes labels OCI
# (sauf `org.opencontainers.image.version` : `sha-…` en check, la version SemVer en push),
# même SBOM (SPDX, scanner syft épinglé) et même attestation de provenance (mode=max : elle publie
# les build-args, donc jamais de secret en --build-arg ; utiliser --secret). Seule la
# sortie change : archive OCI jetée (check) ou push par digest sans tag (push) ; release.yml
# assemble ensuite l'index multi-arch et pose les tags.
set -euo pipefail

# Images de l'outillage BuildKit, épinglées par digest d'index multi-arch.
BUILDKIT_IMAGE="moby/buildkit:v0.35.2@sha256:806a47f64ca083ba5729962932a9a5221cce2caf09948e20e671161835091f0c"
SBOM_SCANNER="docker/buildkit-syft-scanner:1.13.0@sha256:a190379321cf51fba8c284a1834555b55e7bf58d577d574db23370461defc430"

usage() {
  echo "usage: $0 <backend|dashboard> <amd64|arm64> check" >&2
  echo "       $0 <backend|dashboard> <amd64|arm64> push <dépôt> <version> <fichier digest>" >&2
  exit 2
}

[ "$#" -ge 3 ] || usage
component="$1"
arch="$2"
mode="$3"

case "$component" in
  backend)
    context="backend"
    dockerfile="backend/Dockerfile"
    description="AI Company OS : API, worker et migrations (FastAPI, Alembic)"
    ;;
  dashboard)
    context="."
    dockerfile="apps/dashboard/Dockerfile"
    description="AI Company OS : dashboard (Next.js)"
    ;;
  *) usage ;;
esac

case "$arch" in
  amd64 | arm64) ;;
  *) usage ;;
esac

# L'architecture demandée doit être celle du runner : aucune émulation QEMU.
case "$(uname -m)" in
  x86_64) native="amd64" ;;
  aarch64 | arm64) native="arm64" ;;
  *) native="$(uname -m)" ;;
esac
if [ "$native" != "$arch" ]; then
  echo "::error::Build $arch demandé sur un runner $native (pas d'émulation)." >&2
  exit 1
fi

revision="$(git rev-parse HEAD)"
created="$(git show -s --format=%cI HEAD)"
source_url="${GITHUB_SERVER_URL:-https://github.com}/${GITHUB_REPOSITORY:-MikeCorpTrade/ai-company-os}"

case "$mode" in
  check)
    [ "$#" -eq 3 ] || usage
    version="sha-${revision:0:12}"
    output="type=oci,dest=${RUNNER_TEMP:-/tmp}/aicos-${component}-${arch}.tar"
    ;;
  push)
    [ "$#" -eq 6 ] || usage
    repository="$4"
    version="$5"
    digest_file="$6"
    output="type=image,name=${repository},push-by-digest=true,name-canonical=true,push=true"
    ;;
  *) usage ;;
esac

docker buildx version
# Builder docker-container : nécessaire pour les attestations et le push par digest.
docker buildx create --name aicos-release --driver docker-container \
  --driver-opt "image=${BUILDKIT_IMAGE}" --bootstrap --use

metadata="$(mktemp)"
docker buildx build "$context" \
  --file "$dockerfile" \
  --platform "linux/${arch}" \
  --pull \
  --label "org.opencontainers.image.title=aicos-${component}" \
  --label "org.opencontainers.image.description=${description}" \
  --label "org.opencontainers.image.source=${source_url}" \
  --label "org.opencontainers.image.url=${source_url}" \
  --label "org.opencontainers.image.revision=${revision}" \
  --label "org.opencontainers.image.version=${version}" \
  --label "org.opencontainers.image.created=${created}" \
  --attest "type=sbom,generator=${SBOM_SCANNER}" \
  --attest "type=provenance,mode=max" \
  --metadata-file "$metadata" \
  --output "$output"

if [ "$mode" = "check" ]; then
  rm -f "${RUNNER_TEMP:-/tmp}/aicos-${component}-${arch}.tar"
  echo "✅ aicos-${component} linux/${arch} : build, SBOM et provenance OK (rien n'est poussé)."
  exit 0
fi

digest="$(jq -r '."containerimage.digest" // empty' "$metadata")"
if [[ ! "$digest" =~ ^sha256:[0-9a-f]{64}$ ]]; then
  echo "::error::Digest introuvable dans les métadonnées du build." >&2
  cat "$metadata" >&2
  exit 1
fi
printf '%s\n' "$digest" >"$digest_file"
echo "✅ ${repository}@${digest} (linux/${arch}) poussé."
