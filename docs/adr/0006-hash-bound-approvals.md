# ADR-0006 — Approbations liées au hash du payload

- **Statut** : Accepté
- **Date** : 2026-12-13
- **Décideur** : CEO (sur proposition du CTO)

## Contexte

Une approbation doit porter sur une action précise, être limitée dans le temps, traçable et non réutilisable. Toute modification de l'action doit exiger une nouvelle validation.

## Décision

- Une `action_request` contient le payload canonique (JSON trié) et son `payload_sha256`.
- Une `approval` référence ce hash et porte `expires_at` et `consumed_at`.
- L'exécuteur recalcule le hash, vérifie l'expiration, puis consomme l'approbation de manière atomique (`UPDATE … WHERE consumed_at IS NULL`) dans la même transaction que l'action ou son enregistrement.
- Toute divergence de hash entraîne un refus et une entrée d'audit.

## Conséquences

- (+) Garanties vérifiables par des tests.
- (−) Le moindre changement d'un paramètre redemande une approbation au CEO. C'est voulu.
