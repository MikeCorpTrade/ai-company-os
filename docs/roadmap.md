# Roadmap, MVP et risques

*Rédigée en Phase 0 ; la Phase 1 est en cours, avec les lots 1.0 et 1.1 livrés côté code (avancement : [PROGRESS.md](../PROGRESS.md)). Chaque phase démarre uniquement sur feu vert explicite du CEO. Le détail des stories se trouve dans [backlog.md](backlog.md).*

## 15. Découpage du MVP (Phase 1)

| Lot | EPIC | Contenu | Critère de fin |
|---|---|---|---|
| 1.0 Socle | E0 | Docker Engine, Compose `core`, Postgres, backend (uv), Next.js, CI backend/dashboard/E2E | `docker compose up` → `/healthz` vert ; CI verte ; critères de sortie E0 du backlog. Reste à vérifier : première publication d'une image Docker par tag `v*` |
| 1.1 Agents | E2 | Contrats API et règles métier : CRUD, instructions versionnées avec activation explicite, permissions modifiables par le CEO seulement, budget externe initial à 0, statuts réels | Un agent ne peut pas modifier ses permissions (test) ; contrats E3 à E6 validés, sans attendre leur livraison ; aucun test d'interface exigé |
| 1.2 Tâches | E3 | Machine à états, sous-tâches, dépendances, livrable obligatoire, historique | Toutes les transitions testées |
| 1.3 Worker | E4 | File `task_runs`, version d'instructions épinglée, baux, heartbeat, reprise, idempotence | `kill -9` du worker → reprise sans doublon ; `failed` après le nombre maximal de tentatives ; run refusé sans version active |
| 1.4 LLM | E5 | `LLMProvider`, adaptateur OpenAI-compatible, routeur, quotas | Run réel ; panne du fournisseur signalée dans les diagnostics, sans passer l'agent en `offline` |
| 1.5 Runtime | E6 | Boucle de tool-calling bornée et outils MVP ; charge uniquement la version épinglée dans le run | Le COO décompose une demande et deux agents livrent |
| 1.6 Approbations | E7 | `action_requests` hachées, Approval Center | Réutilisation et altération refusées |
| 1.7 Dashboard | E8 | Overview, Agents, Tasks (liste et Kanban), Approvals, Audit, SSE | Aucun bouton inactif, aucune donnée fictive |
| 1.8 Observabilité | E9 | Logs JSON, historique d'exécution, page santé | |
| 1.9 Expérience premium (incrémentale) | E34 | Design system, thèmes, shell UX et amélioration des surfaces E8 existantes ; pas de duplication des fonctionnalités MVP | Qualité UX/accessibilité/performance validées ; fonctionnalités et contrats métier restent ceux d'E8/E2/E3/E4 |

Chaque EPIC est acceptée sur ses propres livrables : les contrats entre EPICs sont validés, mais la livraison des EPICs consommatrices ne conditionne pas sa clôture.

Le MVP (E0, E2 à E9) est utilisable uniquement en environnement local sans authentification. E34 améliore progressivement l'expérience des surfaces E8 sans créer de seconde implémentation fonctionnelle. Le mode local reste protégé par TS-014 (mode réseau explicite `AICOS_NETWORK_MODE` avec échec fermé par défaut ; écoute non-loopback autorisée uniquement dans le mode conteneur défini par l'image Docker ; ports publiés par la configuration Compose résolue limités au loopback hôte, sans `network_mode: host` ; validation Host/Origin et contrôle CI). E1 (authentification et sécurité) doit être terminé, en complément de TS-014, avant toute exposition réseau ou ouverture multi-utilisateur.

Les pages Organization, Projects, BU, Memory, Finance et Analytics n'apparaissent pas au MVP : on évite les coquilles vides.

## 16. Phases

| Phase | Contenu | EPICs |
|---|---|---|
| P0 | Conception, ADR, backlog, gouvernance du repo | — |
| P1 | MVP fonctionnel, sans authentification ; expérience premium incrémentale en parallèle | E0, E2 à E9, E34 |
| P1.5 | Authentification et sécurité de base ; après validation du MVP et avant toute exposition réseau ou ouverture multi-utilisateur | E1 |
| P2 | Hiérarchie, communication et délégation, mémoire (FTS), projets, notifications, fetch web filtré | E10 à E13 |
| P3 | Business Units, isolation RLS, Business Launch, AI Hiring, agents partagés | E14 à E16 |
| P4 | Planification, délégation intelligente, sandbox d'exécution, LangGraph optionnel | E17, E18 |
| P5 | Finance, Cost Guard étendu, CFO en lecture seule, routage de modèles | E19, E20 |
| P6 | Déploiement VPS, sauvegardes, monitoring, charge, résilience, Valkey si besoin (après E1) | E21 |

## 17. Risques et compromis

| Risque | Impact | Mitigation |
|---|---|---|
| Disque de la VM limité à 25 Go | Builds Docker et modèles locaux impossibles si le disque est plein | Au moins 5 Go libres en régime de travail, 4 Go de swap (TS-011), nettoyage régulier |
| LLM gratuits lents ou limités | Agents lents, quotas épuisés | Exécution asynchrone, quotas visibles, plusieurs fournisseurs |
| Free tiers : usage des données, CGU changeantes | Fuite de données, coupure | Pas de données sensibles ; politique par fournisseur |
| Oracle : récupération, capacité, frais PAYG | Perte du service | Local d'abord, sauvegardes hors Oracle, alertes à 0 € |
| Petits modèles peu fiables en tool-calling | Tâches ratées | JSON strict validé, réessais bornés, livrable requis, revue |
| File maison sur PG | Bugs de concurrence | Pattern standard, tests de crash, repli Procrastinate |
| Boucles d'agents | Consommation de quota | Limites dures côté backend |
| Injection de prompt | Action non voulue | Capacités côté serveur, approbations hachées |
| Repo public | Exposition du code | Secrets hors repo, gitleaks, push protection ; licence « tous droits réservés » |
| Agents IA de revue faillibles | Faux positifs ou négatifs | Commentaires seulement ; les scanners déterministes sont bloquants ; le CEO décide |
| Périmètre énorme | Projet jamais livré | MVP strict, phases validées |

## Décisions encore ouvertes

| Décision | Moment | Story |
|---|---|---|
| Fournisseur LLM free tier du MVP et/ou modèle Ollama local ([comparaison](llm-offres-gratuites.md)) | Avant E5 : aucun modèle attribuable d'ici là | TS-030 |
| Licence du repo public | Libre | — |
| Hébergeur de production | P6 | TS-210 |
