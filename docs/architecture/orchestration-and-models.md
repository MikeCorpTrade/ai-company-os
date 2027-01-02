# Orchestration et modèles IA

*Phase 0. Sources consultées le 2026-12-13 ; les informations de licence et de quota évoluent et doivent être revérifiées avant chaque choix.*

## 4. Technologies d'orchestration

| Option | Licence | Pour | Contre | Verdict |
|---|---|---|---|---|
| **Moteur maison** (machines à états + PG) | — | Contrôle total des statuts, limites, approbations et de l'idempotence ; peu de dépendances | À écrire et tester (~1-2 k lignes au MVP) | **Retenu (cœur)** |
| LangGraph | MIT (à confirmer dans le fichier LICENSE) | Graphes, checkpoints, human-in-the-loop | Écosystème LangChain ; sa persistance concurrencerait la nôtre | Optionnel en P4, derrière `WorkflowRunner` |
| CrewAI | MIT | Rôles et équipes rapides | Opinioné, contrôle fin limité, télémétrie à désactiver | Non |
| AutoGen / MS Agent Framework | MIT | Multi-agents conversationnels | Boucles difficiles à borner, API instable | Non |
| PydanticAI | MIT | Tool-calling typé, multi-provider | Dépendance de plus, non nécessaire | Possible plus tard |
| Temporal | MIT | Workflows durables de référence | Serveur lourd, complexité opérationnelle | Non |
| Procrastinate / SAQ / ARQ | MIT | Files de jobs | ARQ en maintenance seule ; ce sont des files, pas des orchestrateurs | Procrastinate = solution de repli de l'ADR-0004 |

## 5. Modèles locaux vs distants

| Catégorie | Exemples (licence à vérifier par modèle) | Coût | Matériel | Remarques |
|---|---|---|---|---|
| Local CPU petit (1-4 B, Q4) | Gemma 4 petites tailles (Apache 2.0 depuis avril 2026), Qwen3.x 4B (Apache 2.0), Ministral (Apache 2.0) | 0 € | 4-6 Go RAM, 2-4 Go disque | Classer, résumer, router ; faible en planification |
| Local CPU moyen (7-14 B, Q4) | Qwen 8B/14B, Mistral Small (Apache 2.0) | 0 € | 8-16 Go RAM, 5-9 Go disque | Lent sur CPU ; trop lourd pour la VM actuelle et pour un Oracle A1 qui porte toute la stack |
| Local GPU | gpt-oss (Apache 2.0), Qwen 27B+ | 0 € + matériel | GPU 16-24 Go+ | **Matériel supplémentaire** |
| Distant free tier | Cloudflare Workers AI, Groq, OpenRouter `:free`, Gemini API : quotas et conditions au 2026-12-31 dans [llm-offres-gratuites.md](../llm-offres-gratuites.md) | **Gratuit sous conditions** | aucun | Quotas variables ; données potentiellement utilisées pour l'entraînement (Gemini free) ; CGU à relire |
| Distant payant | Mistral, OpenAI, Anthropic… | **Payant** | aucun | Désactivé par le Cost Guard |
| Revue obligatoire | Llama 4 (licence Meta : seuil de 700 M MAU, attribution), grands Qwen sous licence propre | — | — | Ne pas utiliser sans revue de licence |

### Recommandation MVP

L'adaptateur OpenAI-compatible est configuré avec :

- **(a)** un fournisseur free tier distant, pour la qualité ;
- **(b)** en option locale, Ollama avec un modèle de 3-4 B sous Apache 2.0 (profil Compose `llm-local`). Le téléchargement est manuel, jamais automatique.

Si aucun fournisseur ne répond, le routeur échoue proprement et la panne est signalée dans les diagnostics. Elle ne rend pas à elle seule les agents `offline` : ce statut signifie exclusivement l'absence de heartbeat du worker. Pendant un retry, le run et l'agent sont `waiting` ; après un échec terminal, le run passe `failed` et l'agent `error`, puis l'agent revient à `idle` si le worker reste sain (TS-020, CA7).

**Décision ouverte** : le choix du fournisseur free tier distant est à faire au début de la Phase 1 (story TS-030).

### Règles

- On n'envoie aucune donnée sensible vers un free tier dont les conditions autorisent l'entraînement sur les données.
- La licence de chaque modèle est enregistrée dans le registre `model_licenses` avant usage.
- La RAM et le CPU sont mesurés par appel. Un modèle lourd n'est pas lancé si la RAM disponible est insuffisante.

## Sources

- [Licences open-weight 2026 (13k.eu)](https://13k.eu/en/policy/open-weight-licenses/), [celestinfo](https://www.celestinfo.com/open-weight-llm-licensing-guide.html), [Gemma (Wikipedia)](https://en.wikipedia.org/wiki/Gemma_(language_model))
- [Comparatif des API LLM gratuites (OpenRouter)](https://openrouter.ai/blog/tutorials/free-llm-apis-compared/), [vaaya](https://vaaya.ai/blog/free-llm-api), [byoklist](https://byoklist.com/guides/free-ai-api-keys)
- [arq (PyPI)](https://pypi.org/project/arq), [Procrastinate (PyPI)](https://pypi.org/pypi/procrastinate)
