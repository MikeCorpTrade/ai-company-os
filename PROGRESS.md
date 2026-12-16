# PROGRESS — AI Company OS

*Dernière mise à jour : 2026-12-13 (fin de journée). Fichier mis à jour par la commande `/end-of-day`.*

## Objectif du projet

Construire **AI Company OS** : un système d'exploitation d'entreprise multi-activités dont les opérations sont réalisées par des agents IA, sous le contrôle stratégique, financier et décisionnel d'un CEO humain. Contraintes :
- budget 0 € et logiciels open source ;
- PostgreSQL comme source de vérité ;
- limites appliquées par le backend ;
- approbation humaine liée au hash de chaque action sensible.

Détails : [docs/architecture/overview.md](docs/architecture/overview.md).

## Fonctionnalités terminées

- **Phase 0 — Conception** (validée par le CEO le 2026-12-13) : architecture, 13 ADR, sécurité, Cost Guard, hébergement et ARM64, licences, roadmap, backlog E0 à E21 (`docs/`).
- **Repo GitHub** `MikeCorpTrade/ai-company-os` (public) :
  - `main` (production) et `develop` (intégration, branche par défaut) protégées par rulesets : PR obligatoire, squash uniquement, historique linéaire, pas de bypass, conversations de revue à résoudre ;
  - 5 checks requis ;
  - secret scanning avec push protection, Dependabot, signalement privé de vulnérabilités ;
  - actions GitHub sur allowlist, épinglées par SHA ;
  - hook local `pre-push` qui bloque `main` et `develop` ;
  - push direct testé et refusé (hook local et GitHub).
- **CI de gouvernance et de sécurité** (dans la PR #1) : `branch-name`, `target-branch`, `pr-title`, `gitleaks`, `trivy`, tous au vert.
- **Reprise de session** : `CLAUDE.md`, `PROGRESS.md` et commande `/end-of-day`. La commande a été exécutée avec succès le 2026-12-13.

## Fonctionnalités en cours

- **TS-001 — Pipeline de gouvernance et revue IA** : PR #1 `feature/TS-001_pipeline-gouvernance-et-revue-ia` → `develop`, **pas encore mergée**.
  - Fait : workflows `pr-governance`, `security`, `ai-review` (deux agents indépendants, revue à la demande via le label `ai-review`, Sonnet, 20 tours maximum, outils d'écriture et web interdits).
  - État : les 5 checks requis sont au vert ; depuis le nouveau token (2026-12-16), `ai-code-review` et `ai-security-review` tournent et le workflow publie leurs deux synthèses.
  - Reste : faire fonctionner les agents IA (voir bug ci-dessous), vérifier leurs deux commentaires, puis merge par le CEO.

## Bugs connus

- **BUG — Agents IA de revue en échec `401 OAuth access token is invalid`.**
  - Le secret `CLAUDE_CODE_OAUTH_TOKEN` a été défini deux fois et il est toujours refusé.
  - Hypothèses : token mal copié (retours à la ligne ou troncature), ou abonnement incompatible (Pro ou Max requis).
  - Statut en fin de journée : test local du token **pas encore fait**.
  - Action CEO : tester le token en local avec `CLAUDE_CODE_OAUTH_TOKEN="…" claude -p "réponds juste: ok"`, puis le réenregistrer via le presse-papiers (`xclip -o -selection clipboard | tr -d ' \n\r' | gh secret set CLAUDE_CODE_OAUTH_TOKEN -R MikeCorpTrade/ai-company-os`).
- *(attendu, sans action)* Dependabot `github-actions` échoue sur `develop` tant que la PR #1 (qui ajoute les workflows) n'est pas mergée.

## Prochaine tâche à réaliser

1. **CEO** : corriger le token Claude (voir bug), puis dire « on reprend ».
2. **Claude** : poser le label `ai-review` sur la PR #1, vérifier les commentaires `🤖 Agent Review` et `🛡️ Agent Security`, et traiter leurs retours.
3. **CEO** : résoudre les conversations et merger la PR #1.
4. **CEO** : donner le feu vert pour la **Phase 1**. Elle commence par TS-011 (disque de la VM ≥ 40 Go, swap, Docker Engine), puis TS-002 à TS-004 (squelettes) et TS-005 à TS-008 (CI complète).

## Dernières décisions techniques

| Date | Décision | Référence |
|---|---|---|
| 2026-12-13 | File de jobs sur PostgreSQL (SKIP LOCKED, baux) au lieu d'ARQ/Valkey | ADR-0004 |
| 2026-12-13 | Backend Python unique (API et worker), client TS généré depuis OpenAPI | ADR-0001 |
| 2026-12-13 | Développement local d'abord, Oracle reporté en P6 (free tier réduit à 2 OCPU / 12 Go) | ADR-0010 |
| 2026-12-13 | Repo **public** (la protection de branche gratuite l'exige), licence « tous droits réservés » | ADR-0013 |
| 2026-12-13 | Revue IA via Claude Code Action (abonnement du CEO), consignes lues depuis la branche de base | ADR-0013 |
| 2026-12-13 | Économie de tokens : revue IA à l'ouverture de la PR ou via le label `ai-review`, jamais à chaque push ; Sonnet | CONTRIBUTING.md |
| 2026-12-13 | Le CEO merge, Claude ne merge jamais | CLAUDE.md |

**Décisions ouvertes** : fournisseur LLM du MVP (TS-030), licence du repo public.
