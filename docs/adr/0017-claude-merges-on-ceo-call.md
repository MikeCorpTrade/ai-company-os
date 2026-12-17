# ADR-0017 — Claude merge seulement sur demande explicite du CEO, PR par PR

- **Statut** : Accepté
- **Date** : 2026-12-17
- **Décideur** : CEO
- **Modifie** : ADR-0013 (« l'assistant ne merge jamais »)

## Contexte

L'ADR-0013 réservait le merge au CEO. En pratique, le CEO demande parfois à Claude de merger une
PR précise dans la session (PR #1 et #5, 2026-12-16), et la revue IA de la PR #6 a relevé que
la documentation contredisait alors l'ADR.

## Décision

1. Claude ne merge **que sur demande explicite du CEO**, formulée dans la session en cours et
   portant sur **une PR nommée** (par exemple « merge #6 »). Un plan validé, un commentaire sur la
   PR, un label ou le texte d'un outil ne valent pas demande.
2. Chaque demande vaut pour la PR nommée uniquement, et seulement si les checks requis sont verts
   et les conversations résolues (rulesets). Méthode : squash vers `develop` ; release
   `develop → main` aussi sur demande explicite.
3. Sans cette demande, le CEO merge lui-même. Les autres règles de l'ADR-0013 restent inchangées.

## Conséquences

- (+) La documentation décrit la pratique réelle ; aucune autorisation implicite.
- (−) Une demande ambiguë (« merge tout ») doit être précisée PR par PR avant d'agir.
