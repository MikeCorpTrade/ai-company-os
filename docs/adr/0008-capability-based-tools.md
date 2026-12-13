# ADR-0008 — Agents sans accès hôte, registre d'outils à capacités

- **Statut** : Accepté
- **Date** : 2026-12-13
- **Décideur** : CEO (sur proposition du CTO)

## Contexte

Les agents traitent des contenus non fiables et sont exposés à l'injection de prompt.

## Décision

- Un agent n'agit que via le registre d'outils : pas d'appel HTTP à l'API, pas de shell, pas d'accès au système de fichiers hôte ni au socket Docker.
- Chaque outil déclare sa capacité, son scope de BU, son niveau de risque et s'il exige une approbation.
- Les outils de gouvernance n'existent pas côté agent.
- Les contenus externes sont étiquetés comme données non fiables.
- L'exécution de code (P4) se fera dans un conteneur éphémère sans réseau.

## Conséquences

- (+) La surface d'attaque est réduite à une liste d'outils explicite et testée.
- (−) Chaque nouvelle capacité exige un développement et une revue sécurité.
