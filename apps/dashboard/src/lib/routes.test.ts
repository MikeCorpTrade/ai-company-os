import { existsSync } from "node:fs";
import { join } from "node:path";

import { expect, it } from "vitest";

import { NAVIGATION_ROUTES } from "./routes";

it.each(NAVIGATION_ROUTES)("$href mène à une page livrée", ({ href }) => {
  const page = join(import.meta.dirname, "../app", href, "page.tsx");
  expect(existsSync(page), page).toBe(true);
});

it("chaque destination n'apparaît qu'une fois", () => {
  const hrefs = NAVIGATION_ROUTES.map(({ href }) => href);
  expect(new Set(hrefs).size).toBe(hrefs.length);
});
