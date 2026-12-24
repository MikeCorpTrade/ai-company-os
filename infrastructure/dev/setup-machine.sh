#!/usr/bin/env bash
# TS-011 — préparation de la machine de dev (Ubuntu 26.04, disque 25 Go non extensible).
# À lancer depuis un vrai terminal (pas via « ! » dans Claude Code) :
#   sudo bash infrastructure/dev/setup-machine.sh
set -euo pipefail
apt-get() { command apt-get -o DPkg::Lock::Timeout=600 "$@"; }
TARGET_USER="${SUDO_USER:?lancer via sudo}"
echo "== Espace avant"; df -h / | tail -1

echo "== 1. Récupération d'espace"
apt-get clean
journalctl --vacuum-size=100M >/dev/null
if command -v snap >/dev/null 2>&1; then
  snap set system refresh.retain=2
  snap list --all | awk '/disabled/{print $1, $3}' | while read -r name rev; do
    if snap remove "$name" --revision="$rev" >/dev/null; then
      echo "  snap $name rév. $rev supprimée"
    else
      echo "  snap $name rév. $rev : suppression impossible, ignorée"
    fi
  done
fi

echo "== 2. Swap zram 4 Go (aucun disque consommé)"
apt-get update -qq
apt-get install -y -qq zram-tools >/dev/null
cat > /etc/default/zramswap <<'EOF'
ALGO=zstd
SIZE=4096
PRIORITY=100
EOF
systemctl restart zramswap

echo "== 3. Docker Engine + Compose (dépôt officiel, pas Docker Desktop)"
apt-get install -y -qq ca-certificates curl >/dev/null
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc
. /etc/os-release
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu ${VERSION_CODENAME} stable" \
  > /etc/apt/sources.list.d/docker.list
apt-get update -qq
apt-get install -y -qq docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin >/dev/null
mkdir -p /etc/docker
cat > /etc/docker/daemon.json <<'EOF'
{
  "log-driver": "json-file",
  "log-opts": { "max-size": "10m", "max-file": "3" }
}
EOF
systemctl restart docker
usermod -aG docker "$TARGET_USER"
apt-get clean

echo "== Vérifications"
# Sortie capturée avant le grep : pas de SIGPIPE sous pipefail.
hello="$(docker run --rm hello-world)"
grep -m1 "Hello from Docker" <<<"$hello"
docker compose version
swapon --show
echo "== Espace après"; df -h / | tail -1
echo "OK. Déconnecte-toi/reconnecte-toi (ou 'newgrp docker') pour utiliser docker sans sudo."
