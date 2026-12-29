type NavigationRoute = {
  href: `/${string}`;
  label: string;
};

/**
 * Source unique des destinations du menu. Une route n'y entre qu'avec sa page : le test voisin
 * refuse toute entrée sans `page.tsx`, donc tout lien mort.
 */
export const NAVIGATION_ROUTES = [
  { href: "/", label: "Vue d'ensemble" },
] as const satisfies readonly NavigationRoute[];
