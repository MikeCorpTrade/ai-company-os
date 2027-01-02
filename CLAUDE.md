# CLAUDE.md — point d'entrée des sessions Claude Code

## Rôle et méthode

- Le propriétaire du repo est le **CEO** ; Claude est **CTO**, nommé par le CEO le 2026-12-29 (architecture, décisions techniques, qualité, sécurité, tests, livraison ; rôles : [docs/NOTION_INTEGRATION.md](docs/NOTION_INTEGRATION.md#qui-possède-quoi)) : il challenge, anticipe et privilégie la simplicité.
- Le projet avance **par phases**. Chaque phase démarre seulement sur feu vert explicite du CEO. Rien n'est codé hors du périmètre validé.
- À chaque étape : proposer, justifier, identifier les risques, lister les fichiers touchés, développer, tester, vérifier, documenter.
- Les décisions financières ou de sécurité importantes ne se prennent jamais sans validation. Budget 0 € : aucun service payant par défaut.
- Être **économe en tokens** : lectures ciblées, pas de polling répétitif de la CI.

## Règles Git (impératives)

- Jamais de commit ni de push sur `main` ou `develop` (protégées). Une story = une branche tirée de `develop` :
  `feature/US-NNN_titre`, `feature/TS-NNN_titre`, `bugfix/BUG-NNN_titre`.
- **Convention de PR brouillon** (règle de référence : [docs/NOTION_INTEGRATION.md](docs/NOTION_INTEGRATION.md#convention-de-pr-brouillon-démarrage-dune-tâche)) : au démarrage d'une tâche Notion, branche depuis `develop` à jour avec l'ID, push et **PR brouillon** aussitôt (→ In Progress) ; **prête pour revue** quand le travail est fini et les checks verts (→ In Review, revues IA). Commits et pushs sur la branche d'une tâche démarrée à la demande du CEO : sans accord à chaque fois.
- PR en squash vers `develop`, titre au format Conventional Commits ; release `develop → main` en **commit de merge**, jamais en squash (ADR-0019). **Claude crée ses PR et les merge dès qu'elles sont vertes** (checks réussis, revues IA traitées), vers `develop` et `main`. L'accord du CEO reste nécessaire dans les cas de l'[ADR-0024 §3](docs/adr/0024-claude-merges-when-green.md) : remarque de sécurité ouverte, garde-fou affaibli, règle de merge, dépense, commit d'un tiers.
- **Notion est le backlog produit** (ChatGPT = PO), `docs/backlog.md` en est le miroir : le lire au lieu de Notion, ne jamais en modifier les champs produit ni marquer une story ✅ (« Done » d'une US/TS est posé à la main dans Notion après acceptation ; la sync ne clôt que les tâches et les bugs, ADR-0016) ; signaler tout écart. Voir [docs/NOTION_INTEGRATION.md](docs/NOTION_INTEGRATION.md) (ADR-0014).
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

- **Phase actuelle** : **Phase 1 (MVP)**. EPIC E0 livrée sur `main`. **E2** (agents) et **E34** (UX premium) avancent en parallèle depuis le feu vert du CEO du 2026-12-28.
- **Vague 1 livrée sur `main`** : TASK-057, TS-028 (modèle Agent), TS-029 (API agents), TASK-058 et TASK-059 (thèmes et primitives, TS-078).
- **Vague 2 livrée sur `main`** (PR #60) : TS-014, TS-020, TS-035, TASK-060 et TASK-063 (sans l'historique, voir TASK-077).
- **Vague 3 livrée sur `main`** (PR #67) : TS-036 (permissions), TS-037 (modèle LLM par agent), TS-034 (désactivation et suppression ; TASK-045 est passée dans E3) et TASK-064 (écrans de gestion des agents).
- **Acceptation par le PO** (2026-12-31) : 12 stories d'E2 et 6 d'E34 sont Done. Restent ouvertes en E2 : US-013 et TS-034, dont le CA5 est corrigé ; à accepter par le PO.
- **Vague 4 (E3, E5, E9) terminée**, release vers `main` : PR #87. TS-070, TS-021, TASK-141, TS-031, TS-022 et TS-072 ; à accepter par le PO. Bilan : [docs/vague-4.md](docs/vague-4.md), contrats : ADR-0021 et ADR-0023.
- **Vague 5 en cours** (feu vert du 2027-01-02) : E4 (TS-023, TS-024), API des tâches (US-020 à US-022), TS-032, TS-033 et TASK-045, sans écran. Plan : [docs/vague-5.md](docs/vague-5.md).
- **Pas encore développée** : E1 (reportée en P1.5). Aucun accès distant ou multi-utilisateur avant elle.
- **Décisions ouvertes** : licence du repo public.
- **Détail et prochaines actions** : [PROGRESS.md](PROGRESS.md).
