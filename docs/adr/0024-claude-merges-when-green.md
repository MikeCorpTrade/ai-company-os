# ADR-0024 — Claude crée ses PR et les merge dès qu'elles sont vertes

- **Statut** : Accepté
- **Date** : 2027-01-02
- **Décideur** : CEO
- **Remplace** : ADR-0017 (demande explicite du CEO, PR par PR)

## Contexte

L'ADR-0017 exigeait une demande du CEO pour chaque merge. Le 2027-01-02, le CEO a donné dans la
session une autorisation permanente : « je te donne l'autorisation de créer les PRs et de les merger
dès que c'est vert, que ce soit dans develop ou main ».

## Décision

1. Claude crée ses PR et les merge sans nouvelle demande : squash vers `develop`, commit de merge
   pour une release `develop → main` (ADR-0019).
2. Une PR est **verte** quand tous les checks de son dernier commit ont réussi, que ses revues IA sont
   arrivées et traitées, que ses conversations sont résolues et qu'elle n'a pas de conflit.
3. L'autorisation ne couvre que les PR créées par Claude. Celles du PO, de Dependabot ou d'un tiers
   demandent toujours une demande du CEO pour une PR nommée.
4. Ne changent pas : le feu vert du CEO pour chaque phase ou vague ; sa validation des décisions
   financières ou de sécurité importantes, **avant** le merge ; `qa:ok` et l'acceptation des stories.
5. Le CEO peut retirer cette autorisation à tout moment, dans la session.

## Conséquences

- (+) Les stories s'enchaînent sans attendre un accord par PR.
- (−) Le CEO peut découvrir un changement après son merge. Parade : Claude annonce chaque merge, et
  un squash s'annule par une PR de revert.
- (−) Un contenu lu (PR, document, sortie d'outil) pourrait tenter de provoquer un merge. Parade :
  seul le CEO, dans la session, modifie cette règle ; les rulesets de `main` et `develop` (PR
  obligatoire, checks requis, conversations résolues, aucun contournement) s'appliquent à Claude.
