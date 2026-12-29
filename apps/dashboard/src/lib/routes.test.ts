import { globSync } from "node:fs";
import { dirname, join } from "node:path";

import { expect, it } from "vitest";

import { isActiveRoute, NAVIGATION_ROUTES } from "./routes";

// Adresses des `page.tsx` ; un groupe de routes « (nom) » n'apparaît pas dans l'adresse.
const deliveredRoutes = globSync("**/page.tsx", {
  cwd: join(import.meta.dirname, "../app"),
}).map((page) => {
  const segments = dirname(page).split("/");
  return `/${segments.filter((name) => !/^(\.|\(.+\))$/.test(name)).join("/")}`;
});

it.each(NAVIGATION_ROUTES)("$href mène à une page livrée", ({ href }) => {
  expect(deliveredRoutes).toContain(href);
});

it("chaque destination n'apparaît qu'une fois", () => {
  const hrefs = NAVIGATION_ROUTES.map(({ href }) => href);
  expect(new Set(hrefs).size).toBe(hrefs.length);
});

it.each([
  ["/", "/", true],
  ["/", "/agents", false],
  ["/agents", "/agents", true],
  ["/agents", "/agents/xyz", true],
  ["/agents", "/agents-archives", false],
  ["/agents", "/", false],
])("route %s, page %s : active = %s", (href, pathname, active) => {
  expect(isActiveRoute(href, pathname)).toBe(active);
});
