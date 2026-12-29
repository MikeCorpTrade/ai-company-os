# ADR-0016 — « Done » des tâches/bugs = release vers `main` + verdict QA ; acceptation des stories manuelle

- **Statut** : Accepté
- **Date** : 2026-12-16
- **Décideur** : CEO
- **Modifie** : ADR-0014 (la clôture automatique ne concerne pas l'acceptation des US/TS)

## Contexte

L'ADR-0014 laissait « Done » au CEO. Le CEO veut que le backlog se ferme automatiquement quand le
travail est en production et vérifié. Une PR réalise une **tâche** Notion ; une story a des tâches.

## Décision

1. Une PR nomme sa tâche (`TASK-NNN`) dans la branche, le titre ou la ligne `Notion:` ; une story
   n'est nommée directement que si elle n'a pas de tâche.
2. Le **verdict QA** est un label sur la PR mergée dans `develop` : `qa:ok` ou `qa:ko`. Il est posé
   par l'agent QA quand l'application existe, par le CEO à la main sinon.
3. Une tâche passe à **Done** quand sa PR porte `qa:ok` **et** qu'une PR de release `develop → main`
   qui la contient est mergée — le dernier des deux événements déclenche le passage.
4. Une **US ou TS ne passe jamais automatiquement à Done**. Le passage de toutes ses tâches à Done
   atteste la livraison technique, mais ne prouve pas que tous les critères d'acceptation métier
   sont satisfaits. Le PO/CEO vérifie les critères et pose Done directement dans Notion.
5. Un bug avec tâches passe à Closed quand toutes ses tâches sont Done ; un bug sans tâche suit la
   règle QA + release.
6. Les autres statuts terminaux (Cancelled, Won't Fix…) ne sont jamais modifiés ; rien n'est créé
   ni supprimé. La synchronisation reste à sens unique (GitHub → Notion), indicative et sans secret
   dans les workflows de PR (ADR-0015).

## Conséquences

- (+) Les tâches et bugs reflètent la livraison vérifiée ; les stories ne sont closes qu'après
  acceptation explicite de tous leurs critères.
- (−) Le PO/CEO doit valider manuellement les US/TS dans Notion après la livraison technique.
- (−) Un label `qa:ok` posé par erreur ferme une tâche à la release : seuls les collaborateurs
  en écriture peuvent poser un label ; le verdict se corrige en rouvrant la tâche dans Notion.
- (−) Tant qu'il n'y a pas d'agent QA, le CEO pose le verdict à la main.
