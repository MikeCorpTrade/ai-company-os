# Backlog Notion et workflow GitHub

Décision : [ADR-0014](adr/0014-notion-backlog-and-release-flow.md). Automatisation :
`.github/workflows/notion-sync.yml` + `.github/scripts/notion_sync.py` (jumeaux des mêmes
fichiers dans `MikeCorpTrade/wealth-quest` : les garder identiques octet pour octet ; seul l'ID
de projet Notion du workflow diffère).

## Qui possède quoi

| Plateforme | Possède | Ne possède pas |
|---|---|---|
| **Notion** | Backlog produit : US, TS, BUG (`NNN`), priorité, périmètre MVP, critères d'acceptation, **statut produit** (« Done » = accepté par le CEO) | Code, branches, résultats de CI |
| **GitHub** | Code, branches, PR, CI/CD, releases, déploiements, docs d'ingénierie, ADR | Priorités, périmètre, acceptation |
| **Claude Code** (CTO) | Implémentation, tests, docs techniques, PR (ne merge jamais) | Décisions produit ; écriture dans Notion |
| **ChatGPT** (PO) | Roadmap, priorisation, critères d'acceptation, pilotage de la livraison ; écrit dans Notion | Code |
| **CEO** | Merge, releases, réglages du repo, secrets, acceptation finale dans Notion | — |

**Règle de conflit :** Notion gagne pour les champs produit (priorité, périmètre, critères,
Done). GitHub gagne pour les faits d'ingénierie (URL de PR, branche, mergé ou non, CI).

## Le miroir dans le repo (lire celui-ci, pas Notion)

Claude Code ne lit pas Notion : chaque requête Notion entrerait dans son contexte et coûterait
des tokens. [docs/backlog.md](backlog.md) est le **miroir** qu'il lit à la place.

- Les champs produit du miroir viennent de Notion ; Claude ne les modifie pas. En cas d'écart
  avec une demande, il le signale au CEO.
- Claude peut noter l'avancement technique (🟦 En cours, PR #N) mais ne marque jamais une story
  ✅ : « Done » est posé dans Notion par la sync de release après le verdict QA (ADR-0016).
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
| 10 | Release | PR `develop → main` mergée par le CEO (CD en P6) | Manuel |
| 11 | Done | La sync passe à Done les tâches des PR livrées avec `qa:ok`, puis les stories dont toutes les tâches sont terminées (ADR-0016) | Automatisé |

Pas de synchronisation avec les GitHub Issues (inutile pour un MVP mono-développeur).

## Convention de PR brouillon (démarrage d'une tâche)

Quand Claude Code démarre une tâche ou une story Notion, dans cet ordre, avant d'écrire le code :

1. Créer la branche depuis `develop` à jour, avec l'ID Notion dans le nom :
   `feature/TASK-NNN_titre-court` (ou `US/TS/BUG-NNN` si la story n'a pas de tâche).
2. La pousser et ouvrir aussitôt une **PR brouillon** vers `develop` : titre Conventional Commits
   avec l'ID, modèle rempli, notamment la ligne `Notion: TASK-NNN`. Le brouillon passe l'élément
   à **In Progress**. GitHub refuse une PR sans commit : le premier commit est le premier petit
   changement réel (test, plan, premier fichier), jamais un commit vide.
3. Ne passer la PR en **prête pour revue** que quand le travail est fini et que les checks
   passent : l'élément passe à **In Review**, et les revues IA tournent (elles ignorent les
   brouillons).

Une fois la tâche démarrée à la demande du CEO, commits et pushs sur sa branche ne demandent pas
d'accord à chaque fois (jamais sur `develop` ni `main`, jamais de force-push). **Claude ne merge
que sur demande explicite du CEO dans la session, pour une PR nommée (ADR-0017).**

Cette section est la règle de référence ; `CLAUDE.md` et `CONTRIBUTING.md` la résument.

## Lier une PR à Notion

La sync lit les IDs à trois endroits seulement : le **titre** de PR
(`feat(agents): création d'agent (US-010)`), la **branche** (`feature/US-010_creation-agent`)
et les lignes **`Notion:`** du corps (`Notion: US-010, TS-020`). Une mention ailleurs dans le
texte (« suite de TS-001 ») est ignorée volontairement.

## Ce que fait la sync

PR vers `develop`, et release `develop → main`, depuis une branche du repo (jamais depuis un fork).

| Événement | Statut story / bug | Liens |
|---|---|---|
| **PR brouillon ouverte** — ouverture, push, édition, label, retour en brouillon | → **In Progress**, depuis tout statut non terminal (In Review compris) | URL + branche sur la story et ses tâches |
| **Prête pour revue** / PR non brouillon ouverte ou mise à jour | → **In Review**, uniquement vers l'avant | URL + branche |
| Mergée dans `develop` | → In Review (en attente de QA et de release) | — |
| Fermée sans merge | In Progress / In Review → In Progress (bug : Open) | — |
| PR d'une tâche (`TASK-NNN`) | La tâche suit les règles ci-dessus ; sa story parente passe à In Progress (jamais en arrière) | URL + branche sur la tâche |
| Release `develop → main` mergée | Chaque PR livrée avec `qa:ok` : ses tâches → **Done** ; une story sans tâche → **Done** ; une story dont toutes les tâches sont terminées (au moins une Done) → **Done**. Sans `qa:ok` : rien ne change, avertissement | — |
| `qa:ok` posé après la release | Mêmes passages à Done pour cette PR | — |

- Un statut de `NOTION_TERMINAL_STATUSES` (par défaut `Done, Cancelled, Canceled, Closed, Won't
  Do, Archived`) n'est **jamais** modifié ; seule la sync de release écrit `Done`
  (`NOTION_DONE_STATUS`).
- Seules les pages dont le titre commence par l'ID exact (`TS-001 …`, pas `TS-0012`) et dont la
  relation `Project` est ce projet sont modifiées. La colonne titre s'appelle `Name` (à changer
  avec la variable `NOTION_TITLE_PROPERTY` du workflow si elle est renommée dans Notion). Les tâches enfants reçoivent les liens, pas
  de statut. Aucune création ni suppression.
- Plusieurs PR pour une même story : la fermeture sans merge de l'une fait reculer la story (In
  Progress), même si une autre est encore ouverte ; le prochain événement de celle-ci (push,
  sortie de brouillon) la remet en In Review.
- Le workflow écoute aussi les PR vers `main`, mais seul le job de tests du script y tourne ; la
  synchronisation ne concerne que `develop`.
- Notion indisponible, limité (429, réessayé avec backoff), réponse non JSON ou token absent →
  **avertissement**,
  le check reste vert. Le workflow est indicatif : jamais requis, jamais lié au déploiement.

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

## Tests

`python3 -m unittest discover -s .github/scripts -p "test_*.py"` (bibliothèque standard, Notion
simulé ; aussi le job CI `Notion sync tests`). Une modification du script ne prend effet
qu'après son merge dans `develop`.
