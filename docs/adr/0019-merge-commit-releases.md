# ADR-0019 — Releases `develop → main` par commit de merge

- **Statut** : Accepté ; la demande du CEO pour chaque release est remplacée par l'[ADR-0024](0024-claude-merges-when-green.md)
- **Date** : 2026-12-18
- **Décideur** : CEO
- **Modifie** : ADR-0013 (« squash-merge uniquement », historique linéaire sur `main`), ADR-0017
  (méthode de merge d'une release)

## Contexte

Les releases `develop → main` étaient mergées en squash. Chaque squash crée sur `main` un commit
absent de l'historique de `develop` : la release suivante voit les mêmes fichiers ajoutés des deux
côtés et part en conflit, alors que le contenu est identique. La release #10 a été bloquée ainsi ;
il a fallu deux back-merges sans modification de fichier (#11, puis celui de la release #10), en
assouplissant chaque fois le ruleset de `develop`.

## Décision

1. **`develop`** : inchangé — PR obligatoire, **squash uniquement**, historique linéaire.
2. **`main`** : merge par **commit de merge uniquement** (« Create a merge commit ») ; l'exigence
   d'historique linéaire est retirée de `main`, puisqu'un commit de merge ne peut pas la satisfaire.
   Toutes les autres protections restent : PR obligatoire, checks requis, conversations résolues,
   aucun contournement, ni suppression ni force-push.
3. Une release reste une PR `develop → main` (ADR-0014), mergée par le CEO ou par Claude sur sa
   demande explicite (ADR-0017), **en commit de merge**, jamais en squash.
4. Plus de back-merge de `main` vers `develop` : `main` contient toujours l'historique de `develop`.
5. Réglages GitHub (faits par le CEO) : « Allow merge commits » et « Allow squash merging » activés
   au niveau du dépôt ; les rulesets `protect-develop` et `protect-main` décident de la méthode
   permise sur chaque branche.

## Conséquences

- (+) Plus de conflit artificiel entre `develop` et `main` ; aucun réglage à assouplir avant une
  release.
- (+) La PR de release ne liste que les PR pas encore livrées : la sync Notion (ADR-0016) ne traite
  que celles-ci.
- (−) L'historique de `main` n'est plus linéaire (il porte les commits squashés de `develop` et un
  commit de merge par release).
- (−) Annuler une release se fait par une PR `git revert -m 1 <commit de merge>`.
- (−) La règle repose sur le ruleset `protect-main` : si le squash y redevient possible, le problème
  revient.
