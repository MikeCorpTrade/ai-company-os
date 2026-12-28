# Audit de l'interface Next.js existante (TASK-057)

- **Date** : 2026-12-28. **Code audité** : `apps/dashboard` au commit `e0082ff` (`develop`).
- **Périmètre** : lecture et mesures seulement. Aucun fichier de `apps/dashboard/` n'est modifié.
- **Suite** : TASK-058 (tokens et thèmes), puis TASK-059 (primitives accessibles). Primitives : le CEO a retenu Base UI le 2026-12-28.

Chaque constat porte un niveau de preuve :

- **Mesuré** : obtenu par une commande ou un navigateur (méthode en [annexe](#annexe--méthode-de-mesure)).
- **Lu** : visible dans le code, avec fichier et ligne.
- **Supposé** : déduction à confirmer.

Sans autre précision, les chemins partent de `apps/dashboard/`.

## 1. Synthèse

L'interface est un squelette sain : une page, une carte, aucun composant client, des en-têtes de sécurité et un client API unique. Elle n'a pas de défaut bloquant pour l'usage actuel, qui se limite à lire l'état de l'API. Elle n'est pas prête à recevoir des formulaires ou une navigation.

| # | Gravité | Constat | Preuve | Traité par |
|---|---|---|---|---|
| 1 | Majeur | Le thème sombre est défini mais jamais activé | Mesuré | TASK-058 |
| 2 | Majeur | Bordures de champ et anneau de focus sous 3:1 | Mesuré | TASK-058 |
| 3 | Majeur | Aucune primitive interactive : `card.tsx` est la seule | Lu | TASK-059 |
| 4 | Majeur | `script-src` autorise `'unsafe-inline'` | Mesuré | TS-012 (E1), reporté |
| 5 | Majeur | Aucun écran de chargement, d'erreur ou 404 propre au projet | Mesuré | E8 / TS-062 |
| 6 | Moyen | Aucun test d'accessibilité, de thème ou de largeur d'écran | Lu | TASK-058, 059, 069 |
| 7 | Moyen | Pas de token de succès, d'alerte ou d'information ; couleurs en dur | Lu | TASK-058 |
| 8 | Moyen | Texte secondaire sur fond `muted` à 4,35:1 en clair | Mesuré | TASK-058 |
| 9 | Moyen | Texte blanc sur `destructive` à 2,89:1 en sombre | Mesuré | TASK-058 |
| 10 | Moyen | Titre de carte sans niveau de titre ; nom ARIA sur un `div` sans rôle | Mesuré | TASK-059 |
| 11 | Moyen | Aucun point de rupture : la page reste à 768 px sur grand écran | Mesuré | TASK-060 |
| 12 | Mineur | Date ISO brute et mot « Liveness » affichés au CEO | Lu | E8 / US-060 |
| 13 | Mineur | `/favicon.ico` répond 404 | Mesuré | TASK-060 |

Les constats 2, 8 et 9 sont **latents** : aucun champ, aucun élément focalisable et aucun bouton destructif n'existe aujourd'hui. Ils deviendront réels dès la première primitive.

## 2. Composants réutilisables

| Élément | État | Preuve |
|---|---|---|
| `Card` et ses 5 sous-parties | Réutilisable, sans état ni JavaScript client | `src/components/ui/card.tsx:5-69` |
| `Overview` | Composant de page, à faire évoluer sur place | `src/components/overview/overview.tsx:15` |
| `cn()` | Fusion de classes, `clsx` et `tailwind-merge` | `src/lib/utils.ts:4` |
| `getApiHealth()` | Client API unique, imposé par ESLint | `src/lib/api.ts:52`, `eslint.config.mjs:14-23` |
| Bouton, champ, dialogue, menu, onglets, tableau, badge, squelette, toast | Absents | Un seul fichier dans `src/components/ui/` |

Autres faits lus :

- shadcn/ui est configuré avec le style `new-york` et les icônes `lucide` (`components.json:3,20`), mais `lucide-react` n'est pas installé (`package.json:16-22`).
- Le voyant d'état est écrit dans la page (`overview.tsx:31-40`). Il servira aussi aux agents et aux tâches : c'est un bon premier composant `StatusBadge`.
- Aucun fichier ne contient `"use client"`. Les primitives interactives seront les premières.

## 3. Tokens

Les tokens suivent la convention shadcn/ui : des variables sémantiques dans `:root` et `.dark` (`src/app/globals.css:35-72`), exposées à Tailwind par `@theme inline` (`globals.css:7-33`). Cette base est bonne et se garde.

Manques :

- **États** : aucun token de succès, d'alerte ou d'information. La page utilise `bg-emerald-600` et `bg-red-600` (`overview.tsx:36`), alors que `--destructive` existe (`globals.css:49,68`). Le seul rouge et le seul vert ne changent donc pas avec le thème.
- **Texte sur `destructive`** : pas de `--destructive-foreground`.
- **Graphiques, barre latérale, superpositions** : aucun token. À ajouter quand un écran en a besoin, pas avant.
- **Mouvement** : aucune règle `prefers-reduced-motion`. Rien ne bouge aujourd'hui.

### Contrastes mesurés

Seuils : 4,5:1 pour le texte normal (WCAG 1.4.3), 3:1 pour les composants et le focus (WCAG 1.4.11). Les bordures sombres sont semi-transparentes : elles sont composées sur leur fond avant le calcul.

| Paire | Seuil | Clair | Sombre |
|---|---|---|---|
| `foreground` / `background` | 4,5 | 19,80 | 18,97 |
| `card-foreground` / `card` | 4,5 | 19,80 | 17,18 |
| `primary-foreground` / `primary` | 4,5 | 17,18 | 14,23 |
| `secondary-foreground` / `secondary` | 4,5 | 16,44 | 14,50 |
| `accent-foreground` / `accent` | 4,5 | 16,44 | 14,50 |
| `muted-foreground` / `background` | 4,5 | 4,74 | 7,66 |
| `muted-foreground` / `card` | 4,5 | 4,74 | 6,94 |
| `muted-foreground` / `muted` | 4,5 | **4,35 ✗** | 5,86 |
| `destructive` / `background` | 4,5 | 4,77 | 6,85 |
| `destructive` / `card` | 4,5 | 4,77 | 6,21 |
| blanc / `destructive` | 4,5 | 4,77 | **2,89 ✗** |
| `input` / `background` | 3 | **1,26 ✗** | **1,47 ✗** |
| `input` / `card` | 3 | **1,26 ✗** | **1,57 ✗** |
| `ring` / `background` | 3 | **2,58 ✗** | 4,18 |
| `ring` / `card` | 3 | **2,58 ✗** | 3,78 |
| `ring` à 50 % / `background` | 3 | **1,54 ✗** | **1,87 ✗** |
| `ring` à 50 % / `card` | 3 | **1,54 ✗** | **1,87 ✗** |
| `border` / `background` | sans objet | 1,26 | 1,25 |
| `border` / `card` | sans objet | 1,26 | 1,32 |
| voyant vert / `card` | 3 | 3,65 | 4,91 |
| voyant rouge / `card` | 3 | 4,77 | 3,76 |

Lecture :

- `ring` à 50 % est la couleur appliquée à tous les contours (`globals.css:76`). C'est elle que verra l'utilisateur au clavier.
- `border` sert à décorer les cartes. WCAG 1.4.11 ne vise que ce qui est nécessaire pour identifier un composant : ce n'est donc pas un échec. `input` en est un si la bordure est le seul repère du champ.
- Le voyant est doublé d'un texte (`overview.tsx:39`) : l'information ne repose pas sur la couleur seule.

## 4. Thèmes clair et sombre

- **Mesuré** : avec un système réglé sur sombre, la page reste blanche (`lab(100 0 0)`). En ajoutant la classe `dark` à la main sur `<html>`, le fond devient presque noir (`lab(2.75 0 0)`) et le rendu est correct.
- **Lu** : la variante `dark` dépend de la classe `.dark` (`globals.css:5,55`), et `<html>` n'a que `lang="fr"` (`src/app/layout.tsx:16`). Aucun code ne pose la classe.
- **Mesuré** : `color-scheme` vaut `normal`. Une fois le sombre activé, les barres de défilement et les champs natifs resteraient clairs.
- **Mesuré** : la page 404 de Next.js suit le système, elle. En réglage sombre, elle est noire alors que l'accueil est blanc.

US-072 demande des préférences persistées : il faut donc trois choix (clair, sombre, système) et un stockage.

## 5. Accessibilité (WCAG 2.2 AA)

**Mesuré avec axe-core 4.14.1** sur l'accueil, en clair, en sombre forcé et de 320 à 1920 px : 0 violation, 1 point à vérifier. Un outil automatique ne couvre qu'une partie de WCAG : ce résultat ne vaut pas conformité. Aucun lecteur d'écran n'a été testé.

| Point | Constat | Preuve |
|---|---|---|
| Langue de page (3.1.1) | Conforme | `layout.tsx:16` |
| Repère `main` et `h1` unique | Présents | `overview.tsx:19,21` |
| Nom sur un `div` sans rôle (4.1.2) | `aria-labelledby` posé sur une carte sans rôle. axe : `aria-prohibited-attr`, à vérifier | `overview.tsx:25`, `card.tsx:7` |
| Structure (1.3.1) | `CardTitle` est un `div` : la carte n'apparaît pas dans la liste des titres | `card.tsx:33` |
| Message d'état (4.1.3) | `role="status"` est rendu par le serveur et ne change jamais. Un changement ne sera annoncé que si la page se met à jour sans rechargement (TS-061) | `overview.tsx:31`, `page.tsx:8` |
| Focus visible (2.4.7, 1.4.11) | Aucun élément focalisable aujourd'hui. La couleur prévue est trop pâle | Mesuré ; `globals.css:76` |
| Contournement de blocs (2.4.1) | Sans objet sans navigation. Lien d'évitement à prévoir avec le shell | TASK-060 |
| Taille des cibles (2.5.8, 24 × 24 px) | Sans objet aujourd'hui, à imposer dans les primitives | TASK-059 |
| Page 404 | Texte anglais dans une page `lang="fr"` (3.1.2), sans repère `main` | Mesuré |

## 6. Bureau, tablette et mobile

| Largeur | Défilement horizontal | Largeur de `main` | Largeur de la carte |
|---|---|---|---|
| 1920 px | Non | 768 px | 704 px |
| 1280 px | Non | 768 px | 704 px |
| 768 px | Non | 768 px | 704 px |
| 375 px | Non | 375 px | 311 px |
| 320 px | Non | 320 px | 256 px |

- **Mesuré** : rien ne déborde, y compris à 320 px (WCAG 1.4.10).
- **Lu** : aucune classe `sm:`, `md:` ou `lg:` dans `src/`. La largeur est bornée par `max-w-3xl` (`overview.tsx:19`). Sur un écran de 1920 px, 60 % de la largeur reste vide.
- L'approche « bureau d'abord » n'est donc pas commencée. Elle relève du shell (TASK-060). Les primitives doivent seulement rester fluides.

## 7. États vide, chargement et erreur

| État | Constat | Preuve |
|---|---|---|
| Chargement | Pas de `loading.tsx`. Si l'API ne répond pas, l'écran reste sans réponse **3,0 s** (délai de `api.ts:43`), contre environ 0,02 s sinon | Mesuré |
| Erreur métier | Géré : « API injoignable » et motif lisible | `overview.tsx:41-45`, `api.ts:45-49` |
| Erreur inattendue | Pas de `error.tsx` ni de `global-error.tsx` : la page par défaut de Next.js s'affichera | Lu |
| Page introuvable | Pas de `not-found.tsx` : « This page could not be found. » | Mesuré |
| Vide | Aucune liste, donc aucun modèle d'état vide | Lu |
| Actualisation | L'état n'est lu qu'au chargement de la page | `page.tsx:5,8` |

## 8. CSP et en-têtes

La politique est déjà stricte sur `default-src`, `object-src`, `base-uri`, `form-action` et `frame-ancestors` (`next.config.ts:19-30`). Les en-têtes sont bien servis (mesuré).

- **`script-src 'self' 'unsafe-inline'`** (`next.config.ts:21`) : une injection de script dans la page serait exécutée. Le commentaire du fichier l'assume en attendant un nonce (`next.config.ts:17-18`).
- **Mesuré** : sans `'unsafe-inline'`, le navigateur refuse 3 scripts en ligne de Next.js. On ne peut donc pas simplement retirer le mot-clé.
- **`style-src 'unsafe-inline'`** (`next.config.ts:22`) : risque plus faible, mais il masque aussi les styles injectés par les bibliothèques d'interface.

La voie documentée est un nonce par requête, posé par `proxy.ts` ; Next.js l'ajoute seul à ses scripts ([guide CSP de Next.js](https://nextjs.org/docs/app/guides/content-security-policy)). Elle impose un rendu dynamique. Le coût est nul pour l'accueil, déjà en `force-dynamic` (`page.tsx:5`) ; seule `/_not-found` est statique aujourd'hui.

Conséquence pour TASK-058 : **ne pas ajouter de script en ligne pour le thème**. Il créerait un nouvel obstacle à la CSP à nonce.

## 9. Poids des bundles

Mesuré après `next build` (Next.js 16.5.3, Turbopack), sur les fichiers référencés par `/`.

| Fichiers | Brut | gzip -9 |
|---|---|---|
| 5 fichiers JS chargés par un navigateur récent | 458 867 o (448 Kio) | 136 273 o (133 Kio) |
| 1 fichier JS `noModule` (navigateurs anciens seulement) | 112 594 o | 39 392 o |
| 1 fichier CSS | 11 031 o | 3 155 o |

- Transfert réel dans un navigateur, cache vide : 141 097 o de JS, 3 948 o de CSS et 3 848 o de HTML, en-têtes compris.
- Le projet n'a aucun composant client : ce JavaScript vient de React et de Next.js. C'est un plancher.
- Aucune police, image ou ressource externe n'est chargée.
- Aucun budget de poids n'est fixé. TASK-070 doit en définir un.

## 10. Tests

| Niveau | Existant | Manque |
|---|---|---|
| Unitaire (Vitest, jsdom) | 12 tests : 2 sur l'écran, 10 sur le client API | Thème, contrastes, `Card`, clavier |
| E2E (Playwright, Chromium) | 2 tests (`apps/e2e/tests/`) | Thème, largeurs, 404, CSP, API en panne |
| Accessibilité | 6 règles `jsx-a11y` actives via `eslint-config-next` | axe en CI (TASK-069) |
| Régression visuelle et poids | Rien | À décider en TS-084 |

jsdom ne calcule ni mise en page ni couleurs réelles : les thèmes et le focus se vérifient dans Playwright.

## 11. Primitives : recommandation et choix du CEO

**Décision du CEO (2026-12-28) : Base UI.** La comparaison qui l'a motivée est conservée ci-dessous.

Versions, licences et React pris en charge : registre npm, lu le 2026-12-28. Poids et CSP : mesurés pour cet audit.

| Critère | Radix (`radix-ui`) | Base UI (`@base-ui/react`) | React Aria (`react-aria-components`) |
|---|---|---|---|
| Version | [1.10.1](https://registry.npmjs.org/radix-ui/latest), 2026-12-27 | [1.10.0](https://registry.npmjs.org/@base-ui%2Freact/latest), 2026-12-18 | [1.23.0](https://registry.npmjs.org/react-aria-components/latest), 2026-12-02 |
| Licence | MIT ✓ | MIT ✓ | Apache-2.0 ✓ |
| Coût | 0 € | 0 € | 0 € |
| React 19 | Oui | Oui | Oui |
| Poids, 7 composants (gzip) | **56 177 o** | 89 363 o | 70 273 o |
| Poids, dialogue seul (gzip) | **20 779 o** | 24 817 o | 28 895 o |
| Styles bloqués sous `style-src 'self'` | 4 | 1, puis **0** avec `disableStyleElements` | 1 |
| Clavier et retour du focus (dialogue, menu, liste) | Réussi | Réussi | Réussi |
| Accessibilité annoncée | [WAI-ARIA APG](https://www.radix-ui.com/primitives/docs/overview/accessibility) | [WAI-ARIA APG](https://base-ui.com/react/overview/accessibility) | [WAI-ARIA et APG](https://react-aria.adobe.com/quality), localisation intégrée |
| Place dans shadcn/ui | [Prise en charge](https://ui.shadcn.com/docs/changelog/2026-07-base-ui-default) | [Choix par défaut depuis juillet 2026](https://ui.shadcn.com/docs/changelog/2026-07-base-ui-default) | [Prise en charge depuis juillet 2026](https://ui.shadcn.com/docs/changelog/2026-07-react-aria) |

Les 7 composants sont : dialogue, menu, infobulle, liste de choix, onglets, case à cocher et interrupteur. React est exclu du poids. Les trois licences figurent dans `approved` de `.github/license-policy.toml`. Les licences de toutes leurs dépendances aussi (MIT, Apache-2.0 et 0BSD).

### Recommandation : Base UI, avec le code shadcn/ui versionné dans le dépôt

1. **CSP** : c'est la seule option qui n'a produit aucun style bloqué, grâce à un réglage documenté ([CSP Provider](https://base-ui.com/react/utils/csp-provider)). Radix et React Aria acceptent un nonce, mais ce chemin n'a pas été testé ici.
2. **Continuité** : shadcn/ui la propose par défaut et la conseille pour un nouveau projet. Le dépôt n'a que `card.tsx`, qui ne dépend d'aucune bibliothèque : partir de Base UI ne demande aucune migration.
3. **Accessibilité** : les trois options passent le même essai clavier. Ce critère ne les départage pas.

**Prix à payer** : Base UI est la plus lourde sur l'ensemble mesuré, avec environ 33 Ko gzip de plus que Radix. L'écart tombe à 4 Ko pour un dialogue seul. Pour un outil local, la CSP me paraît compter davantage.

**Quand choisir autrement** : Radix si le poids prime ; React Aria si l'application doit gérer des dates, plusieurs langues ou un usage tactile poussé.

Points à connaître avant de décider :

- `components.json` vise `new-york`, dont le code utilise Radix ([registre](https://ui.shadcn.com/r/styles/new-york/dialog.json)). shadcn/ui indique que `style` ne se change pas après l'initialisation ([documentation](https://ui.shadcn.com/docs/components-json)). Il faudra donc refaire ce fichier avec un style `base-*`.
- Les styles récents importent `cn` depuis un paquet npm nommé [`cn`](https://registry.npmjs.org/cn/latest) (MIT). Le dépôt a déjà `src/lib/utils.ts` : garder ce fichier évite une dépendance.
- Ajouts probables, soumis à l'accord du CEO : `@base-ui/react` et [`lucide-react`](https://registry.npmjs.org/lucide-react/latest) (ISC, approuvée).

## 12. Plan pour TASK-058 : tokens et thèmes

**Dépendance ajoutée : aucune.**

| Fichier | Changement |
|---|---|
| `src/app/globals.css` | Corriger les tokens, ajouter les états, `color-scheme` et la prise en compte du système |
| `src/app/layout.tsx` | Lire la préférence et poser la classe du thème côté serveur |
| `src/lib/theme.ts` (nouveau) | Type `light`, `dark` ou `system`, validation du cookie |
| `src/components/theme/theme-switcher.tsx` (nouveau) | Trois choix, avec des boutons radio natifs |
| `src/components/overview/overview.tsx` | Remplacer les deux couleurs en dur |
| Tests Vitest et `apps/e2e/tests/` | Voir ci-dessous |

Étapes :

1. **Corriger les contrastes.** Limites calculées en gris neutre : `muted-foreground` clair à 0,545 de clarté au plus ; `input` et `ring` clairs à 0,645 au plus ; `ring` sombre à 0,54 au moins ; `input` sombre à 0,505 au moins. Retirer l'opacité de 50 % sur `ring`.
2. **Ajouter** `success`, `warning`, `info` et `destructive-foreground`, chacun avec sa couleur de texte.
3. **Activer le sombre.** Stocker le choix dans un cookie non sensible, lu par `layout.tsx`. Sans choix, laisser CSS suivre `prefers-color-scheme`. Il n'y a alors ni script en ligne, ni éclair blanc au chargement.
4. **Adapter la variante `dark`** (`globals.css:5`) pour couvrir la classe et le réglage système.
5. **Brancher le sélecteur** sur la page actuelle. Il rejoindra le shell avec TASK-060.

Tests : contrastes de toutes les paires, lus dans `globals.css` ; validation du cookie, valeur inconnue comprise ; Playwright avec système clair, système sombre, choix forcé et rechargement.

Risques :

- Lire un cookie dans `layout.tsx` rend toutes les routes dynamiques. C'est acceptable pour un outil local, et déjà requis par une CSP à nonce.
- Des bordures de champ plus foncées changent l'aspect shadcn/ui. À valider sur capture par le CEO.
- `next-themes` ([0.4.6](https://registry.npmjs.org/next-themes/latest), MIT, 2025-03-11) ferait le même travail, mais il repose sur un script en ligne.

## 13. Plan pour TASK-059 : primitives accessibles

**Préalable** : Base UI est retenue (section 11) ; il reste à obtenir l'accord du CEO pour démarrer, ajouter les dépendances et modifier `pnpm-lock.yaml`.

| Fichier | Changement |
|---|---|
| `package.json`, `pnpm-lock.yaml` | Bibliothèque retenue et icônes, versions exactes |
| `components.json` | Style de la bibliothèque retenue |
| `src/components/ui/*.tsx` | Nouvelles primitives, une par fichier |
| `src/components/ui/card.tsx` | Titre avec niveau choisi, rôle `region` si la carte est nommée |
| `docs/licenses.md` | Nouvelles dépendances |

Étapes :

1. **Lot 1, sans bibliothèque** : bouton, champ, étiquette, badge d'état, squelette, alerte, état vide, tableau, et correction de `Card`.
2. **Lot 2, avec la bibliothèque** : dialogue, dialogue de confirmation, menu, liste de choix, onglets, infobulle, case à cocher, interrupteur.
3. **Relire** chaque fichier généré par shadcn/ui avant de le versionner.
4. **Mesurer** le poids de `/` avant et après chaque lot.

N'ajouter une primitive que si un écran prévu l'utilise.

Tests : pour chaque primitive, nom accessible, clavier, Échap et retour du focus ; en Playwright, focus visible dans les deux thèmes, cibles d'au moins 24 px et aucune erreur CSP en console. L'ajout d'axe (`@axe-core/playwright`, MPL-2.0, approuvée) relève de TASK-069 et demande l'accord du CEO.

Risques : poids en hausse, première apparition de composants client, et conflit sur le lockfile si un autre chantier le modifie en même temps.

## 14. Ce qui relève d'E8 plutôt que d'E34

Référence : « Frontière de responsabilité E8 / E34 » dans `docs/backlog.md`.

| Sujet | Propriétaire | Rôle d'E34 |
|---|---|---|
| Contenu de l'Overview, date et libellés lisibles | E8 / US-060 | Mise en forme (US-074) |
| Écrans de chargement, d'erreur, 404 et vide | E8 / TS-062 | Composants visuels (TASK-059) |
| Layout et navigation minimums | E8 / TS-062 | Évolution du même shell (TASK-060) |
| Client API généré | E8 / TS-060 | Aucun |
| Actualisation en direct | E8 / TS-061 | Annonce accessible du changement |
| Pages Agents, Tâches et Audit Logs | E8 / US-061 à US-064 | Qualité d'usage (US-075 à US-077) |

La CSP à nonce n'appartient ni à E8 ni à E34 : « CSP stricte » figure dans TS-012 (E1, P1.5).

## 15. Décisions et points à trancher

**Décisions du CEO (2026-12-28)**

1. Bibliothèque de primitives : Base UI.
2. CSP à nonce : pas avancée, elle reste dans TS-012 (E1). Risque connu : d'ici là, `'unsafe-inline'` reste actif, alors que de futurs écrans afficheront du texte produit par des agents, qui n'est pas fiable. Ce texte doit donc toujours passer par l'échappement de React, sans HTML brut.

**À trancher par le PO**

1. « Thème » figure à la fois dans TS-062 (E8) et dans US-072 / TS-078 (E34). Proposition : le retirer de TS-062.
2. US-072 à US-077 et TS-078 à TS-084 n'ont pas de critères d'acceptation dans le miroir, alors que la DoR les demande.
3. Aucun budget de poids ni de performance n'est fixé pour TASK-070.

## Annexe : méthode de mesure

Les scripts étaient temporaires et ne sont pas versionnés. Chaque mesure se refait ainsi.

- **Contrastes** : lire les tokens de `globals.css`, convertir oklch en sRGB (matrices d'OKLab, valeurs bornées puis arrondies sur 8 bits), composer l'alpha sur le fond, puis appliquer la formule de [WCAG 2.2](https://www.w3.org/TR/WCAG22/#dfn-contrast-ratio). Témoin : noir sur blanc donne 21,00.
- **Poids** : `make build`, relever les fichiers `/_next/static/` cités dans le HTML de `/`, puis `stat -c%s` et `gzip -9c FICHIER | wc -c`.
- **Serveur** : copier `.next/static` dans `.next/standalone/apps/dashboard/.next/`, puis lancer `node .next/standalone/apps/dashboard/server.js` avec `HOSTNAME=127.0.0.1`. L'API était un serveur factice local dans trois états : répond 200, ne répond jamais, port fermé. Le vrai backend n'a pas été utilisé.
- **Temps de réponse** : `curl -s -o /dev/null -w '%{time_starttransfer}' http://127.0.0.1:PORT/`, trois fois par état.
- **Navigateur** : Playwright piloté sur Brave (Chromium 159), profil neuf, avec `colorScheme` et `viewport` variables. axe-core exécuté avec les règles WCAG 2.0 à 2.2 A et AA et les bonnes pratiques. Firefox et Safari n'ont pas été testés.
- **CSP** : même page servie sans `'unsafe-inline'` dans `script-src`, puis compte des refus en console.
- **Primitives** : installation hors du dépôt, puis `esbuild --bundle --minify --format=esm` avec `NODE_ENV=production` et React externe. Pour la CSP, une page par bibliothèque avec `style-src 'self'` : ouvrir au clavier un dialogue, un menu et une liste, fermer avec Échap, compter les refus et vérifier le retour du focus. Le rendu serveur de ces bibliothèques n'a pas été testé.
