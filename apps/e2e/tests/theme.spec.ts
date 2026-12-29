/**
 * Thèmes clair, sombre et système (TASK-058). Le thème doit être correct dès le HTML servi :
 * le cookie est lu par le serveur et le CSS suit `prefers-color-scheme` sans choix enregistré.
 */
import { expect, test, type Page } from "@playwright/test";

const COOKIE = "aicos-theme";
const dashboardUrl = process.env.E2E_DASHBOARD_URL ?? "http://127.0.0.1:3000";

/** Clarté du fond réellement calculé, de 0 (noir) à 255 (blanc). */
async function backgroundLightness(page: Page): Promise<number> {
  return page.evaluate(() => {
    const context = document.createElement("canvas").getContext("2d")!;
    context.fillStyle = getComputedStyle(document.body).backgroundColor;
    context.fillRect(0, 0, 1, 1);
    return context.getImageData(0, 0, 1, 1).data[0]!;
  });
}

async function expectTheme(page: Page, theme: "light" | "dark") {
  if (theme === "dark") {
    expect(await backgroundLightness(page)).toBeLessThan(40);
  } else {
    expect(await backgroundLightness(page)).toBeGreaterThan(240);
  }
}

const themeRadio = (page: Page, name: string) =>
  page.getByRole("group", { name: "Thème" }).getByRole("radio", { name });

// Aucune page de ce fichier ne doit provoquer de refus CSP ni d'erreur JavaScript
// (une divergence d'hydratation en est une).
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

for (const scheme of ["light", "dark"] as const) {
  test.describe(`système ${scheme}`, () => {
    test.use({ colorScheme: scheme });

    test("sans choix, la page suit le système", async ({ page }) => {
      await page.goto("/");

      await expect(themeRadio(page, "Système")).toBeChecked();
      await expectTheme(page, scheme);

      // Le réglage du système change pendant la visite.
      const other = scheme === "light" ? "dark" : "light";
      await page.emulateMedia({ colorScheme: other });
      await expectTheme(page, other);
    });

    test("le choix forcé l'emporte et reste après rechargement", async ({
      page,
      context,
    }) => {
      const forced = scheme === "light" ? "dark" : "light";
      const label = forced === "dark" ? "Sombre" : "Clair";
      await page.goto("/");

      await themeRadio(page, label).check();
      await expectTheme(page, forced);

      const cookie = (await context.cookies()).find((c) => c.name === COOKIE);
      expect(cookie).toMatchObject({
        value: forced,
        path: "/",
        sameSite: "Lax",
      });

      await page.reload();
      await expect(themeRadio(page, label)).toBeChecked();
      await expectTheme(page, forced);

      await themeRadio(page, "Système").check();
      await expectTheme(page, scheme);
      await page.reload();
      await expect(themeRadio(page, "Système")).toBeChecked();
      await expectTheme(page, scheme);
    });

    test("au clavier, le focus est visible et les flèches changent le thème", async ({
      page,
    }) => {
      await page.goto("/");

      // Le sélecteur suit le dernier lien du menu (ordre complet : shell.spec.ts).
      await page.getByRole("navigation").getByRole("link").last().focus();
      await page.keyboard.press("Tab");
      await expect(themeRadio(page, "Système")).toBeFocused();
      const label = page.locator("label").filter({ hasText: "Système" });
      await expect(label).toHaveCSS("outline-style", "solid");
      await expect(label).toHaveCSS("outline-width", "2px");

      await page.keyboard.press("ArrowLeft");
      await expect(themeRadio(page, "Sombre")).toBeFocused();
      await expect(themeRadio(page, "Sombre")).toBeChecked();
      await expectTheme(page, "dark");
    });
  });
}

test.describe("absence de flash", () => {
  for (const theme of ["light", "dark"] as const) {
    test(`le HTML servi porte déjà le thème ${theme}`, async ({ request }) => {
      const response = await request.get("/", {
        headers: { cookie: `${COOKIE}=${theme}` },
      });
      const html = await response.text();

      expect(html).toMatch(new RegExp(`<html[^>]* class="${theme}"`));
      expect(html).toContain(`<meta name="color-scheme" content="${theme}"/>`);
    });
  }

  test("sans choix ou avec un cookie inconnu, aucune classe n'est servie", async ({
    request,
  }) => {
    for (const cookie of ["", `${COOKIE}=bleu`]) {
      const response = await request.get("/", { headers: { cookie } });
      const html = await response.text();

      expect(html).toContain('<html lang="fr">');
      expect(html).toContain(
        '<meta name="color-scheme" content="light dark"/>',
      );
    }
  });

  test.describe("sans JavaScript", () => {
    test.use({ javaScriptEnabled: false, colorScheme: "light" });

    test("le sombre forcé s'affiche par le seul CSS", async ({
      page,
      context,
    }) => {
      await context.addCookies([
        { name: COOKIE, value: "dark", url: dashboardUrl },
      ]);
      await page.goto("/");

      await expectTheme(page, "dark");
      await expect(themeRadio(page, "Sombre")).toBeChecked();
    });
  });
});

test("un choix fait avant le chargement du JavaScript est appliqué", async ({
  page,
}) => {
  let releaseScripts = () => {};
  const scriptsReleased = new Promise<void>((resolve) => {
    releaseScripts = resolve;
  });
  await page.route("**/*.js", async (route) => {
    await scriptsReleased;
    await route.continue();
  });
  await page.goto("/", { waitUntil: "commit" });

  await themeRadio(page, "Sombre").check();
  releaseScripts();

  await expect(page.locator("html")).toHaveClass("dark");
  await expect(themeRadio(page, "Sombre")).toBeChecked();
});

test("les cibles font au moins 24 px et rien ne déborde à 320 px", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 640 });
  await page.goto("/");

  const labels = page.getByRole("group", { name: "Thème" }).locator("label");
  await expect(labels).toHaveCount(3);
  for (const label of await labels.all()) {
    const box = await label.boundingBox();
    expect(box?.width).toBeGreaterThanOrEqual(24);
    expect(box?.height).toBeGreaterThanOrEqual(24);
  }
  const overflow = await page.evaluate(
    () =>
      document.documentElement.scrollWidth -
      document.documentElement.clientWidth,
  );
  expect(overflow).toBeLessThanOrEqual(0);
});

test("prefers-reduced-motion neutralise les transitions", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");

  const duration = await page.evaluate(() => {
    document.body.style.transition = "opacity 2s";
    return getComputedStyle(document.body).transitionDuration;
  });
  expect(Number.parseFloat(duration)).toBeLessThan(0.001);
});
