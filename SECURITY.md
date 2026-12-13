# Politique de sécurité

## Signaler une vulnérabilité

**N'ouvrez pas d'issue publique.** Utilisez le signalement privé de GitHub (onglet *Security* → *Report a vulnerability*).

Merci d'indiquer la description, les étapes de reproduction, l'impact estimé et la version ou le commit concerné.

## Périmètre

Le projet est en développement, sans déploiement public. La stratégie de sécurité est décrite dans [docs/security/strategy.md](docs/security/strategy.md).

## Secrets

Aucun secret ne doit être commité. Le repo est protégé par le secret scanning et la push protection de GitHub, ainsi que par gitleaks en CI. Si un secret fuit, révoquez-le immédiatement : le retirer de l'historique ne suffit pas.
