# ADR-0002 — PostgreSQL source de vérité, BU HQ, scope obligatoire

- **Statut** : Accepté
- **Date** : 2026-12-13
- **Décideur** : CEO (sur proposition du CTO)

## Contexte

L'entreprise doit être pilotable par l'état réel du système, avec une isolation logique des Business Units.

## Décision

- PostgreSQL est l'unique source de vérité, y compris pour la file de jobs, l'audit et la mémoire.
- Toute table scopée porte un `business_unit_id NOT NULL`.
- La direction centrale est la BU spéciale `HQ`, ce qui supprime le cas « null ».
- L'accès aux données passe par des repositories qui exigent un `AccessContext`. RLS est ajouté en défense en profondeur en P3.

## Conséquences

- (+) Isolation testable dès le MVP ; pas d'état caché dans d'autres services.
- (+) Les sauvegardes d'une seule base couvrent tout.
- (−) PostgreSQL devient un point unique de défaillance, ce qui est acceptable à cette échelle (sauvegardes en P6).
