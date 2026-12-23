# Machine de développement (TS-011)

Procédure reproductible pour préparer la VM de développement d'AI Company OS : Ubuntu 26.04, 4 vCPU, 15 Go de RAM, **disque de 25 Go non extensible** (décision CEO du 2026-12-22).

## 1. Outils utilisateur (sans sudo)

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh                     # uv, dans ~/.local/bin
corepack enable --install-directory ~/.local/bin pnpm                # pnpm, version du champ packageManager
export PATH="$HOME/.local/bin:$PATH"
```

Node 24 et Python 3 sont fournis par le système. uv télécharge lui-même Python 3.13 pour le backend.

## 2. Docker, swap et nettoyage (sudo)

```bash
sudo bash infrastructure/dev/setup-machine.sh
newgrp docker        # ou se déconnecter/reconnecter, pour utiliser docker sans sudo
```

Le script :
1. récupère de l'espace : cache apt, journaux système limités à 100 Mo, anciennes révisions snap supprimées et `refresh.retain=2` ;
2. active un **swap zram** qui n'utilise pas le disque. Constaté le 2026-12-23 : `zramswap` actif à 7,6 Go en lz4, alors que `/etc/default/zramswap` demande 4 Go en zstd. zram ne consomme de la RAM que pour les pages réellement échangées, l'écart est donc sans conséquence ;
3. installe **Docker Engine** et les plugins Compose et Buildx depuis le dépôt apt officiel de Docker, pas Docker Desktop ;
4. limite les logs des conteneurs (`max-size 10m`, `max-file 3`) et ajoute l'utilisateur au groupe `docker` ;
5. vérifie le résultat : `hello-world`, `docker compose version`, `swapon --show` et `df -h /`.

Points d'attention :
- **Le lancer depuis un vrai terminal.** Une commande `!` dans Claude Code n'a pas de TTY, et sudo ne peut alors pas demander le mot de passe.
- Le script attend jusqu'à 10 minutes que le verrou apt se libère, quand `unattended-upgrades` tourne. Il peut être relancé sans risque.
- Tant que la session n'a pas été rouverte, préfixer les commandes docker par `sg docker -c "…"`.

## 3. Vérification (CA1 de TS-011)

```bash
docker run --rm hello-world      # « Hello from Docker! »
docker compose version
swapon --show                    # /dev/zram0
df -h /
```

État au 2026-12-23 : Docker 29.10.2, Compose v5.8.1, zram 7,6 Go, **6,7 Go libres**.

> **Écart à signaler au PO** : le CA1 demande « ≥ 25 Go libres », ce qui est impossible sur un disque de 25 Go. Cible proposée : **≥ 5 Go libres en régime de travail**, garantis par l'hygiène ci-dessous.

## 4. Hygiène disque

- Un seul cache uv et un seul store pnpm : les worktrees réutilisent les fichiers par liens physiques.
- Builds Docker **séquentiels**, jamais en parallèle ; `docker builder prune -f` après chaque série de builds.
- `docker compose --profile core down -v` après les vérifications locales.
- Playwright : Chromium seulement en local, ou E2E en CI uniquement.
- Images arm64 (TS-009) : construites en CI uniquement, jamais en émulation QEMU locale.
- Les worktrees `.claude/worktrees/*` sont supprimés dès que leur PR est mergée.
- **Seuil d'alerte : moins de 3 Go libres** → pause et nettoyage (`docker system df`, `docker image prune`, `uv cache prune`, `pnpm store prune`).
