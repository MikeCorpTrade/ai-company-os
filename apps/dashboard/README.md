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
| `DASHBOARD_ALLOWED_HOSTS` | Noms acceptés dans l'en-tête `Host`, sans port, séparés par des virgules, lus au runtime   | `localhost,127.0.0.1`                              |
| `NEXT_TELEMETRY_DISABLED` | Télémétrie Next.js                                                                         | `1`, forcé par les scripts `dev`, `build`, `start` |

Voir [.env.example](.env.example). Les variables `NEXT_PUBLIC_*` sont figées au moment du build ; `API_INTERNAL_URL` est lue au runtime. En production, une URL absente ou invalide n'a pas de repli : la carte affiche « API injoignable ». En-têtes de sécurité (CSP, `frame-ancestors 'none'`, `nosniff`, `no-referrer`) : voir `next.config.ts`.

**Accès local seulement (TS-014)** : `dev` et `start` n'écoutent que sur `127.0.0.1`, et [src/proxy.ts](src/proxy.ts) répond 403 à toute requête dont l'en-tête `Host` n'est pas autorisé.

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

## Shell et navigation (`src/components/shell`)

`AppShell`, posé par le layout racine, entoure toutes les pages : lien d'évitement, menu, sélecteur de
thème et repère `main` unique. Le menu est à gauche à partir de 1024 px, en haut en dessous. Une page
ne rend donc ni `main` ni nom du produit : seulement son `h1`, son contenu et son titre d'onglet.

- **Ajouter une destination** : livrer sa page, puis l'ajouter à [routes.ts](src/lib/routes.ts), seule
  liste des liens du menu. Un test refuse une entrée sans `page.tsx`.
- **États communs** : `error.tsx` et `not-found.tsx` s'affichent dans le shell.
  `global-error.tsx` le remplace si le layout lui-même échoue ; le thème suit alors le système.
- **Chargement** : pas de `loading.tsx` à la racine. Il figerait le statut HTTP à 200 (plus de vraie
  404 pour un agent inconnu) et la page resterait un squelette sans JavaScript. Une page utilise
  plutôt `LoadingBoundary` : squelette pendant une navigation, page complète au premier chargement.
  Ce choix ne change plus ensuite (`KeptSuspense`) : une écriture ne remonte donc pas la page.
  Seule la vue d'ensemble garde son `loading.tsx`, dans le groupe `(overview)`.
- **404** : Next.js recharge le document quand on quitte une adresse inconnue. Entre deux pages
  livrées, le shell reste en place.

## Agents (`src/components/agents`)

| Page                                    | Rôle                                                           |
| --------------------------------------- | -------------------------------------------------------------- |
| `/agents`, `/agents/[id]`               | Liste, fiche                                                   |
| `/agents/new`, `/agents/[id]/edit`      | Création, modification du profil                               |
| `/agents/[id]/instructions`             | Versions ; `/new?from=` crée, `/compare?from=&to=` compare     |
| `/agents/[id]/instructions/[versionId]` | Lecture, activation et restauration, chacune avec confirmation |
| `/agents/[id]/permissions`              | Accorder, révoquer ; `?history=true` montre les révoquées      |
| `/agents/[id]/model`                    | Modèle actuel et choix parmi les modèles utilisables           |

La fiche porte aussi la désactivation, la réactivation et la suppression, chacune avec motif et
confirmation. L'avatar n'est pas modifiable ici ; il n'est jamais écrasé.

- **État et statut** : l'état (actif, désactivé, supprimé) est décidé par le CEO ; le statut dit ce que
  l'agent fait en ce moment. Un filtre d'état l'emporte sur « Inclure les agents supprimés ».
- **Modèle** : seuls les modèles utilisables sont proposés, les autres sont listés avec le motif du
  refus. Le catalogue est vide tant qu'aucun fournisseur n'est choisi (TS-030) ; la page le dit.

- **Filtres et pagination** : dans l'URL, sous les noms de l'API, qui les valide et les applique. Le
  formulaire GET marche sans JavaScript. Le curseur ne va que vers l'avant : « Page suivante » et
  « Revenir au début ».
- **Agents supprimés** : absents de la liste sauf demande ; leur fiche reste lisible, avec un
  avertissement.
- **Réponses de l'API** : `api.ts` vérifie leur format et rend un état (`ok`, `invalid`,
  `not-found`, `unavailable`), sans lever ni reprendre le message d'origine.

### Écritures

Elles passent par les Server Actions de [actions.ts](src/app/agents/actions.ts), puis par `api.ts`.

- **Point d'entrée public** : une action est un POST que n'importe quel programme local peut envoyer.
  Elle contrôle la forme de tous ses arguments ; `api.ts` contrôle les UUID avant d'en faire un
  chemin. Next.js refuse une `Origin` différente de l'hôte, et `proxy.ts` un `Host` inconnu.
- **Validation** : l'API seule. Ses messages sont affichés sous chaque champ (`fields`).
- **Trois résultats** : `ok` ; `refused`, rien n'est écrit ; `uncertain` (délai dépassé, erreur 5xx),
  l'écriture a peut-être abouti. Aucun nouvel essai automatique, et le message le dit.
- **Conflit de version** : le formulaire envoie la version lue à son ouverture et les seuls champs
  modifiés. Après un 409, la saisie reste affichée ; seul un rechargement permet de réécrire.
- **JavaScript requis** : le bouton d'envoi reste inactif tant qu'il n'est pas chargé.
- **Fins de ligne** : un `<textarea>` remplace CRLF et CR par LF. Le reste du texte est gardé au
  caractère près, espaces et sauts de ligne de bord compris. Repartir d'une version en CRLF la
  convertit donc en LF (le formulaire le dit) ; la restaurer la copie à l'identique, côté API.

## Primitives (`src/components/ui`)

Un fichier par primitive. Celles marquées ◆ reposent sur [Base UI](https://base-ui.com) ; les autres
n'ont aucune bibliothèque.

| Primitive                | Écran prévu                                                       |
| ------------------------ | ----------------------------------------------------------------- |
| `Button`                 | Tous ; `loading` pendant un enregistrement                        |
| `Field`                  | Création et édition d'un agent ou d'une tâche                     |
| `Input`, `Textarea`      | Nom, recherche ; instructions, description                        |
| `Select` ◆               | Niveau, superviseur, filtres des listes                           |
| `Checkbox` ◆             | Filtre « agents supprimés », permissions                          |
| `Switch` ◆               | Réglages (TASK-071)                                               |
| `StatusBadge`            | Statut d'un agent ou d'une tâche, état de l'API                   |
| `Table`                  | Listes d'agents, de tâches et journal d'audit                     |
| `Tabs` ◆                 | Profil d'un agent, détail d'une tâche                             |
| `Menu` ◆, `Tooltip` ◆    | Actions d'une ligne (bouton « … »)                                |
| `Dialog` ◆               | Création rapide d'une tâche                                       |
| `ConfirmDialog` ◆        | Suppression d'un agent, avec motif ; annulation d'une tâche       |
| `Alert`                  | Échec d'un enregistrement, avertissement                          |
| `EmptyState`, `Skeleton` | Liste vide, chargement                                            |
| `Card`                   | Overview et formulaires ; `CardTitle` demande son niveau de titre |

À savoir :

- **Lien qui ressemble à un bouton** : `<Link className={buttonClassName()}>` (`button-style.ts`).
- **Bouton qui ouvre** : `<DialogTrigger render={<Button />}>Ouvrir</DialogTrigger>`.
- **Textes d'agents** : ils ne sont pas fiables. Les passer comme texte, jamais en HTML brut.
- **CSP** : `Select` désactive la balise `<style>` de Base UI. Reste une limite : `Select`, `Checkbox`
  et `Switch` servent un champ caché avec un attribut `style`. La future CSP à nonce (TS-012) devra
  prévoir `style-src-attr 'unsafe-inline'` ; sinon le navigateur journalise un refus, sans effet
  visible.
- **Poids** : le JavaScript d'une primitive ne pèse que sur les pages qui l'utilisent. Ses classes
  rejoignent la feuille de style unique, partagée par toutes les pages.

Tests dans un vrai navigateur (focus, clavier, 320 px, thèmes, CSP stricte) : le banc d'essai
[bench/](bench/) n'est servi que pendant les tests et n'est jamais livré. La CI les lance dans le
job `e2e` ; en local :

```bash
pnpm -C apps/e2e exec playwright install chromium   # une seule fois
pnpm -C apps/e2e e2e:primitives
```

## Règles

- **Un seul point de sortie réseau** : [src/lib/api.ts](src/lib/api.ts). ESLint refuse `fetch`
  partout ailleurs (CA2 de TS-003 : aucun appel réseau autre que l'API backend).
- **Aucune ressource externe** : polices système, pas de Google Fonts ni de CDN.
- **Aucune télémétrie**.
- Primitives dans `src/components/ui`, écrites à la main. [components.json](components.json) vise le
  style shadcn/ui `base-vega`, conçu pour Base UI. Le code de `pnpm dlx shadcn add` doit être adapté
  avant d'être versionné : il importe `cn` et `lucide-react`, deux paquets absents du projet.
- Le client TypeScript de l'API sera généré depuis l'OpenAPI (ADR-0001) dans une story ultérieure.
