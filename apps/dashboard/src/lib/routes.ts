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
  { href: "/agents", label: "Agents" },
] as const satisfies readonly NavigationRoute[];

/** Vrai sur la page de la route et sur celles placées dessous ; « / » ne vaut que pour elle-même. */
export function isActiveRoute(href: string, pathname: string): boolean {
  return pathname === href || (href !== "/" && pathname.startsWith(`${href}/`));
}
