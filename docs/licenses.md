# Registre des licences

*Tenu à jour à chaque ajout de dépendance. La CI (story TS-008) refusera les licences non approuvées.*

## Politique

- **Approuvées** : MIT, BSD-2/3-Clause, Apache-2.0, ISC, PostgreSQL, MPL-2.0 (sans modification des fichiers), PSF.
- **Sur décision CEO** : LGPL (bibliothèques dynamiques), licences de modèles « open-weight » spécifiques.
- **Refusées par défaut** : GPL, AGPL, SSPL, BUSL, RSAL, toute licence « non commerciale ».

## 8. Composants de la stack

| Logiciel | Licence | Classification |
|---|---|---|
| Next.js, React, Tailwind, shadcn/ui, Recharts | MIT | Open source, gratuit |
| Outillage dashboard : TypeScript, ESLint, Prettier, Vitest, Vite, Testing Library, jsdom, clsx, tailwind-merge | Apache-2.0 (TypeScript), MIT (autres) | Open source, gratuit |
| `@img/sharp-libvips` (dépendance optionnelle de Next.js via `sharp`, optimisation d'images, non utilisée à ce jour) | LGPL-3.0-or-later | ✅ Bibliothèque dynamique, non modifiée : **acceptée par le CEO le 2026-12-22** (TS-003, PR #18). Optimiseur d'images désactivé (`images.unoptimized`), aucun script d'installation autorisé. Transitifs notables : lightningcss et axe-core (MPL-2.0, non modifiés), caniuse-lite (données CC-BY-4.0) |
| FastAPI, Pydantic, SQLAlchemy, Alembic, structlog | MIT | Open source, gratuit |
| Procrastinate (solution de repli), LangGraph (optionnel) | MIT | Open source, gratuit (LangGraph : à confirmer dans son LICENSE) |
| PostgreSQL, pgvector | PostgreSQL License | Open source, gratuit |
| Valkey | BSD-3-Clause | Open source, gratuit. Préféré à Redis 8 (tri-licence RSALv2 / SSPLv1 / AGPLv3) |
| Caddy | Apache-2.0 | Open source, gratuit (à confirmer dans son LICENSE) |
| Ollama | MIT | Open source, gratuit |
| Docker Engine / Compose | Apache-2.0 | Open source, gratuit |
| Docker Desktop | Propriétaire | ⚠️ Payant au-delà d'un seuil d'entreprise : **ne pas utiliser** |
| Modèles open-weight | Variable | Vérification individuelle obligatoire (voir ci-dessous) |
| API LLM free tier | CGU du fournisseur | Gratuit sous conditions, peut devenir payant |

## Outillage CI (GitHub Actions, repo public)

| Outil | Licence | Note |
|---|---|---|
| gitleaks | MIT | |
| Semgrep CE | LGPL-2.1 | Utilisé comme outil CI, pas embarqué dans le produit |
| Bandit | Apache-2.0 | |
| Trivy | Apache-2.0 | |
| pip-audit | Apache-2.0 | |
| CodeQL | Gratuit pour les repos publics | Conditions GitHub |
| anthropics/claude-code-action | MIT | Utilise l'abonnement Claude du CEO |

## Modèles IA

| Modèle | Licence | Usage commercial | Vérifié le |
|---|---|---|---|
| *(aucun modèle retenu pour l'instant — décision à prendre en TS-030)* | | | |

## Sources

- [Percona – changement de licence Redis](https://www.percona.com/blog/the-redis-license-has-changed-what-you-need-to-know/), [The Register – Redis 8 AGPL](https://www.theregister.com/2025/05/01/redis_returns_to_open_source/)
- [Licences open-weight 2026](https://13k.eu/en/policy/open-weight-licenses/)
