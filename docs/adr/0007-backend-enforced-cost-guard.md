# ADR-0007 — Cost Guard appliqué côté backend

- **Statut** : Accepté
- **Date** : 2026-12-13
- **Décideur** : CEO (sur proposition du CTO)

## Contexte

Budget initial 0 € : aucune dépense ne doit pouvoir être déclenchée par un agent. Les instructions données aux agents ne suffisent pas.

## Décision

- Une politique globale en BDD, modifiable par le CEO seulement.
- Trois points d'application : le routeur LLM (`cost_class=paid` refusé), le registre d'outils (catégorie `spend` sans approbation refusée), et aucun outil de paiement.
- Des quotas préventifs pour les free tiers ; un quota épuisé met l'agent en `waiting`, jamais en bascule vers un fournisseur payant.
- Ledger à trois natures (réel, prévisionnel, estimé) ; seul le CEO saisit le réel.

## Conséquences

- (+) Garantie structurelle de zéro dépense.
- (−) L'autonomie est réduite tant que le CEO n'ouvre pas de budget. C'est voulu.
