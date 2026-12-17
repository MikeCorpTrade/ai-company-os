---
description: Clôturer la journée — met à jour PROGRESS.md, commit et pousse sur la branche de travail (jamais main/develop)
allowed-tools: Bash(git status:*), Bash(git diff:*), Bash(git log:*), Bash(git branch:*), Bash(git add:*), Bash(git commit:*), Bash(git push:*), Bash(git switch:*), Bash(gh pr list:*), Bash(gh pr view:*), Bash(gh pr checks:*), Read, Edit, Write
---

# Fin de journée

> Les permissions `git push` / `git switch` ci-dessus ne sont pas limitées par branche : l'interdiction de pousser sur `main` ou `develop` repose ici sur le texte. Le vrai garde-fou est côté GitHub (rulesets : aucun push direct) et le hook local `pre-push`.

Contexte actuel :

- Branche : !`git branch --show-current`
- Changements non commités : !`git status --short`
- Commits de la journée : !`git log --since=midnight --oneline`
- PR ouvertes : !`gh pr list --state open --json number,title,headRefName --jq '.[] | "#\(.number) \(.headRefName) — \(.title)"'`

Notes du CEO pour aujourd'hui (facultatif) : $ARGUMENTS

## Étapes

1. **Mettre à jour `PROGRESS.md`** à partir du contexte ci-dessus, de la conversation et de `docs/backlog.md`. Remplir chaque section de façon factuelle et concise :
   - date de « Dernière mise à jour » ;
   - Objectif du projet (ne change que s'il a évolué) ;
   - Fonctionnalités terminées : ajouter uniquement ce qui est **mergé** ou réellement vérifié ;
   - Fonctionnalités en cours : story, branche, PR, ce qui est fait, ce qui reste ;
   - Bugs connus : avec hypothèses et prochaine action ; retirer les bugs corrigés ;
   - Prochaine tâche à réaliser : étapes numérotées, en indiquant qui agit (CEO ou Claude) ;
   - Dernières décisions techniques : ajouter les décisions du jour, avec date et référence (ADR, PR).
   Ne rien inventer : si une information est incertaine, l'écrire comme telle.
2. **Mettre à jour la section « Où en est le projet » de `CLAUDE.md`** si la phase ou la prochaine étape a changé.
3. **Ne pas modifier les champs produit** de `docs/backlog.md` : c'est le miroir du backlog Notion (ADR-0014). Y noter au plus l'avancement technique (🟦, PR #N) ; jamais ✅ (« Done » est posé dans Notion par la sync de release après le verdict QA, ADR-0016).
4. **Commiter** :
   - Si la branche courante est `main` ou `develop`, **ne jamais y commiter**. Créer une branche `docs/<ID>_suivi-YYYYMMDD` à partir de `develop`, où `<ID>` est la story en cours (ex. `TS-001`), puis y commiter.
   - Sinon, commiter sur la branche de travail courante.
   - Message : `docs(progress): fin de journée YYYY-MM-DD` suivi d'un résumé en 2 ou 3 lignes. Ne jamais commiter de secrets (`.env`, tokens).
5. **Pousser** la branche (`git push -u origin <branche>`). Ne jamais pousser sur `main` ou `develop`, ne jamais merger. Si aucune PR n'existe encore pour la branche, ouvrir une **PR brouillon** vers `develop` (convention de PR brouillon, `docs/NOTION_INTEGRATION.md`) : titre Conventional Commits avec l'ID, modèle rempli, ligne `Notion:`. Ne jamais la passer prête pour revue depuis cette commande : c'est Claude qui le fait, pendant la tâche, quand le travail est fini et les checks verts (ou le CEO à la main). Une PR de suivi `docs/…_suivi-…` qui ne contient que `PROGRESS.md` est passée prête dès que le CEO le demande.
6. **Résumer au CEO** en 5 lignes au maximum : ce qui a été fait aujourd'hui, l'état des PR, la prochaine tâche, et la commande de reprise : `claude -c` (dernière session) ou `claude` puis « on reprend » (nouvelle session qui lit `CLAUDE.md` et `PROGRESS.md`).
