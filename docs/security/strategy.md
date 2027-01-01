# Stratégie de sécurité

*Phase 0. Validée par le CEO le 2026-12-13.*

## Modèle de menace (résumé)

| Acteur ou vecteur | Exemple | Contre-mesure principale |
|---|---|---|
| Agent compromis par injection de prompt | Un document demande à l'agent d'exfiltrer des données ou de s'attribuer des droits | Capacités appliquées côté serveur ; aucun outil de gouvernance côté agent |
| Agent en boucle | Délégations infinies, épuisement du quota | Limites dures (profondeur, appels, messages, durée) |
| Attaquant réseau | Bruteforce, CSRF, XSS sur le dashboard | Aucune exposition réseau jusqu'à E1 (P1.5) : MVP local uniquement, ports liés à `127.0.0.1` ; puis sessions durcies, CSRF, CSP, rate limit (E1) |
| Fuite de secrets | Clé API commitée | gitleaks, push protection GitHub, `.env` ignoré |
| Chaîne d'approvisionnement | Dépendance malveillante | Lockfiles, Dependabot, pip-audit/npm audit, actions épinglées par SHA |
| Approbation détournée | Une approbation réutilisée pour une autre action | Hash du payload, expiration, usage unique |

## Contrôles

### Authentification

Livrée par l'EPIC E1 en **P1.5**, après le MVP fonctionnel et avant toute exposition réseau ou ouverture multi-utilisateur (décision CEO du 2026-12-24, PR #31). D'ici là, l'application reste strictement locale.

- Compte CEO unique au MVP, mot de passe en argon2id.
- Sessions serveur en cookie `HttpOnly; Secure; SameSite=Strict`.
- CSRF par double-submit.
- TOTP optionnel en local, **obligatoire avant toute exposition réseau**.
- Rate limit sur le login.

### RBAC et isolation des Business Units

- Toute requête passe par un `AccessContext(subject, bu_ids, capabilities)`.
- Les repositories exigent ce contexte : on ne peut pas requêter sans scope.
- Postgres RLS en défense en profondeur à partir de P3.

### Agents ≠ utilisateurs

- Un agent n'appelle jamais l'API HTTP. Il agit uniquement via le registre d'outils.
- Chaque outil déclare sa capacité requise, son scope de BU et son niveau de risque.
- Les outils de gouvernance (permissions, sécurité, budgets) **n'existent pas côté agent**. Le seul outil disponible est la demande d'approbation.
- Un agent ne peut donc jamais modifier ses propres permissions, ni celles d'un autre.
- **Permissions (TS-036)** : aucune par défaut ; catalogue fermé dans le code ; chaque attribution vise une seule BU, avec acteur, date et motif. `authorize` est appelé avant chaque action, sans mémoriser le résultat.
- **Limites** : jusqu'à E1, toute personne ou tout programme qui atteint l'API locale peut accorder une permission. L'API et le worker partagent le rôle PostgreSQL `aicos_app` : c'est le code, vérifié par un test, qui prive le worker de l'écriture des permissions.

### Rôles PostgreSQL (TASK-141)

- L'API et le worker se connectent avec `aicos_app` : ni superutilisateur, ni propriétaire, sans DDL ni `DELETE`. Seul le service `migrate` reçoit les identifiants du propriétaire.
- Les historiques (`agent_status_events`, `task_events`, `audit_log`, instructions, modèles) n'acceptent que lecture et ajout ; les triggers restent une seconde barrière, que ce rôle ne peut pas désactiver.
- Droits par table et règle pour une nouvelle table : [backend/README.md](../../backend/README.md#rôles-postgresql-task-141).
- **Limite** : ce rôle peut encore ajouter de fausses lignes d'historique, y compris dans l'audit.

### Approbations

1. Le payload de l'action est mis sous forme canonique (JSON trié, sans espaces).
2. On calcule son SHA-256.
3. L'approbation porte ce hash, une expiration et un statut à usage unique.
4. À l'exécution, le payload est recalculé et comparé, puis l'approbation est consommée de manière atomique.

Toute modification de l'action impose une nouvelle approbation. Voir [ADR-0006](../adr/0006-hash-bound-approvals.md).

Actions qui exigent une approbation : paiements, dépenses, abonnements, publications publiques, emails externes, création de comptes, suppressions irréversibles, déploiements en production, changements de permissions ou de sécurité, engagements contractuels.

### Injection de prompt

- Le contenu externe (documents, web, emails) est encapsulé et étiqueté « donnée non fiable ».
- Les décisions de politique ne dépendent jamais de la sortie du modèle.
- La sortie d'un outil ne peut pas élever les privilèges.
- Le réseau sortant du worker est limité à une allowlist.

### Isolation de l'exécution

- Pas d'accès shell, pas de socket Docker, pas d'accès au système de fichiers hôte.
- L'exécution de code future (P4) se fera dans un conteneur éphémère, sans réseau, rootless, avec CPU, RAM et durée limités.

### Secrets

- `.env` reste hors git ; Docker secrets sur le VPS.
- Clés des fournisseurs chiffrées en BDD, avec une clé maître stockée hors BDD.
- Les clés payantes ne sont pas chargées tant que `paid_providers=false`.

### Audit

- Journal `audit_log` en ajout seul, chaîné par hash, écrit dans la transaction de la commande (TS-072).
- Avant/après limité à une liste de champs ; des autres, seul le nom du champ. Motifs gardés, secrets masqués.
- `make audit` vérifie la chaîne. Une fin de chaîne supprimée ne se voit qu'avec un checkpoint noté hors de la base : [backend/README.md](../../backend/README.md#audit-ts-072).
- Aujourd'hui : toutes les commandes de l'API agents. À venir avec leurs stories : commandes sur les tâches (US-020 à US-022), refus de capacité (E6), échecs définitifs de run (E4).

### Sauvegardes

- `pg_dump` quotidien, chiffré avec age, copié hors de la machine.
- Restauration testée et documentée.

### Réseau

- En local, rien n'est exposé. Garde du mode local (TS-014), qui ne remplace pas E1 :
  - l'API ne démarre pas sans `AICOS_NETWORK_MODE` (`local` ou `container`) ; en `local`, elle n'écoute que sur la boucle locale ;
  - l'API contrôle `Host` et `Origin`, le dashboard contrôle `Host` : listes exactes, sans joker (contre le DNS rebinding) ;
  - la CI refuse toute configuration Compose qui publie un port hors de `127.0.0.1` ou `::1`, ou qui utilise `network_mode: host`, et vérifie que l'adresse externe du runner ne répond pas ;
  - exceptions explicites : écoute sur `0.0.0.0` dans l'image Docker (réseau interne) et nom d'hôte `api` pour le serveur du dashboard (`compose.yaml`).
- Sur VPS : seul le port 443 (Caddy) est ouvert, Postgres n'est pas exposé, SSH par clé uniquement, administration via WireGuard.

### Dépôt et CI

- Le repo est public : branches protégées, secret scanning et push protection.
- Scanners SAST/SCA en CI et deux agents IA de revue indépendants (code et sécurité).
- Voir [ADR-0013](../adr/0013-git-workflow-and-ci.md).

## Gouvernance

Seul le CEO a accès aux réglages de sécurité fondamentaux. Ces réglages ne sont pas modifiables via les outils des agents, et toute modification est auditée.
