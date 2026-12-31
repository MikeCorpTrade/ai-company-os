# Vague 4 — Audit PO et plan de correction

*État établi le 2026-12-31 à partir des pages Notion et des références GitHub consultées. Notion reste la source de vérité produit ; ce document est un miroir de travail et ne modifie aucun statut.*

## 1. Conclusion exécutive

**La Vague 4 n'est pas déclarée prête ni clôturable.** Les statuts Notion sont conservés tels quels. La livraison d'une PR ou le succès de la CI ne vaut pas acceptation d'une US/TS.

État Notion relevé pendant l'audit :

| Élément | Statut Notion | État technique vérifié |
|---|---|---|
| TS-021 | In Review | PR #77 ouverte ; les arbitrages CEO sont maintenant formalisés dans Notion et ce miroir ; conformité d'implémentation à vérifier |
| TS-022 | Backlog | Périmètre Vague 4 transactionnel uniquement ; lecture/pagination/timeline en Vague 5 |
| TS-031 | Backlog | Tool-calling inclus ; aucune table/persistance `llm_calls` en Vague 4 |
| TS-070 | In Review | PR #75 fusionnée ; acceptation PO/CEO non constatée |
| TS-072 | Backlog | Critères de checkpoint, troncature terminale et métadonnées minimales présents |
| TASK-140 | Backlog | Réservée au journal d'audit append-only |
| TASK-141 | Backlog | Séparation des rôles PostgreSQL runtime/migration ; dépendance de TS-022 et TS-072 |

## 2. Corrections de backlog appliquées

Les corrections suivantes ont été appliquées dans Notion sans changer les statuts :

1. TASK-135 : suppression de la persistance `llm_calls` des critères Vague 4 ; stockage reporté à Vague 5. Tool-calling reste inclus.
2. TASK-140 : l'identifiant TASK-140 reste affecté au journal d'audit.
3. L'ancienne tâche de séparation des rôles PostgreSQL est renommée TASK-141, après vérification SQL du registre : aucun autre Canonical ID TASK-141 n'était présent.
4. TASK-140 référence désormais TASK-141 comme dépendance.
5. TASK-130, TASK-132 et TASK-134 sont reliées à TS-022, en complément de TS-021.

Aucun statut, aucune priorité et aucune relation de projet/Epic n'ont été modifiés.

## 3. Dépendances et blocages connus

### E3 / TS-021 et TS-022

- TS-022 couvre en Vague 4 la persistance transactionnelle et l'émission de `task_events`, avec rollback conjoint et append-only.
- L'API de lecture, la pagination et la timeline sont explicitement reportées en Vague 5.
- TASK-141 doit livrer les rôles runtime/migration avant les travaux dépendant des privilèges append-only.
- TASK-023 existe, mais ses critères restent plus génériques que le contrat TS-022 ; ils doivent être détaillés avant son exécution.

### E5 / TS-031

- Le tool-calling fait partie de la Vague 4 et doit utiliser le contrat d'exécution E6.
- La persistance dans `llm_calls` est reportée en Vague 5.
- Le faux provider est autorisé pour les tests et un environnement de développement explicitement configuré ; il ne doit jamais être le provider par défaut en production.
- Le code de configuration consulté limite actuellement le provider fake à `AICOS_ENV=test`. Le CTO doit confirmer et implémenter l'écart pour le développement explicitement configuré sans ouvrir de fallback production.

### E9 / TS-070 et TS-072

- TS-070 : PR #75 fusionnée ; TS-070 demeure In Review dans Notion.
- TS-072 : la chaîne doit détecter les altérations, suppressions intermédiaires et troncatures terminales via checkpoint/attestation.
- Les métadonnées en clair sont strictement limitées aux identifiants techniques, type, timestamp, acteur, références/corrélation et empreintes nécessaires.
- TASK-141 fournit les rôles PostgreSQL séparés ; TASK-140 porte le journal d'audit chaîné.

### Historique unifié / TASK-077

TASK-077 dépend des sources E2, E4, E5, E6 et E9. TS-042 ne dispose toujours pas de critères d'acceptation, DoR, DoD ni stratégie de test complets dans Notion. Ne pas simuler une source absente ; clarifier le contrat E6 avant de considérer TASK-077 faisable en intégration.

## 4. Arbitrages CEO validés et appliqués — 2026-12-31

Les cinq arbitrages ont été validés par le CEO et reportés dans Notion ainsi que dans ce miroir documentaire :

1. **TS-021 — Retry :** permission dédiée `tasks.retry`, vérifiée côté serveur avec préconditions, sans restriction CEO-only ; acteur, motif, date et tentative tracés.
2. **TS-021 — Business Unit :** rattachement facultatif ; une tâche sans BU est valide. Si une BU est renseignée, les contrôles d'accès et d'isolation restent obligatoires.
3. **US-012 / TS-072 — Audit before/after :** conserver les valeurs des champs explicitement allowlistés et non sensibles ; masquer/expurger secrets, tokens, credentials, données personnelles sensibles, prompts/instructions bruts et payloads sensibles. La politique de redaction est testée.
4. **E2/E3/E4 — Cycle de vie hybride :** transaction locale atomique pour la mutation et l'enregistrement de la demande durable (commande/outbox) ; traitements asynchrones et effets externes via consommateurs idempotents, corrélés, rejouables et à résultat persistant. E2, E3 et E4 conservent chacun la propriété de leurs états.
5. **E34 — Historique indisponible :** comportement extrait dans TASK-142, tâche UI distincte dépendante de TASK-063 et TASK-077 ; TASK-063 reste centré sur la fiche et l'affichage des événements réellement disponibles.

Ces décisions clarifient le backlog mais ne constituent ni une preuve d'implémentation, ni une acceptation de US/TS. Les statuts Notion restent inchangés.

## 5. GitHub — état vérifié pendant l'audit

| PR | État | Observation |
|---|---|---|
| #75 | Fusionnée | Implémentation TS-070 ; TS-070 reste à accepter dans Notion |
| #76 | Ouverte | PR documentaire ; check `branch-name` échoué ; contenu incomplet et assertions obsolètes |
| #77 | Ouverte | Implémentation TS-021 ; contrôles consultés réussis |
| #78 | Ouverte | Synchronisation documentaire et ADR-0022 proposées ; arbitrages non résolus |

La branche de cette mise à jour documentaire est `docs/TS-021_vague-4-audit-corrections`. Cette modification est soumise en PR ; elle n'est pas fusionnée.

## 6. Conditions de sortie Vague 4

La Vague 4 ne peut être déclarée terminée qu'après :

1. résolution des arbitrages CEO affectant les exigences ;
2. TASK-141 livré et vérifié par tests PostgreSQL positifs/négatifs ;
3. TS-021 et TS-022 implémentées avec migrations aller/retour, tests de concurrence, rollback et permissions ;
4. TS-031 livré avec tool-calling conforme, faux provider correctement isolé et sans persistance `llm_calls` ;
5. TS-070 et TS-072 vérifiées selon leurs critères, y compris checkpoint/troncature terminale ;
6. CI requise verte, documentation alignée et revue technique terminée ;
7. acceptation explicite PO/CEO des TS après vérification de chaque critère.

**Règle de gouvernance :** aucune US/TS n'est clôturée automatiquement. Les statuts Notion ne changent qu'après instruction explicite et acceptation PO/CEO.
