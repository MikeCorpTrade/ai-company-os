# Backlog Notion et workflow GitHub

Décisions : [ADR-0014](adr/0014-notion-backlog-and-release-flow.md), [ADR-0016](adr/0016-release-and-qa-set-done.md), [ADR-0018](adr/0018-canonical-id-and-per-database-statuses.md). Automatisation :
`.github/workflows/notion-sync.yml` + `.github/scripts/notion_sync.py` (jumeaux des mêmes
fichiers dans `MikeCorpTrade/wealth-quest` : les garder identiques octet pour octet ; seul l'ID
de projet Notion du workflow diffère).

## Qui possède quoi

| Plateforme | Possède | Ne possède pas |
|---|---|---|
| **Notion** | Backlog produit : US, TS, BUG (`NNN`), priorité, périmètre MVP, critères d'acceptation, **statut produit** (« Done » = accepté par le CEO) | Code, branches, résultats de CI |
| **GitHub** | Code, branches, PR, CI/CD, releases, déploiements, docs d'ingénierie, ADR | Priorités, périmètre, acceptation |
| **Claude Code** (CTO, nommé par le CEO le 2026-12-29) | Architecture, décisions techniques, qualité, sécurité, tests, docs techniques, livraison par PR ; peut proposer des changements de backlog ; merge ses propres PR dès qu'elles sont vertes (ADR-0024) | Décisions produit ; toute écriture dans Notion ; autoriser seul une exposition distante ou multi-utilisateur |
| **ChatGPT** (PO) | Roadmap, priorisation, critères d'acceptation, pilotage de la livraison ; seul à créer ou modifier le backlog Notion | Code |
| **CEO** | Autorité stratégique et arbitrages, merges réservés (ADR-0024 §3), réglages du repo, secrets, acceptation finale des US/TS | — |

**Règle de conflit :** Notion gagne pour les champs produit (priorité, périmètre, critères,
Done). GitHub gagne pour les faits d'ingénierie (URL de PR, branche, mergé ou non, CI).

## Le miroir dans le repo (lire celui-ci, pas Notion)

Claude Code ne lit pas Notion : chaque requête Notion entrerait dans son contexte et coûterait
des tokens. [docs/backlog.md](backlog.md) est le **miroir** qu'il lit à la place.

- Les champs produit du miroir viennent de Notion ; Claude ne les modifie pas. En cas d'écart
  avec une demande, il le signale au CEO.
- Claude peut noter l'avancement technique (🟦 En cours, PR #N) mais ne marque jamais une story
  ✅ : « Done » d'une US ou TS est posé à la main dans Notion, après acceptation (ADR-0016).
- Qui change une priorité ou des critères dans Notion (CEO / ChatGPT) met le miroir à jour
  dans une PR `docs/`.

## Cycle de vie

| # | Étape | Où | État |
|---|---|---|---|
| 1 | Besoin créé et priorisé | Notion (ChatGPT / CEO) | Manuel |
| 2 | Traduit en tâche technique | Miroir `docs/backlog.md` | Manuel |
| 3 | Une PR réalise une tâche Notion (`TASK-NNN`) ; une story sans tâche peut être nommée directement | ID dans la branche (imposé par `branch-name`), le titre et la ligne `Notion:` | Imposé par la CI |
| 4 | Démarrage : **PR brouillon** ouverte dès la création de la branche → **In Progress** | Claude Code ([convention](#convention-de-pr-brouillon-démarrage-dune-tâche)) | Convention + sync |
| 5 | Implémentation, commits et pushs sur cette branche | Claude Code | — |
| 6 | Quality gates | `pr-governance`, `security` (+ CI applicative en Phase 1) | Automatisé |
| 7 | PR passée **prête pour revue** → **In Review** ; revues IA | Claude Code, puis sync et `ai-review` | Convention + automatisé |
| 8 | Revue | Agents IA (indicatifs), CEO | Manuel |
| 9 | QA | Verdict `qa:ok` / `qa:ko` sur la PR mergée dans `develop` (agent QA quand l'application existera ; CEO à la main d'ici là) | Manuel pour l'instant |
| 10 | Release | PR `develop → main` mergée en **commit de merge** par le CEO (ADR-0019 ; CD en P6) | Manuel |
| 11 | Done | La sync passe à Done les tâches livrées avec `qa:ok` ; les US/TS restent à valider manuellement dans Notion, même si toutes leurs tâches sont terminées. Les bugs conservent leur clôture automatique QA + release. | Automatisé pour tâches/bugs ; acceptation US/TS manuelle |

Pas de synchronisation avec les GitHub Issues (inutile pour un MVP mono-développeur).

## Convention de PR brouillon (démarrage d'une tâche)

Quand Claude Code démarre une tâche ou une story Notion, dans cet ordre, avant d'écrire le code :

1. Créer la branche depuis `develop` à jour, avec l'ID Notion dans le nom :
   `feature/TASK-NNN_titre-court` (ou `US/TS/BUG-NNN` si la story n'a pas de tâche).
2. La pousser et ouvrir aussitôt une **PR brouillon** vers `develop` : titre Conventional Commits
   avec l'ID, modèle rempli, notamment la ligne `Notion: TASK-NNN`. Le brouillon passe l'élément
   à **In Progress**. GitHub refuse une PR sans commit : le premier commit est le premier petit
   changement réel (test, plan, premier fichier), jamais un commit vide.
   **PR d'une story qui a des tâches** (une PR pour plusieurs tâches de la même story) : la ligne
   `Notion:` liste la story **et** les `TASK-NNN` travaillées, par exemple
   `Notion: TS-004, TASK-007, TASK-008`. Chaque ID nommé suit le statut de la PR (brouillon → In
   Progress, prête → In Review) : la story et ces tâches avancent ensemble. Les tâches de la
   story qui ne sont pas listées ne bougent pas. Test : `test_story_pr_listing_tasks_moves_them_with_the_story`.
3. Ne passer la PR en **prête pour revue** que quand le travail est fini et que les checks
   passent : l'élément passe à **In Review**, et les revues IA tournent (elles ignorent les
   brouillons).

Une fois la tâche démarrée à la demande du CEO, commits et pushs sur sa branche ne demandent pas
d'accord à chaque fois (jamais sur `develop` ni `main`, jamais de force-push). **Claude merge
ses propres PR dès qu'elles sont vertes, revues IA traitées (ADR-0024).**

Cette section est la règle de référence ; `CLAUDE.md` et `CONTRIBUTING.md` la résument.

## Lier une PR à Notion

La sync lit les IDs à trois endroits seulement : le **titre** de PR
(`feat(agents): création d'agent (US-010)`), la **branche** (`feature/US-010_creation-agent`)
et les lignes **`Notion:`** du corps (`Notion: US-010, TS-020`). Une mention ailleurs dans le
texte (« suite de TS-001 ») est ignorée volontairement.

## Identifiant canonique (seule identité)

Chaque enregistrement des quatre bases porte son identifiant dans la propriété texte
**`Canonical ID`**. C'est la **seule** identité utilisée par la sync.

| Base Notion | Format | Exemple |
|---|---|---|
| User Stories | `US-NNN` | `US-034` |
| Technical Stories | `TS-NNN` | `TS-075` |
| Bugs | `BUG-NNN` | `BUG-001` |
| Tasks (tâches opérationnelles) | `TASK-NNN` | `TASK-039` |

- Le titre (`Name`), les numéros auto-incrémentés (`Story ID`, `Bug ID`, `Task ID`) et l'ID de
  la story parente ne servent **jamais** à retrouver un enregistrement.
- La valeur doit être exacte : `TASK-031`, pas `task-031`, `TASK-031 (B15)` ni `TASK-031 ` (espace
  final : le filtre Notion compare la valeur exacte).
- Une tâche est identifiée par **son propre** `TASK-NNN`. Ses relations `Related User Story`,
  `Related Technical Story` ou `Related Bug` désignent ses parents ; elles ne sont jamais son
  identité.

### Résolution limitée au projet

Pour un ID donné, la sync :

1. interroge **uniquement** la base de son préfixe (`US` → User Stories, `TS` → Technical
   Stories, `BUG` → Bugs, `TASK` → Tasks) ;
2. filtre sur `Canonical ID` = l'ID **et** `Project` contient le projet configuré
   (`NOTION_PROJECT_PAGE_ID` du workflow) ;
3. revérifie chaque résultat : ID exact, base d'origine (`parent.data_source_id`), relation
   `Project`, page ni archivée ni à la corbeille.

Les deux projets partagent les mêmes bases : un `TS-075` d'AI Company OS n'est jamais lu ni écrit
par la sync de Wealth Quest, même si un enregistrement de l'autre projet porte le même ID. Les
parents atteints par une relation de tâche subissent les mêmes contrôles (base, projet).

### Références introuvables ou ambiguës

| Cas | Effet |
|---|---|
| **Introuvable** : aucun enregistrement avec cet ID dans ce projet (ou base non configurée) | Rien n'est écrit pour cet ID |
| **Ambigu** : plusieurs enregistrements portent cet ID dans ce projet | **Aucun** n'est mis à jour |

Dans les deux cas, le job affiche un avertissement `Notion sync: unresolved references` avec la
liste des IDs, et un résumé (*job summary*) : trouvés, introuvables, ambigus, pages mises à jour.
La sync ne se déclare « complete » que si toutes les références sont résolues. Le check reste vert
(workflow indicatif) : il faut corriger `Canonical ID` dans Notion (ChatGPT / CEO), puis relancer
le workflow ou pousser sur la PR.

## Statuts par base

Chaque base a ses propres options. Les statuts du groupe Notion **« complete »** sont
**terminaux** : la sync ne les modifie **jamais**, quel que soit l'événement (push, brouillon,
fermeture, release…). Un statut inconnu de la base (option renommée) n'est pas modifié non plus.

| Base | Options | Terminaux | Écrit par la release |
|---|---|---|---|
| User Stories | Backlog, Ready, In Progress, In Review, Blocked, Done, Cancelled | Done, Cancelled | Done |
| Technical Stories | Backlog, Ready, In Progress, In Review, Blocked, Done, Cancelled | Done, Cancelled | Done |
| Tasks | Backlog, Ready, In Progress, In Review, Blocked, Done | Done | Done |
| Bugs | Open, Confirmed, In Progress, In Review, Resolved, Closed, Won’t Fix | Resolved, Closed, Won’t Fix | **Closed** |

`Blocked` et `In Review` ne sont pas terminaux. `Won’t Fix` s'écrit avec l'apostrophe typographique
(U+2019), comme dans Notion. Les options et groupes sont codés dans `STATUS_CONTRACTS`
(`notion_sync.py`) ; un test vérifie qu'ils correspondent aux fixtures de production.

## Ce que fait la sync

PR vers `develop`, et release `develop → main`, depuis une branche du repo (jamais depuis un fork).
Seuls les enregistrements **nommés** par la PR et résolus sont écrits.

| Événement | Statut de l'enregistrement nommé | Liens |
|---|---|---|
| **PR brouillon ouverte** — ouverture, push, édition, label, retour en brouillon | → **In Progress**, depuis tout statut non terminal (In Review compris) | URL + branche |
| **Prête pour revue** / PR non brouillon ouverte ou mise à jour | → **In Review**, uniquement vers l'avant (Blocked compris) | URL + branche |
| Mergée dans `develop` | → In Review (en attente de QA et de release) | URL + branche |
| Fermée sans merge | In Progress / In Review → In Progress (bug : **Open**, même s'il était Confirmed avant : la sync ne connaît pas l'état antérieur) | — |
| PR d'une tâche (`TASK-NNN`) | La tâche suit les règles ci-dessus ; son parent (story ou bug) passe à In Progress depuis Backlog, Ready, Blocked, Open ou Confirmed (jamais en arrière, jamais depuis un statut terminal). Un parent introuvable (non partagé avec l'intégration) est ignoré avec un avis | URL + branche sur la tâche seulement |
| Release `develop → main` mergée | La sync lit les PR livrées par cette release (celles qui n'étaient pas encore sur `main`). Pour chaque PR livrée avec `qa:ok` : voir « Done » ci-dessous. Sans `qa:ok` : rien ne change, avertissement | — |
| `qa:ok` posé après la release | Mêmes passages que la release, pour cette PR | — |

### Done : tâches et bugs automatiques, stories manuelles

- Une **tâche** passe à Done quand **son propre** `TASK-NNN` est nommé par une PR livrée avec
  `qa:ok`.
- Une **US ou une TS** ne passe **jamais** automatiquement à Done, avec ou sans tâches. La
  livraison ne prouve pas que ses critères sont remplis : le PO ou le CEO les vérifie, puis pose
  Done dans Notion.
- Un **bug avec des tâches** passe à Closed seulement quand **toutes** ses tâches du projet sont
  Done. Une tâche Blocked, In Review, Backlog… le garde ouvert. Un **bug sans tâche** passe
  directement à Closed.
- Une PR qui nomme **seulement** la story ou le bug (sans lister ses `TASK-NNN` dans `Notion:`) ne
  termine **pas** ses tâches et ne les modifie pas.
- Les tâches enfants ne reçoivent plus les liens de la PR de leur story : chacune garde ses
  propres liens.
- Rejouer un événement ou une release ne modifie rien de plus (idempotent).

### Autres règles

- Aucune création ni suppression d'enregistrement.
- Plusieurs PR pour une même story : la fermeture sans merge de l'une fait reculer la story (In
  Progress), même si une autre est encore ouverte ; le prochain événement de celle-ci (push,
  sortie de brouillon) la remet en In Review.
- Notion indisponible, limité (429, réessayé avec backoff), réponse non JSON ou token absent →
  **avertissement**, le check reste vert. Le workflow est indicatif : jamais requis, jamais lié au
  déploiement.

## Sécurité

- `NOTION_API_KEY` est un secret de l'**environnement GitHub `notion`**, limité à la branche
  `develop` (ADR-0015) — pas un secret de dépôt. Intégration interne partagée avec les quatre
  sources de données du backlog uniquement. Jamais dans le code, les docs, les variables ou les
  logs ; les logs ne montrent que le code HTTP et le code d'erreur Notion.
- La synchronisation tourne en `workflow_run` après le relais sans secret `pr-event.yml` : GitHub
  exécute le workflow et le script **depuis `develop`**. Ni une PR ni une branche poussée ne peut
  modifier le code qui détient le token, ni lire le secret. La PR est relue via l'API GitHub
  (`PR_NUMBER` validé) ; les forks sont ignorés.
- `wealth-quest` (dépôt privé, GitHub Free) garde l'ancien mode `pull_request` : risque accepté
  par le propriétaire.
- Les IDs de page et de sources de données du workflow sont des identifiants, pas des secrets
  (le repo est public : ils sont inutilisables sans le token).
- Rotation : Notion → Integrations, puis *Settings → Environments → notion → Secrets*.

## Tests et déploiement contrôlé

**Tests** : `python3 -I -m unittest discover -s .github/scripts -p "test_*.py" -v` (bibliothèque
standard, Notion simulé ; aussi le job CI `Notion sync tests`). Ils tournent sur
`.github/scripts/fixtures/notion_rows.json` : des lignes au format de l'API Notion copiées de la
production (vrais IDs de page, titres, numéros, statuts, relations `Project` et parents) des deux
projets, dont US-034, TS-074, BUG-001 et TASK-031 (Wealth Quest), TS-001 / TASK-001…003 et TS-075 /
TASK-039…043 (AI Company OS). Ils couvrent : les quatre types d'ID, tâche contre story parente,
isolation des projets, IDs introuvables et ambigus, tous les statuts terminaux, l'absence de
réouverture, la complétion des parents et l'idempotence. Le faux Notion refuse, comme l'API, un
statut absent des options de la base.

Pour mettre à jour les fixtures : relire les lignes dans Notion (lecture seule), modifier le JSON,
et garder le fichier identique dans les deux dépôts.

**Déploiement contrôlé** (une modification du script ne prend effet qu'après son merge dans
`develop`) :

1. **Prérequis Notion** (ChatGPT / CEO) : chaque enregistrement que les PR nomment a un
   `Canonical ID` exact et unique dans son projet. Sinon, ses PR sont signalées « introuvables »
   et rien n'est écrit.
2. Merger la PR de la sync dans `develop`.
3. Ouvrir ou mettre à jour une PR brouillon qui nomme une tâche réelle : vérifier dans le résumé
   du job `1 matched, 0 unmatched, 0 ambiguous` et, dans Notion, que seule cette tâche (et son
   parent, s'il n'avait pas commencé) a changé.
4. En cas d'IDs introuvables ou ambigus : corriger `Canonical ID` dans Notion, puis relancer le job.
