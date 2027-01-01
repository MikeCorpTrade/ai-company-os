# Registre des licences

*Tenu à jour à chaque ajout de dépendance. La CI (job `security / licenses`, story TS-008) refuse les licences non approuvées.*

## Politique

- **Approuvées** : MIT, BSD-2/3-Clause, Apache-2.0, ISC, PostgreSQL, MPL-2.0 (sans modification des fichiers), PSF.
- **Sur décision CEO** : LGPL (bibliothèques dynamiques), licences de modèles « open-weight » spécifiques.
- **Refusées par défaut** : GPL, AGPL, SSPL, BUSL, RSAL, toute licence « non commerciale ».

## 8. Composants de la stack

| Logiciel | Licence | Classification |
|---|---|---|
| Next.js, React, Tailwind, shadcn/ui, Recharts | MIT | Open source, gratuit |
| Outillage dashboard : TypeScript, ESLint, Prettier, Vitest, Vite, Testing Library, jsdom, clsx, tailwind-merge | Apache-2.0 (TypeScript), MIT (autres) | Open source, gratuit |
| Base UI (`@base-ui/react` 1.10.0, primitives du dashboard, TASK-059) ; transitifs : `@base-ui/utils`, `@floating-ui/*`, reselect, use-sync-external-store | MIT | Open source, gratuit. **Choix du CEO le 2026-12-28** |
| `@img/sharp-libvips` (dépendance optionnelle de Next.js via `sharp`, optimisation d'images, non utilisée à ce jour) | LGPL-3.0-or-later | ✅ Bibliothèque dynamique, non modifiée : **acceptée par le CEO le 2026-12-22** (TS-003, PR #18). Optimiseur d'images désactivé (`images.unoptimized`), aucun script d'installation autorisé. Transitifs notables : lightningcss et axe-core (MPL-2.0, non modifiés), caniuse-lite (données CC-BY-4.0) |
| FastAPI, Pydantic, SQLAlchemy, Alembic, structlog | MIT | Open source, gratuit |
| httpx (client HTTP des fournisseurs LLM, TS-031) ; transitifs : httpcore, certifi | BSD-3-Clause (httpx, httpcore), MPL-2.0 (certifi, non modifié) | Open source, gratuit |
| asyncpg (driver PostgreSQL, TS-004) ; transitifs : greenlet, Mako, MarkupSafe | Apache-2.0 (asyncpg), MIT AND PSF-2.0 (greenlet), MIT (Mako), BSD-3-Clause (MarkupSafe) | Open source, gratuit. Préféré à psycopg / psycopg2 (LGPL-3.0, refusée par défaut) |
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
| Trivy | Apache-2.0 | |
| pip-licenses 6.0.2 | MIT | Licences Python, lancé via `uvx` |
| `pnpm licenses list` (pnpm 12.30.1) | MIT | Licences Node, intégré à pnpm |
| pip-audit 2.10.1 | Apache-2.0 | |
| `pnpm audit` | MIT | Intégré à pnpm |
| Bandit 1.9.4 | Apache-2.0 | |
| Semgrep CE 1.190.0 | LGPL-2.1 | Outil CI lancé via `uvx`, pas embarqué dans le produit ; règles publiques `p/default`, sans compte ni token |
| CodeQL (`github/codeql-action`) | Gratuit pour les repos publics | Conditions GitHub |
| `actions/dependency-review-action` | MIT | Nécessite le graphe de dépendances GitHub (actif par défaut sur un repo public) |
| anthropics/claude-code-action | MIT | Utilise l'abonnement Claude du CEO |

### Contrôles automatiques (`security.yml`, TS-008)

| Check | Ce qu'il fait | Échoue si |
|---|---|---|
| `security / licenses` | pip-licenses sur toutes les dépendances prod et dev de `backend/uv.lock` (marqueurs de plateforme retirés), `pnpm licenses list` sur toutes les dépendances de `pnpm-lock.yaml` (binaires de toutes les plateformes), puis `.github/scripts/check_licenses.py` | une licence est refusée, non approuvée ou inconnue, ou une dépendance verrouillée n'a pas pu être contrôlée |
| `security / dependency-audit` | pip-audit (mêmes dépendances Python) et `pnpm audit` | pip-audit : toute vulnérabilité connue (l'outil n'expose pas la sévérité) ; pnpm : sévérité high ou critical |
| `security / sast` | Bandit sur `backend/src` et `.github/scripts` (hors tests), Semgrep CE `p/default` sur le dépôt | Bandit : sévérité et confiance ≥ medium ; Semgrep : tout résultat bloquant |
| `security / codeql (python)`, `security / codeql (javascript-typescript)` | Analyse CodeQL (`build-mode: none`), résultats dans l'onglet *Security → Code scanning* | l'analyse échoue (les alertes elles-mêmes ne font pas échouer le job : les bloquer passe par la règle « Code scanning results » d'un ruleset) |
| `security / dependency-review` | Sur PR uniquement, dépendances ajoutées ou modifiées | vulnérabilité ≥ high, ou licence GPL/AGPL/SSPL/BUSL (`deny-licenses`) |

**Politique appliquée** : [`.github/license-policy.toml`](../.github/license-policy.toml), version machine de la section « Politique » ci-dessus :

- refusées : motifs GPL, AGPL, SSPL (toutes variantes, `-only`, `-or-later`, noms longs), BUSL, RSAL, Commons Clause, non commerciales ;
- LGPL : refusée sauf pour les paquets listés dans `[lgpl]` (`@img/sharp-libvips-*`, et `@img/sharp-win32-*`, `@img/sharp-wasm32` qui embarquent la même libvips — extension **validée par le CEO le 2026-12-22**, PR #21) ;
- approuvées : la liste `approved` ; une licence absente de cette liste échoue même si elle n'est pas refusée. En plus de la politique ci-dessus, elle contient des licences permissives déjà présentes dans le lockfile : 0BSD (tslib), Python-2.0 (argparse), BlueOak-1.0.0 (lru-cache, minimatch…), CC0-1.0 et CC-BY-4.0 (données) ;
- expressions SPDX : `OR` passe si une branche passe, `AND` exige toutes les branches ; plusieurs classifiers PyPI séparés par `;` doivent tous passer ;
- licence inconnue : échec, sauf déclaration dans `[overrides]` (clé `nom@version`, licence lue à la source, justification). Seule exception à ce jour : `@img/sharp-win32-ia32@0.35.6` (non installable avec Node 24, licence lue sur le registre npm : `Apache-2.0 AND LGPL-3.0-or-later`).

Toute modification de la politique (licence approuvée, exception) est une décision du CEO.

**Faux positifs** :

- pip-audit / `pnpm audit` : ajouter l'identifiant (`GHSA-…`, `PYSEC-…`) à `PIP_AUDIT_IGNORE` ou `PNPM_AUDIT_IGNORE` dans le job `dependency-audit` de `security.yml`, avec un commentaire (raison, date de réexamen), dans une PR validée par le CEO ;
- Bandit : `# nosec BXXX` sur la ligne, avec la justification ;
- Semgrep : `# nosemgrep: <id-de-règle>` sur la ligne ou la ligne précédente, ou `--exclude-rule` dans le job `sast` pour une règle entière (justifiée en commentaire) ;
- CodeQL : rejet de l'alerte dans *Code scanning* avec le motif (*false positive*, *used in tests*).

Règles Semgrep exclues à ce jour (durcissements de configuration, pas des failles de code ; à traiter dans une story de suivi dédiée, recommandée au CEO le 2026-12-22) : `minimumReleaseAge`, `trustPolicy` et `blockExoticSubdeps` de pnpm, `cooldown` de Dependabot.

Licences ajoutées à la liste approuvée (permissives, déjà présentes dans le lockfile) : 0BSD, Python-2.0, BlueOak-1.0.0, CC0-1.0, CC-BY-4.0 (données) — **validées par le CEO le 2026-12-22** (PR #21).

**Risques résiduels connus des contrôles CI** (à durcir dans la même story de suivi) :
- les outils Python lancés via `uvx` (pip-licenses, pip-audit, Bandit, Semgrep) n'épinglent que le paquet de premier niveau : leurs dépendances transitives sont résolues sans hash. Impact limité (job `contents: read`, sans secret, `persist-credentials: false`) ; le risque est un résultat de contrôle falsifié par une dépendance compromise. Durcissement prévu : lockfile d'outils CI avec `--require-hashes` ;
- le job `licenses` active `supportedArchitectures` pour télécharger les binaires optionnels de toutes les plateformes ; l'intégrité vient du lockfile (`--frozen-lockfile`) et aucun script n'est exécuté (`--ignore-scripts`) ;
- les alertes CodeQL ne bloquent le merge que si la règle « Code scanning results » est ajoutée au ruleset (le « default setup » CodeQL du repo est désactivé, pas de conflit avec le mode avancé).

## Modèles IA

| Modèle | Licence | Usage commercial | Vérifié le |
|---|---|---|---|
| *(aucun modèle retenu pour l'instant — décision à prendre en TS-030)* | | | |

## Sources

- [Percona – changement de licence Redis](https://www.percona.com/blog/the-redis-license-has-changed-what-you-need-to-know/), [The Register – Redis 8 AGPL](https://www.theregister.com/2025/05/01/redis_returns_to_open_source/)
- [Licences open-weight 2026](https://13k.eu/en/policy/open-weight-licenses/)
