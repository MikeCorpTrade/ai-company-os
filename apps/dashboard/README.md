# Dashboard (`apps/dashboard`)

Dashboard CEO d'AI Company OS : Next.js (App Router), TypeScript strict, Tailwind CSS v4,
shadcn/ui, ESLint, Prettier et Vitest. C'est un **client pur de l'API** : aucune logique métier
(voir [docs/architecture/overview.md](../../docs/architecture/overview.md)).

## Démarrer

Prérequis : Node.js ≥ 24 et pnpm (version épinglée dans le `package.json` racine).

```bash
pnpm install                 # à la racine du repo
pnpm -C apps/dashboard dev   # http://localhost:3000
```

## Scripts

| Script                    | Rôle                                                       |
| ------------------------- | ---------------------------------------------------------- |
| `dev` / `build` / `start` | Serveur de dev, build de production, serveur de production |
| `lint`                    | ESLint (config Next), zéro avertissement toléré            |
| `format` / `format:check` | Prettier (écriture / vérification)                         |
| `typecheck`               | `tsc --noEmit`                                             |
| `test`                    | Vitest + Testing Library                                   |

## Configuration

| Variable                  | Rôle                                                                                       | Défaut                                             |
| ------------------------- | ------------------------------------------------------------------------------------------ | -------------------------------------------------- |
| `API_INTERNAL_URL`        | URL de l'API vue par le serveur Next.js, lue au runtime (ex. `http://api:8000` en Compose) | repli sur `NEXT_PUBLIC_API_URL`                    |
| `NEXT_PUBLIC_API_URL`     | URL de l'API backend                                                                       | `http://localhost:8000` (dev uniquement)           |
| `NEXT_TELEMETRY_DISABLED` | Télémétrie Next.js                                                                         | `1`, forcé par les scripts `dev`, `build`, `start` |

Voir [.env.example](.env.example). Les variables `NEXT_PUBLIC_*` sont figées au moment du build ; `API_INTERNAL_URL` est lue au runtime. En production, une URL absente ou invalide n'a pas de repli : la carte affiche « API injoignable ». En-têtes de sécurité (CSP, `frame-ancestors 'none'`, `nosniff`, `no-referrer`) : voir `next.config.ts`.

## Tokens et thèmes

- **Tokens** : tous dans [src/app/globals.css](src/app/globals.css), une ligne par token, au format
  `light-dark(clair, sombre)`. Chaque couleur d'état (`success`, `warning`, `info`, `destructive`)
  a sa couleur de texte `*-foreground`.
- **Règles d'usage** : aucune couleur en dur dans les composants ; `ring` et `input` sans opacité ;
  la bordure d'un champ utilise `input`, `border` est décoratif. Les tests
  [globals.test.ts](src/app/globals.test.ts) vérifient ces règles et les contrastes WCAG. Un nouveau
  token de couleur doit y être ajouté.
- **Thème** : clair, sombre ou système. Le choix est gardé un an dans le cookie non sensible
  `aicos-theme` (`light`, `dark` ou `system` ; toute autre valeur vaut `system`). Le serveur le lit et
  pose la classe sur `<html>` : pas de script en ligne, pas de flash. Sans choix, le CSS suit
  `prefers-color-scheme`. La variante Tailwind `dark:` suit la même règle.

## Règles

- **Un seul point de sortie réseau** : [src/lib/api.ts](src/lib/api.ts). ESLint refuse `fetch`
  partout ailleurs (CA2 de TS-003 : aucun appel réseau autre que l'API backend).
- **Aucune ressource externe** : polices système, pas de Google Fonts ni de CDN.
- **Aucune télémétrie**.
- Composants shadcn/ui dans `src/components/ui` (style `new-york`, base `neutral`, voir
  [components.json](components.json)). Ils sont ajoutés à la main ou via `pnpm dlx shadcn add`,
  puis relus : le code est versionné dans le repo.
- Le client TypeScript de l'API sera généré depuis l'OpenAPI (ADR-0001) dans une story ultérieure.
