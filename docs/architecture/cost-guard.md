# Cost Guard

*Phase 0. Voir [ADR-0007](../adr/0007-backend-enforced-cost-guard.md).*

## Configuration initiale (politique globale en BDD, modifiable par le CEO seulement, auditée)

| Paramètre | Valeur |
|---|---|
| Budget global | 0 € |
| Budget externe par agent | 0 € |
| `paid_providers` | `false` |
| `subscriptions` | `false` |
| `recurring_spend` | `false` |
| `payments` | `false` |

État (TS-037) : le budget par agent est en base (`agents.external_budget_cents`, 0). `paid_providers` est une constante à `false` dans le code : la politique en base viendra avec TS-032. Les autres paramètres ne sont pas encore développés.

## Points d'application (backend uniquement)

1. **Routeur LLM** : refuse tout fournisseur `cost_class=paid` tant que `paid_providers=false`. Les clés de ces fournisseurs ne sont même pas chargées.
2. **Registre d'outils** : refuse toute action de catégorie `spend` sans approbation valide (hash, non expirée, non consommée).
3. **Aucun outil de paiement n'existe.** L'exécution d'une dépense est toujours humaine.

## Quotas

- Table `provider_quotas` : requêtes et tokens par minute et par jour, pour chaque fournisseur free tier.
- Le contrôle est préventif : le refus intervient avant l'appel.
- Quand le quota est épuisé, l'agent passe en `waiting` (raison : quota). **Jamais de bascule silencieuse vers un fournisseur payant.**

## Limites par mission (valeurs initiales, ajustables par le CEO)

| Limite | Valeur |
|---|---|
| Profondeur de délégation | 3 |
| Appels LLM par run | 30 |
| Messages par conversation | 50 |
| Durée d'un run | 15 min |
| Sous-tâches par tâche | 10 |
| Tokens par tâche | 200 000 |

## Ledger

| Nature | Origine | Affichage |
|---|---|---|
| `real` | Saisie ou import par le CEO uniquement | « Réel » |
| `forecast` | Prévision validée par le CEO | « Prévisionnel » |
| `estimated` | Calcul automatique (ex. coût d'un `llm_call`) ou proposition d'un agent | « Estimé », jamais confondu avec le réel |

## Workflow de dépense (`spend_requests`)

1. Demande
2. Justification
3. Estimation
4. Bénéficiaire
5. Approbation du CEO (liée au hash)
6. Exécution par le CEO, hors système. Le système enregistre « exécuté par le CEO » et une écriture `real`.
