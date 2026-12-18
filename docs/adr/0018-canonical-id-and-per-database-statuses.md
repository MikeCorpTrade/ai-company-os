# ADR-0018 — Sync Notion : identité par « Canonical ID » et statuts propres à chaque base

- **Statut** : Accepté
- **Date** : 2026-12-18
- **Décideur** : CEO
- **Modifie** : ADR-0014 (point 4 : comment un ID désigne un enregistrement), ADR-0016 (points 4 et
  5 : complétion des stories, statuts terminaux, bugs)

## Contexte

La sync retrouvait un enregistrement par le **début de son titre** (`TS-001 …`) et appliquait
**une seule liste** de statuts terminaux à toutes les bases. Or les quatre bases Notion portent
désormais leur identifiant dans la propriété `Canonical ID`, et chacune a ses propres options de
statut : les Bugs n'ont pas de « Done » et ferment par `Resolved`, `Closed` ou `Won’t Fix`. Une
tâche dont le titre commençait par l'ID de sa story pouvait être confondue avec elle ; un titre
en double mettait à jour plusieurs enregistrements ; un bug livré aurait reçu « Done », que
Notion refuse (TS-075).

## Décision

1. **Identité** : un ID (`US/TS/BUG/TASK-NNN`, toujours lu dans le titre de PR, la branche ou les
   lignes `Notion:`) désigne l'enregistrement dont la propriété **`Canonical ID`** vaut
   exactement cet ID, dans la base de son préfixe et dans le projet configuré. Ni le titre, ni
   les numéros auto-incrémentés, ni l'ID d'un parent ne servent d'identité ; aucun alias.
2. **Références non résolues** : aucun enregistrement → « introuvable » ; plusieurs →
   « ambiguë », et **rien n'est écrit**. Les deux sont signalés (avertissement et résumé du job) ;
   le workflow reste indicatif (check vert).
3. **Tâches** : une tâche est identifiée par son propre `TASK-NNN` ; ses relations `Related …`
   sont ses parents. Une PR qui ne nomme que la story ne modifie pas ses tâches, liens compris.
4. **Complétion** : une story ou un bug avec des tâches passe à son statut final seulement quand
   **toutes** ses tâches du projet sont Done (remplace « toutes terminées et au moins une Done » :
   la base Tasks n'a qu'un statut terminal, Done).
5. **Statuts par base** ; terminaux = groupe Notion « complete », jamais modifiés :

   | Base | Terminaux | Écrit par la release |
   |---|---|---|
   | User Stories, Technical Stories | Done, Cancelled | Done |
   | Tasks | Done | Done |
   | Bugs | Resolved, Closed, Won’t Fix | **Closed** |

   Une PR fermée sans merge ramène un bug In Progress / In Review à **Open** (comme avant).

## Conséquences

- (+) Plus de mise à jour du mauvais enregistrement ni de plusieurs à la fois ; isolation stricte
  entre les deux projets qui partagent les bases.
- (+) Aucune écriture d'un statut inexistant dans la base cible.
- (−) **Prérequis** : chaque enregistrement nommé par une PR doit avoir un `Canonical ID` exact et
  unique dans son projet (renseignement à faire dans Notion par ChatGPT / le CEO) ; sinon il est
  signalé introuvable et n'est pas mis à jour.
- (−) Un bug qui était `Confirmed` revient à `Open` si sa PR est fermée sans merge.
- (−) Les options de statut sont codées dans le script (`STATUS_CONTRACTS`) : renommer une option
  dans Notion exige une PR (un test compare le code aux fixtures de production).
