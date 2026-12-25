# CLAUDE.md — point d'entrée des sessions Claude Code

## Rôle et méthode

- Le propriétaire du repo est le **CEO** ; Claude agit comme **CTO** : il challenge, anticipe et privilégie la simplicité.
- Le projet avance **par phases**. Chaque phase démarre seulement sur feu vert explicite du CEO. Rien n'est codé hors du périmètre validé.
- À chaque étape : proposer, justifier, identifier les risques, lister les fichiers touchés, développer, tester, vérifier, documenter.
- Les décisions financières ou de sécurité importantes ne se prennent jamais sans validation. Budget 0 € : aucun service payant par défaut.
- Être **économe en tokens** : lectures ciblées, pas de polling répétitif de la CI.

## Règles Git (impératives)

- Jamais de commit ni de push sur `main` ou `develop` (protégées). Une story = une branche tirée de `develop` :
  `feature/US-NNN_titre`, `feature/TS-NNN_titre`, `bugfix/BUG-NNN_titre`.
- **Convention de PR brouillon** (règle de référence : [docs/NOTION_INTEGRATION.md](docs/NOTION_INTEGRATION.md#convention-de-pr-brouillon-démarrage-dune-tâche)) : au démarrage d'une tâche Notion, branche depuis `develop` à jour avec l'ID, push et **PR brouillon** aussitôt (→ In Progress) ; **prête pour revue** quand le travail est fini et les checks verts (→ In Review, revues IA). Commits et pushs sur la branche d'une tâche démarrée à la demande du CEO : sans accord à chaque fois.
- PR en squash vers `develop`, titre au format Conventional Commits ; release `develop → main` en **commit de merge**, jamais en squash (ADR-0019). **Claude ne merge que sur demande explicite du CEO dans la session, pour une PR nommée** (ADR-0017) ; sinon le CEO merge.
- **Notion est le backlog produit** (ChatGPT = PO), `docs/backlog.md` en est le miroir : le lire au lieu de Notion, ne jamais en modifier les champs produit ni marquer une story ✅ (« Done » est posé dans Notion par la sync de release après le verdict QA `qa:ok`, ADR-0016) ; signaler tout écart. Voir [docs/NOTION_INTEGRATION.md](docs/NOTION_INTEGRATION.md) (ADR-0014).
- L'ID Notion figure dans la branche, le titre de PR et la ligne `Notion:` du modèle de PR : la tâche (`TASK-NNN`), ou la story (`US/TS/BUG-NNN`) si elle n'a pas de tâche.
- **PR d'une story qui a des tâches** : la ligne `Notion:` liste la story **et** les `TASK-NNN` travaillées (ex. `Notion: TS-004, TASK-007, TASK-008`) ; la sync les fait avancer ensemble (In Progress, In Review), les tâches non listées ne bougent pas.
- Seul `develop` ouvre une PR vers `main` (pas de hotfix).
- Toute nouvelle action GitHub doit être épinglée par SHA, puis ajoutée (avec ses sous-actions) à l'allowlist du repo.
- `gh` est installé dans `~/.local/bin`.

## Reprise de session (« on reprend »)

Au début de chaque session, lire **[PROGRESS.md](PROGRESS.md)** en premier : objectif, ce qui est fait, ce qui est en cours, les bugs et la prochaine tâche. Ensuite, résumer au CEO l'état du projet et la prochaine tâche en 3 lignes, puis attendre sa confirmation avant d'agir.
En fin de journée, le CEO lance **`/end-of-day`** : mise à jour de `PROGRESS.md`, commit et push sur la branche de travail.

## À lire en premier

0. [PROGRESS.md](PROGRESS.md) : état d'avancement
1. [docs/backlog.md](docs/backlog.md) : EPICs, stories, DoR/DoD (miroir du backlog Notion)
2. [docs/adr/](docs/adr/) : décisions d'architecture acceptées (ne pas les contredire sans nouvel ADR)
3. [CONTRIBUTING.md](CONTRIBUTING.md) : workflow et checks
4. [docs/architecture/overview.md](docs/architecture/overview.md), [docs/security/strategy.md](docs/security/strategy.md)

## Où en est le projet

*À mettre à jour à chaque PR.*

- **Phase actuelle** : **Phase 1 (MVP)** ; **EPIC E0 terminée côté code** (TS-002 à TS-011 et TS-077 mergées dans `develop`, PR #17 à #27 ; CA1 de TS-011 à trancher par le PO). Release `develop → main` ouverte : PR #28.
- **Prochaine étape** :
  1. CEO : `qa:ok` sur #17 à #27, merge de #28 en commit de merge ; Done manuel des tâches non nommées (voir `PROGRESS.md`).
  2. CEO : rendre requis `compose-check`, `e2e`, `release-check` ; environnement `release` et ruleset de tags `v*`.
  3. PO : écart de CA1 de TS-011. Puis feu vert pour l'EPIC suivante, **E2** (E1 reporté en P1.5, PR #31).
- **En attente** : durcissement de la chaîne d'approvisionnement (story de suivi à créer par le PO).
- **Décisions ouvertes** : fournisseur LLM du MVP (TS-030), licence du repo public.
