# ADR-0012 — Authentification par sessions serveur

- **Statut** : Accepté
- **Date** : 2026-12-13
- **Décideur** : CEO (sur proposition du CTO)
- **Calendrier** : mise en œuvre en P1.5 (EPIC E1), après le MVP fonctionnel et avant toute exposition réseau (décision CEO du 2026-12-24, PR #31). La décision technique ci-dessous est inchangée.

## Contexte

Un seul administrateur humain (le CEO) au MVP. Il faut une sécurité élevée et une implémentation simple.

## Décision

- Mot de passe argon2id ; sessions stockées en BDD.
- Cookie `HttpOnly; Secure; SameSite=Strict` ; CSRF par double-submit ; rate limit sur le login.
- TOTP optionnel en local, obligatoire avant toute exposition réseau.
- Pas de JWT ni de fournisseur d'identité externe au MVP.

## Conséquences

- (+) Révocation immédiate des sessions et simplicité.
- (−) Le multi-utilisateur demandera une extension du modèle `users`/`role_bindings`, déjà prévu.
