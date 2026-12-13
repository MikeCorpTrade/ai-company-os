# Hébergement et compatibilité ARM64

*Phase 0. Informations vérifiées le 2026-12-13 auprès de sources récentes. Les free tiers changent souvent : revérifier avant chaque déploiement.*

## 6. VPS gratuits

| Offre | Ressources (2026) | Statut | Risques |
|---|---|---|---|
| **Oracle Always Free A1** | **2 OCPU / 12 Go** (1 500 OCPU-h, 9 000 Go-h par mois) depuis juin 2026 (avant : 4/24), 200 Go de stockage bloc | Gratuit sous conditions, carte requise | Capacité A1 souvent indisponible ; inscriptions refusées ; récupération des instances inactives (CPU p95 < 20 % sur 7 jours selon des sources tierces, non confirmé officiellement) ; instances hors quota coupées puis supprimées ; le passage en PAYG évite la récupération mais **expose à des frais** |
| Google Cloud e2-micro | 2 vCPU partagés, 1 Go RAM, 30 Go disque, régions US | Gratuit sous conditions | Trop petit pour la stack complète |
| AWS | Crédits (~100-200 $) sur 6 mois | **Pas gratuit durablement** | Bascule vers la facturation |
| Machine personnelle | Selon le matériel | 0 € (électricité) | Disponibilité, IP domestique ; accès via WireGuard |

### Décision

- **Phase 1 en local uniquement**, sans aucune exposition réseau.
- Oracle A1 reste une cible *possible* en P6. Si on la retient :
  - stack `core` seulement, sans LLM local ;
  - alertes budget Oracle configurées à 0 € ;
  - sauvegardes stockées hors Oracle.

Voir [ADR-0010](../adr/0010-deployment-local-first.md).

### Pré-requis sur la machine de dev actuelle

La VM VirtualBox actuelle (4 vCPU, 15 Go RAM) présente trois manques :

- seulement 8,9 Go de disque libre → **agrandir à ≥ 40 Go** ;
- pas de swap → **ajouter 4 Go de swap** ;
- Docker absent → **installer Docker Engine**, pas Docker Desktop.

## 7. Compatibilité ARM64

| Composant | ARM64 | Note |
|---|---|---|
| postgres / pgvector, valkey, caddy, node, python (images officielles) | ✅ multi-arch | |
| Ollama Linux | ✅ | CPU seulement sur A1 |
| Wheels Python (asyncpg/psycopg, pydantic-core, argon2-cffi, uvloop) | ✅ aarch64 | À valider en CI |
| Next.js (SWC) | ✅ linux-arm64 | |
| Dépendances ML lourdes (torch…) | ⚠️ évitées | Aucune au MVP |

Règles :

- images construites avec `docker buildx --platform linux/amd64,linux/arm64` ;
- aucune image amd64-only ;
- test de démarrage sous QEMU arm64 en CI avant tout déploiement ARM.

## Sources

- [InfoQ – Oracle divise par deux les limites A1](https://www.infoq.com/news/2026/07/oracle-cloud-free-tier-limits/), [Oracle – Always Free Resources](https://docs.oracle.com/en-us/iaas/Content/FreeTier/resourceref.htm), [epifive](https://www.epifive.com/blog/oracle-cloud-always-free-tier-what-you-get), [site2us](https://site2us.com/en/servers/oracle-cloud-free-tier), [bestusavps](https://bestusavps.com/reviews/oracle-cloud/)
- [freetier.co](https://freetier.co/articles/cloud-provider-free-tiers-2026), [Rackspace – AWS free tier](https://spot.rackspace.com/blog/aws-free-tier), [GCP free](https://bestusavps.com/deals/google-cloud-free/)
