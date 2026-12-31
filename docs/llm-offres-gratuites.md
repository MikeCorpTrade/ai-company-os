# Offres LLM gratuites — comparaison pour TS-030

*Pages officielles consultées le 2026-12-31. Aucun compte créé, aucun appel testé. Ces offres changent
souvent : tout revérifier avant l'activation. Le choix revient au CEO.*

## Recommandation

**Cloudflare Workers AI en principal, Groq en secours, tous deux avec `gpt-oss-120b`.**

- Ce sont les deux seules offres étudiées qui sont gratuites sans durée limitée, interdisent
  l'entraînement sur nos données et proposent les appels d'outils.
- Le même modèle chez les deux limite l'écart de comportement en cas de bascule.
- Les deux passent par l'adaptateur OpenAI-compatible de TS-031.
- Sur l'offre Workers Free de Cloudflare, dépasser le quota renvoie une erreur, pas une facture.

La capacité suffit pour un MVP, pas pour des agents actifs en continu : **environ 10 à 15 runs par jour et par
fournisseur** (estimation ci-dessous).

## Comparaison

| Offre | Quota gratuit | Entraînement sur nos données | Conservation | Verdict |
|---|---|---|---|---|
| **Cloudflare Workers AI** | 10 000 « neurons » par jour ; 300 requêtes/min pour les modèles qui n'exigent pas l'offre payante | Non | Seulement le temps du traitement, hors options de journalisation | **Principal** |
| **Groq** | Affiché : 10 requêtes/min, 100/jour, 8 000 tokens/min, 200 000 tokens/jour. À confirmer dans le compte | Non, sauf accord du client | Non par défaut ; journaux d'abus jusqu'à 30 jours, option sans conservation ; stockage aux États-Unis | **Secours** |
| **OpenRouter `:free`** | 20 requêtes/min, 50/jour ; 1 000/jour après 10 crédits achetés | Dépend du fournisseur derrière chaque modèle ; réglage pour exclure ceux qui entraînent | OpenRouter ne stocke pas les textes par défaut ; variable derrière | Essais avec données fictives |
| **Gemini API** | Non publié, visible seulement dans AI Studio | **Oui** hors EEE, Suisse et Royaume-Uni, avec relecture humaine possible ; non dans ces pays | Non vérifiée | Écarté pour l'instant |
| **Cerebras** | Essai : 5 $ de crédits, 30 jours, moyen de paiement exigé | Non | Entrées et sorties non conservées, selon sa politique | Écarté : pas d'offre gratuite permanente |
| **Mistral** | Aucun usage de l'API en mode gratuit | Sans objet | Sans objet | Écarté : l'API demande un paiement |
| **GitHub Models** | Service arrêté le 2026-07-30 | Sans objet | Sans objet | Écarté |
| **Ollama local** | Illimité | Non, tout reste sur la machine | Locale | Option pour les données sensibles, plus tard |

### Points d'attention

- **Cloudflare** : les pages lues ne disent pas si `gpt-oss-120b` exige l'offre payante, ni où les données
  sont traitées. Certains modèles tournent chez des tiers. Ne pas activer AI Gateway, qui peut journaliser et rerouter.
- **Groq** : le tableau affiché porte la mention « Developer plan », et des sources tierces
  annoncent encore 30 requêtes/min et 1 000/jour. La limite de 8 000 tokens par minute borne aussi la taille d'un appel.
- **OpenRouter** : 14 modèles `:free` listés, tous avec appels d'outils, mais un seul fournisseur derrière
  chacun des cinq modèles vérifiés. Acheter des crédits serait une dépense, donc une décision du CEO.
- **Gemini** : dans l'EEE, en Suisse et au Royaume-Uni, une application proposée à des utilisateurs doit
  passer par l'offre payante. À revoir si le produit sort de l'usage personnel.
- **Ollama** : 4 cœurs sans GPU et 2,7 Go de disque libre. Même un petit modèle (2 à 4 Go) ne tient pas
  sans nettoyage, et il serait faible en planification.

## Estimation de capacité

Hypothèse à remplacer par des mesures : un run = 5 appels de 3 000 tokens en entrée et 500 en sortie.

| Offre et modèle | Appels par jour | Runs par jour | Ce qui limite |
|---|---|---|---|
| Cloudflare, `gpt-oss-120b` | environ 77 | environ 15 | Neurons (environ 130 par appel) |
| Cloudflare, `gpt-oss-20b` | environ 147 | environ 29 | Neurons (environ 68 par appel) |
| Groq, `gpt-oss-120b` | environ 57 | environ 11 | 200 000 tokens par jour |
| OpenRouter `:free` | 50 | 10 | Nombre de requêtes |

`gpt-oss-20b` peut servir aux tâches simples (classer, résumer) pour économiser le quota.

## Règles proposées

1. Aucun secret, donnée personnelle ou donnée client envoyé à une offre gratuite, même sans entraînement.
2. Aucun moyen de paiement enregistré : le blocage ne dépend pas seulement de notre code.
3. La bascule vers Groq est un choix explicite dans la configuration, jamais un repli caché (TS-030, CA4).
4. Quota épuisé : le run et l'agent passent à `waiting` jusqu'à la date de reprise (ADR-0021).

## Avant l'activation (TS-030)

- [ ] CEO : choisir, puis créer les comptes sans moyen de paiement. Les clés ne passent jamais par le chat.
- [ ] Confirmer dans chaque compte le quota réel et l'accès gratuit à `gpt-oss-120b`.
- [ ] Lire les textes non vérifiés : conditions générales et règles d'usage de l'IA de Cloudflare, accords de
      traitement des données des deux fournisseurs. Le contrat de Groq n'a été lu qu'en partie.
- [ ] Vérifier la licence de `gpt-oss-120b` (Apache 2.0 selon notre registre d'architecture), puis compléter [licenses.md](licenses.md).
- [ ] Mesurer un run réel avec des données fictives, dont la qualité des appels d'outils en français.

La vague 4 n'attend pas ce choix : TS-031 se développe avec un faux fournisseur.

## Sources

- **Cloudflare** : [prix](https://developers.cloudflare.com/workers-ai/platform/pricing/), [limites](https://developers.cloudflare.com/workers-ai/platform/limits/), [données](https://developers.cloudflare.com/workers-ai/platform/data-usage/), [modèle](https://developers.cloudflare.com/workers-ai/models/gpt-oss-120b/), [compatibilité OpenAI](https://developers.cloudflare.com/workers-ai/configuration/open-ai-compatibility/), [conditions](https://www.cloudflare.com/service-specific-terms-developer-platform/)
- **Groq** : [limites](https://console.groq.com/docs/rate-limits), [données](https://console.groq.com/docs/your-data), [contrat](https://console.groq.com/docs/legal/services-agreement), [modèle](https://console.groq.com/docs/model/openai/gpt-oss-120b) ; quotas divergents : [benchlm](https://benchlm.ai/free-tier/groq), [activepieces](https://www.activepieces.com/blog/groq-free-tier-daily-request-limits-2026-guide)
- **OpenRouter** : [limites](https://openrouter.ai/docs/api-reference/limits), [données](https://openrouter.ai/docs/guides/privacy/data-collection), [fournisseurs](https://openrouter.ai/docs/guides/privacy/provider-logging), [liste des modèles](https://openrouter.ai/api/v1/models)
- **Gemini** : [prix](https://ai.google.dev/gemini-api/docs/pricing), [limites](https://ai.google.dev/gemini-api/docs/rate-limits), [conditions](https://ai.google.dev/gemini-api/terms)
- **Cerebras** : [limites](https://inference-docs.cerebras.ai/support/rate-limits), [confidentialité](https://www.cerebras.ai/privacy-policy), [conditions](https://www.cerebras.ai/terms-of-service)
- **Mistral** : [usage et limites](https://docs.mistral.ai/deployment/ai-studio/tier) ; **GitHub Models** : [arrêt](https://docs.github.com/en/github-models/use-github-models/prototyping-with-ai-models)
