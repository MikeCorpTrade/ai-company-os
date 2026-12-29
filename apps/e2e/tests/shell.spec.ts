/**
 * Shell et navigation (TASK-060). Seules les routes livrées sont testées, plus la page 404.
 * Next.js recharge toujours le document en quittant une 404 : la persistance du shell se vérifie
 * donc entre deux pages livrées.
 */
import { expect, test, type Page } from "@playwright/test";

const menu = (page: Page) =>
  page.getByRole("navigation", { name: "Navigation principale" });
const activeLink = (page: Page) => menu(page).locator('a[aria-current="page"]');
const pageTitle = (page: Page) => page.getByRole("heading", { level: 1 });

// Ni refus CSP ni erreur JavaScript, divergence d'hydratation comprise.
let problems: string[];
test.beforeEach(({ page }) => {
  problems = [];
  page.on("pageerror", (error) => problems.push(error.message));
  page.on("console", (message) => {
    if (/content security policy|hydrat/i.test(message.text())) {
      problems.push(message.text());
    }
  });
});
test.afterEach(() => {
  expect(problems).toEqual([]);
});

test("chaque lien du menu mène à une page servie, indiquée comme active", async ({
  page,
}) => {
  await page.goto("/");
  const links = await menu(page).getByRole("link").all();
  const hrefs = await Promise.all(links.map((l) => l.getAttribute("href")));
  expect(hrefs).toContain("/");

  for (const href of hrefs) {
    const response = await page.goto(href!);
    expect(response?.status(), href!).toBe(200);
    await expect(activeLink(page)).toHaveCount(1);
    await expect(activeLink(page)).toHaveAttribute("href", href!);
  }
});

test("au clavier : lien d'évitement, menu, thème, dans cet ordre", async ({
  page,
}) => {
  await page.goto("/");
  const skipLink = page.getByRole("link", { name: "Aller au contenu" });

  await page.keyboard.press("Tab");
  await expect(skipLink).toBeFocused();
  await expect(skipLink).toBeInViewport({ ratio: 1 });
  expect((await skipLink.boundingBox())?.height).toBeGreaterThanOrEqual(24);

  for (const link of await menu(page).getByRole("link").all()) {
    await page.keyboard.press("Tab");
    await expect(link).toBeFocused();
    await expect(link).toHaveCSS("outline-style", "solid");
    await expect(link).toHaveCSS("outline-width", "2px");
  }
  await page.keyboard.press("Tab");
  await expect(page.getByRole("radio", { name: "Système" })).toBeFocused();
});

test("le lien d'évitement déplace le focus dans le contenu", async ({
  page,
}) => {
  await page.goto("/");

  await page.keyboard.press("Tab");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("main")).toBeFocused();
});

test("la 404 garde le shell, sans route active", async ({ page }) => {
  const response = await page.goto("/absent");

  expect(response?.status()).toBe(404);
  await expect(page).toHaveTitle(/Page introuvable/);
  await expect(pageTitle(page)).toHaveText("Page introuvable");
  await expect(menu(page).getByRole("link")).not.toHaveCount(0);
  await expect(activeLink(page)).toHaveCount(0);
});

test("le retour depuis la 404, au clavier, garde le thème choisi", async ({
  page,
}) => {
  await page.goto("/absent");
  await page.getByRole("radio", { name: "Sombre" }).check();

  await page
    .getByRole("main")
    .getByRole("link", { name: "Revenir à la vue d'ensemble" })
    .press("Enter");

  await expect(page).toHaveURL("/");
  await expect(pageTitle(page)).toHaveText("Vue d'ensemble");
  await expect(activeLink(page)).toHaveAttribute("href", "/");
  await expect(page.getByRole("radio", { name: "Sombre" })).toBeChecked();
  await expect(page.locator("html")).toHaveClass("dark");
});

test("le shell reste en place entre deux pages livrées", async ({ page }) => {
  await page.goto("/");
  // Choisir un thème prouve aussi que le JavaScript est chargé : le lien est alors intercepté.
  await page.getByRole("radio", { name: "Sombre" }).check();
  await expect(page.locator("html")).toHaveClass("dark");
  await page
    .getByRole("banner")
    .evaluate((header) => header.setAttribute("data-marque", "posée"));

  for (const [label, path] of [
    ["Agents", "/agents"],
    ["Vue d'ensemble", "/"],
  ] as const) {
    await menu(page).getByRole("link", { name: label }).press("Enter");
    await expect(page).toHaveURL(path);
    await expect(pageTitle(page)).toHaveText(label);
    await expect(activeLink(page)).toHaveText(label);
    await expect(page.getByRole("banner")).toHaveAttribute(
      "data-marque",
      "posée",
    );
  }
});

test("un lien du menu renouvelle la page sans recharger le shell", async ({
  page,
}) => {
  await page.goto("/");
  // Choisir un thème prouve aussi que le JavaScript est chargé : le lien est alors intercepté.
  await page.getByRole("radio", { name: "Sombre" }).check();
  await expect(page.locator("html")).toHaveClass("dark");
  const checkedAt = page.getByRole("main").locator("time");
  const before = await checkedAt.getAttribute("datetime");
  // Une marque posée sur le DOM ne survit ni à un rechargement ni à un nouveau montage du shell.
  await page
    .getByRole("banner")
    .evaluate((header) => header.setAttribute("data-marque", "posée"));

  await activeLink(page).press("Enter");

  await expect(checkedAt).not.toHaveAttribute("datetime", before!);
  await expect(page.getByRole("banner")).toHaveAttribute(
    "data-marque",
    "posée",
  );
  await expect(page.getByRole("radio", { name: "Sombre" })).toBeChecked();
});

for (const { name, width, height, sidebar } of [
  { name: "bureau", width: 1280, height: 800, sidebar: true },
  { name: "tablette", width: 768, height: 1024, sidebar: false },
  { name: "mobile", width: 320, height: 640, sidebar: false },
]) {
  test(`${name} : menu ${sidebar ? "à gauche" : "au-dessus"} du contenu, sans débordement`, async ({
    page,
  }) => {
    await page.setViewportSize({ width, height });

    for (const path of ["/", "/agents", "/absent"]) {
      await page.goto(path);
      await expect(pageTitle(page)).toBeVisible();
      await expect(menu(page).getByRole("link").first()).toBeInViewport();

      const header = (await page.getByRole("banner").boundingBox())!;
      const main = (await page.getByRole("main").boundingBox())!;
      if (sidebar) {
        expect(main.x).toBeGreaterThanOrEqual(header.x + header.width);
      } else {
        expect(main.y).toBeGreaterThanOrEqual(header.y + header.height);
      }
      const overflow = await page.evaluate(
        () =>
          document.documentElement.scrollWidth -
          document.documentElement.clientWidth,
      );
      expect(overflow).toBeLessThanOrEqual(0);
    }
  });
}

test.describe("sans JavaScript", () => {
  test.use({ javaScriptEnabled: false });

  test("le menu et la route active sont déjà dans le HTML servi", async ({
    page,
  }) => {
    await page.goto("/");

    await expect(activeLink(page)).toBeVisible();
  });
});
