# PROGRESS — AI Company OS

*Dernière mise à jour : 2026-12-19. Fichier mis à jour par la commande `/end-of-day`.*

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
  - `main` (production) et `develop` (intégration, branche par défaut) protégées par rulesets : PR obligatoire, pas de bypass, conversations de revue à résoudre ; `develop` en squash uniquement et historique linéaire, `main` en commit de merge uniquement (ADR-0019, depuis le 2026-12-18) ;
  - 5 checks requis ;
  - secret scanning avec push protection, Dependabot, signalement privé de vulnérabilités ;
  - actions GitHub sur allowlist, épinglées par SHA ;
  - hook local `pre-push` qui bloque `main` et `develop` ;
  - push direct testé et refusé (hook local et GitHub).
- **CI de gouvernance et de sécurité** (dans la PR #1) : `branch-name`, `target-branch`, `pr-title`, `gitleaks`, `trivy`, tous au vert.
- **Reprise de session** : `CLAUDE.md`, `PROGRESS.md` et commande `/end-of-day`. La commande a été exécutée avec succès le 2026-12-13.

## Fonctionnalités en cours

- **TS-001 — Pipeline de gouvernance et revue IA** : PR #1 `feature/TS-001_pipeline-gouvernance-et-revue-ia` → `develop`, **mergée** le 2026-12-16 et livrée sur `main` par la release PR #8 ; tâches TASK-001, TASK-002 et TASK-003 vérifiées implémentées le 2026-12-20.
  - Fait : workflows `pr-governance`, `security`, `ai-review` (deux agents indépendants, revue à la demande via le label `ai-review`, Sonnet, 20 tours maximum, outils d'écriture et web interdits).
  - État : les 5 checks requis sont au vert ; depuis le nouveau token (2026-12-16), `ai-code-review` et `ai-security-review` tournent et le workflow publie leurs deux synthèses.
  - Agents durcis le 2026-12-16 : lecture seule (`Read` avec interdictions, `gh pr diff/view`), pas de commentaire direct ; le workflow publie la synthèse après contrôle anti-secret.
  - **Mergée** dans `develop` le 2026-12-16 (squash `8baea27`).

- **TS-073 — Synchronisation Notion sécurisée et release `develop → main` uniquement** : PR #5 `chore/TS-073_notion-sync` → `develop` (empilée sur la PR #1 ; remplace les PR #3 et #4).
  - Fait : sync GitHub → Notion corrigée (script lu depuis la base, IDs exacts, statuts uniquement vers l'avant, avertissement si Notion est indisponible, 19 tests), plus de `hotfix/*`, outils des agents IA restreints, ADR-0014 (la 14ᵉ ADR), `docs/NOTION_INTEGRATION.md`.
  - Retours des agents IA du 2026-12-16 traités (réponse Notion non JSON, colonne titre configurable, permissions, outils de l'agent).
  - Repli d'amorçage des consignes retiré : elles viennent uniquement de `develop`.
  - Secrets protégés (ADR-0015) : relais `pr-event.yml` sans secret ; synchronisation Notion et revues IA en `workflow_run` depuis `develop`, secrets dans les environnements `notion` et `ai-review` limités à `develop`.
  - **Mergée** dans `develop` le 2026-12-16 (PR #5, squash `8e010d2`) ; première synchronisation réelle réussie (environnement `notion`).
  - Suite : PR #6 (convention de PR brouillon, ADR-0017), en revue.
- **TS-075 — Identifiants canoniques et sync GitHub ↔ Notion fiable** (TASK-039 à TASK-043) : **terminée et livrée** (PR #9, release #10 ; Done dans Notion).
  - Résolution par la seule propriété `Canonical ID`, limitée à la base du préfixe et au projet ; IDs introuvables et ambigus signalés, jamais mis à jour ; statuts terminaux par base (bug livré → Closed) ; une story n'est Done que quand toutes ses tâches le sont ; fixtures de production.
  - **Prérequis avant effet réel** : `Canonical ID` à renseigner dans Notion (ChatGPT) pour les enregistrements qui n'en ont pas (TS-001…074, une partie des US, tous les bugs, TASK-031…038).
  - Portage dans Wealth Quest (TS-077, TASK-045 à 049) : après la migration `workflow_run` du CEO (TASK-044).
  - Mergée (#9) et livrée sur `main` (release #10, 2026-12-18) après le back-merge #11 ; `qa:ok` posé sur la PR #9 : TASK-039 à 043 et TS-075 passés à Done par la sync.
  - Releases en commit de merge (ADR-0019, PR #13) : dernier back-merge PR #12 ; rulesets réglés par le CEO (`develop` : squash et historique linéaire ; `main` : commit de merge).
  - Audit du 2026-12-19 : `main` est ancêtre de `develop`, release d'essai sans conflit, CI verte, aucune PR ouverte, sync Notion sans référence introuvable ni ambiguë.

## Bugs connus

- ~~**BUG — Agents IA de revue en échec `401 OAuth access token is invalid`.**~~ **Corrigé le 2026-12-16** : le CEO a réenregistré un nouveau `CLAUDE_CODE_OAUTH_TOKEN`. Après relance des jobs sur la PR #5, `ai-code-review` et `ai-security-review` passent et publient leurs deux commentaires. Cause : l'ancien token était refusé (échec en 30 ms, aucun appel au modèle).
- ~~*(attendu, sans action)* Dependabot `github-actions` échoue sur `develop` tant que la PR #1 (qui ajoute les workflows) n'est pas mergée.~~ **Sans objet** : la PR #1 est mergée depuis le 2026-12-16 ; aucune exécution Dependabot dans les 100 dernières exécutions Actions (vérifié le 2026-12-20).

## Prochaine tâche à réaliser

1. **CEO** : supprimer les secrets de dépôt `NOTION_API_KEY` et `CLAUDE_CODE_OAUTH_TOKEN` s'ils existent encore.
2. **Claude** (si demandé) : poser le label `ai-review` sur une PR pour relancer les agents après des corrections.
3. **PO / CEO** : ajouter TS-073 et TS-075 au miroir `docs/backlog.md` ; renseigner les `Canonical ID` manquants dans Notion (ChatGPT).
4. **Claude** : porter la sync dans Wealth Quest (TS-077, TASK-045 à 049) dès que le CEO confirme la migration TASK-044.
5. **CEO** : donner le feu vert pour la **Phase 1**. Elle commence par TS-011 (disque de la VM ≥ 40 Go, swap, Docker Engine), puis TS-002 à TS-004 (squelettes) et TS-005 à TS-008 (CI complète).

## Dernières décisions techniques

| Date | Décision | Référence |
|---|---|---|
| 2026-12-13 | File de jobs sur PostgreSQL (SKIP LOCKED, baux) au lieu d'ARQ/Valkey | ADR-0004 |
| 2026-12-13 | Backend Python unique (API et worker), client TS généré depuis OpenAPI | ADR-0001 |
| 2026-12-13 | Développement local d'abord, Oracle reporté en P6 (free tier réduit à 2 OCPU / 12 Go) | ADR-0010 |
| 2026-12-13 | Repo **public** (la protection de branche gratuite l'exige), licence « tous droits réservés » | ADR-0013 |
| 2026-12-13 | Revue IA via Claude Code Action (abonnement du CEO), consignes lues depuis la branche de base | ADR-0013 |
| 2026-12-13 | Économie de tokens : revue IA à l'ouverture de la PR ou via le label `ai-review`, jamais à chaque push ; Sonnet | CONTRIBUTING.md |
| 2026-12-13 | Le CEO merge, Claude ne merge jamais | CLAUDE.md (précisé par ADR-0017) |
| 2026-12-16 | Notion = backlog produit, `docs/backlog.md` = miroir ; release `develop → main` uniquement | ADR-0014 |
| 2026-12-16 | Aucun secret dans les workflows de PR ; secrets en environnements limités à `develop`, workflows `workflow_run` | ADR-0015 |
| 2026-12-16 | Done automatique : tâche Done quand sa PR a `qa:ok` et est livrée sur `main` ; story Done quand ses tâches sont terminées | ADR-0016 |
| 2026-12-17 | Convention de PR brouillon (In Progress dès la branche) ; Claude merge seulement sur demande explicite du CEO, PR par PR | ADR-0017 |
| 2026-12-18 | Sync Notion par `Canonical ID` seul, statuts terminaux par base, bug livré → Closed | ADR-0018 |
| 2026-12-18 | Releases `develop → main` en commit de merge (plus de back-merge) ; squash uniquement vers `develop` | ADR-0019 |

**Décisions ouvertes** : fournisseur LLM du MVP (TS-030), licence du repo public.
