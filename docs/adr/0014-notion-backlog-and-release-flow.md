# ADR-0014 — Backlog produit dans Notion, release `develop → main` uniquement

- **Statut** : Accepté
- **Date** : 2026-12-16
- **Décideur** : CEO (sur proposition du CTO)
- **Remplace partiellement** : ADR-0013 (branches `hotfix/…`)
- **Modifié par** : [ADR-0016](0016-release-and-qa-set-done.md) (clôture automatique des tâches et des bugs après release + QA ; US et TS toujours acceptées à la main)

## Contexte

Le backlog vivait dans `docs/backlog.md`. La gestion produit passe dans un espace Notion
partagé avec `wealth-quest` (US, TS, BUG et tâches, séparés par une relation `Project`), où
ChatGPT tient le rôle de PO. Une première synchronisation GitHub → Notion (PR #3) exécutait le
code de la PR avec le token Notion, pouvait faire reculer une story « Done » et reconnaissait
les IDs de façon trop large. Elle interdisait aussi les PR `hotfix/* → main`, que l'ADR-0013 et
la PR #1 autorisaient.

## Décision

1. **Notion possède les données produit** : stories, priorité, périmètre, critères
   d'acceptation, statut produit. « Done » est posé par le CEO après acceptation, jamais par
   l'automatisation.
2. **GitHub possède l'ingénierie** : code, PR, CI/CD, releases, ADR.
3. **`docs/backlog.md` est le miroir** que Claude Code lit à la place de Notion (économie de
   tokens). Claude n'y modifie pas les champs produit ; en cas d'écart, Notion gagne.
4. **Synchronisation à sens unique et indicative** (`notion-sync.yml`) : GitHub → Notion,
   statuts uniquement vers l'avant, IDs exacts (titre, branche, lignes `Notion:`), code lu sur
   la branche de base, avertissement au lieu d'un échec si Notion est indisponible. Jamais un
   check requis, jamais une dépendance de déploiement.
5. **Release `develop → main` uniquement** : plus de branche `hotfix/…`. Un correctif urgent
   passe par `bugfix/BUG-NNN_…` → `develop` → PR de release. `pr-governance / target-branch` et
   `branch-name` l'imposent.

## Conséquences

- (+) Traçabilité PR ↔ story sans recopie ; aucune dépendance de la CI à Notion.
- (+) Un seul chemin vers la production, toujours passé par `develop`.
- (−) Un correctif urgent attend un cycle `develop → main` complet.
- (−) Le miroir peut être en retard sur Notion ; qui modifie Notion le met à jour.
- (−) Le script de sync est dupliqué dans deux repos et doit rester identique.
