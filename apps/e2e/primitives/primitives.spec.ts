/**
 * Ce que jsdom ne prouve pas : focus réel, clavier, clic extérieur, largeurs, couleurs et CSP.
 * Chaque test tourne en clair et en sombre, avec une CSP `style-src 'self'`.
 */
import { expect, test, type Locator, type Page } from "@playwright/test";

// Refus CSP, erreurs JavaScript et balises <style> ajoutées, même un instant.
let problems: string[];

test.beforeEach(async ({ page }) => {
  problems = [];
  page.on("pageerror", (error) => problems.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error" || message.type() === "warning") {
      problems.push(message.text());
    }
  });
  await page.exposeFunction("reportStyle", (css: string) =>
    problems.push(`<style> injecté : ${css}`),
  );
  await page.addInitScript(() => {
    new MutationObserver((records) => {
      for (const node of records.flatMap((r) => [...r.addedNodes])) {
        if (node instanceof Element) {
          const styles = node.matches("style")
            ? [node]
            : [...node.querySelectorAll("style")];
          for (const style of styles) {
            (
              window as unknown as { reportStyle(css: string): void }
            ).reportStyle(style.textContent);
          }
        }
      }
    }).observe(document, { childList: true, subtree: true });
  });
});

async function open(page: Page, path = "/") {
  await page.goto(path);
  await page.locator("html[data-ready]").waitFor();
}

const actions = (page: Page) =>
  page.getByRole("button", { name: "Actions sur l'agent d'essai" });

async function expectInViewport(page: Page, locator: Locator) {
  const viewport = page.viewportSize()!;
  await expect
    .poll(async () => {
      const box = (await locator.boundingBox())!;
      return (
        box.x >= 0 &&
        box.y >= 0 &&
        box.x + box.width <= viewport.width &&
        box.y + box.height <= viewport.height
      );
    })
    .toBe(true);
}

async function expectTargetSize(locator: Locator) {
  // Taille de mise en page : l'animation d'ouverture n'y change rien.
  const { width, height } = await locator.evaluate((element: HTMLElement) => ({
    width: element.offsetWidth,
    height: element.offsetHeight,
  }));
  expect(width).toBeGreaterThanOrEqual(24);
  expect(height).toBeGreaterThanOrEqual(24);
}

/** L'élément focalisé a un contour de 2 px, de la couleur du token `ring`. */
async function expectVisibleFocus(page: Page) {
  const focus = await page.evaluate(() => {
    const probe = document.createElement("i");
    probe.className = "outline-ring";
    probe.style.outlineColor = "var(--ring)";
    document.body.append(probe);
    const ring = getComputedStyle(probe).outlineColor;
    probe.remove();
    const element = document.activeElement!;
    const style = getComputedStyle(element);
    return {
      element: element.outerHTML.slice(0, 120),
      ok:
        style.outlineStyle === "solid" &&
        style.outlineWidth === "2px" &&
        style.outlineColor === ring,
    };
  });
  expect(focus).toEqual({ element: focus.element, ok: true });
}

test.describe("sous une CSP sans 'unsafe-inline'", () => {
  test.afterEach(() => {
    expect(problems).toEqual([]);
  });

  test("dialogue : focus piégé, Échap, clic extérieur et retour du focus", async ({
    page,
  }) => {
    await open(page);
    const trigger = page.getByRole("button", { name: "Créer une tâche" });
    const dialog = page.getByRole("dialog", { name: "Créer une tâche" });

    await trigger.focus();
    await page.keyboard.press("Enter");
    await expect(dialog).toHaveAccessibleDescription(
      "La tâche sera ajoutée à la liste.",
    );
    const first = dialog.getByRole("textbox", { name: /Titre/ });
    await expect(first).toBeFocused();
    await expectVisibleFocus(page);

    const order = [
      dialog.getByRole("combobox", { name: "Priorité" }),
      dialog.getByRole("textbox", { name: "Description" }),
      dialog.getByRole("button", { name: "Annuler" }),
      dialog.getByRole("button", { name: "Créer" }),
      dialog.getByRole("button", { name: "Fermer" }),
      first,
    ];
    for (const control of order) {
      await page.keyboard.press("Tab");
      await expect(control).toBeFocused();
    }
    await page.keyboard.press("Shift+Tab");
    await expect(dialog.getByRole("button", { name: "Fermer" })).toBeFocused();

    await page.keyboard.press("Escape");
    await expect(dialog).toBeHidden();
    await expect(trigger).toBeFocused();

    await trigger.click();
    await expect(dialog).toBeVisible();
    await page.mouse.click(5, 5);
    await expect(dialog).toBeHidden();
    await expect(trigger).toBeFocused();

    await trigger.click();
    await dialog.getByRole("button", { name: "Annuler" }).click();
    await expect(dialog).toBeHidden();
  });

  test("dialogue : Échap ferme d'abord la liste ouverte dedans", async ({
    page,
  }) => {
    await open(page);
    await page.getByRole("button", { name: "Créer une tâche" }).click();
    const dialog = page.getByRole("dialog", { name: "Créer une tâche" });
    await dialog.getByRole("combobox", { name: "Priorité" }).click();
    await expect(page.getByRole("listbox")).toBeVisible();

    await page.keyboard.press("Escape");
    await expect(page.getByRole("listbox")).toBeHidden();
    await expect(dialog).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(dialog).toBeHidden();
  });

  test("menu : flèches, première lettre, Échap et clic extérieur", async ({
    page,
  }) => {
    await open(page);
    const menu = page.getByRole("menu");
    const item = (name: string) => page.getByRole("menuitem", { name });

    await actions(page).focus();
    await page.keyboard.press("Enter");
    await expect(item("Voir le profil")).toBeFocused();
    await page.keyboard.press("ArrowDown");
    await expect(item("Modifier")).toBeFocused();
    await expectVisibleFocus(page);
    await page.keyboard.press("s");
    await expect(item("Supprimer…")).toBeFocused();
    await page.keyboard.press("ArrowDown");
    await expect(item("Voir le profil")).toBeFocused();
    for (const entry of await page.getByRole("menuitem").all()) {
      await expectTargetSize(entry);
    }

    await page.keyboard.press("Escape");
    await expect(menu).toBeHidden();
    await expect(actions(page)).toBeFocused();

    await page.keyboard.press("Enter");
    await expect(item("Voir le profil")).toBeFocused();
    await page.keyboard.press("ArrowDown");
    await expect(item("Modifier")).toBeFocused();
    await page.keyboard.press("Enter");
    await expect(page.getByText("Dernière action : modifier")).toBeVisible();
    await expect(menu).toBeHidden();

    await actions(page).click();
    await expect(menu).toBeVisible();
    await page.mouse.click(5, 5);
    await expect(menu).toBeHidden();
  });

  test("confirmation ouverte par le menu : prudente, puis bloquée pendant l'action", async ({
    page,
  }) => {
    await open(page);
    const dialog = page.getByRole("alertdialog", {
      name: "Supprimer l'agent d'essai ?",
    });
    const cancel = dialog.getByRole("button", { name: "Annuler" });
    const confirm = dialog.getByRole("button", { name: "Supprimer l'agent" });

    await actions(page).focus();
    await page.keyboard.press("Enter");
    await page.getByRole("menuitem", { name: "Supprimer…" }).press("Enter");
    await expect(cancel).toBeFocused();
    await expectVisibleFocus(page);

    await page.mouse.click(5, 5);
    await expect(dialog).toBeVisible();

    await confirm.focus();
    await page.keyboard.press("Enter");
    await expect(confirm).toHaveAttribute("aria-busy", "true");
    await expect(confirm).toBeFocused();
    await page.keyboard.press("Escape");
    await expect(dialog).toBeVisible();
    await expect(dialog.getByRole("alert")).toContainText(
      "La suppression a échoué.",
    );
    await expect(confirm).toBeFocused();

    await page.keyboard.press("Escape");
    await expect(dialog).toBeHidden();
    await expect(actions(page)).toBeFocused();
  });

  test("liste de choix : clavier, étiquette, option indisponible et valeur envoyée", async ({
    page,
  }) => {
    await open(page);
    const select = page.getByRole("combobox", { name: "Niveau" });
    const option = (name: string) => page.getByRole("option", { name });

    await select.focus();
    await expectVisibleFocus(page);
    await page.keyboard.press("Enter");
    await expect(option("Direction")).toBeFocused();
    await page.keyboard.press("ArrowDown");
    await expect(option("Responsable")).toBeFocused();
    await expectVisibleFocus(page);
    await expect(option("Niveau indisponible")).toHaveAttribute(
      "aria-disabled",
      "true",
    );
    await expectTargetSize(option("Responsable"));
    await page.keyboard.press("Enter");
    await expect(page.getByRole("listbox")).toBeHidden();
    await expect(select).toBeFocused();
    await expect(select).toHaveText("Responsable");
    await expect(page.locator('input[name="niveau"]')).toHaveValue("lead");

    await page.keyboard.press("Enter");
    await expect(option("Responsable")).toHaveAttribute(
      "aria-selected",
      "true",
    );
    await page.keyboard.press("Escape");
    await expect(select).toHaveText("Responsable");

    await select.click();
    await expect(page.getByRole("listbox")).toBeVisible();
    await page.mouse.click(5, 5);
    await expect(page.getByRole("listbox")).toBeHidden();
  });

  test("onglets : flèches, Début, Fin, puis Entrée pour afficher", async ({
    page,
  }) => {
    await open(page);
    const tab = (name: string) => page.getByRole("tab", { name });

    await tab("Profil").focus();
    await page.keyboard.press("ArrowRight");
    await expect(tab("Instructions")).toBeFocused();
    await expectVisibleFocus(page);
    await expect(tab("Profil")).toHaveAttribute("aria-selected", "true");
    await page.keyboard.press("Enter");
    await expect(
      page.getByRole("tabpanel", { name: "Instructions" }),
    ).toHaveText("Contenu des instructions");
    await page.keyboard.press("End");
    await expect(tab("Historique")).toBeFocused();
    await page.keyboard.press("Home");
    await expect(tab("Profil")).toBeFocused();
    await page.keyboard.press("Tab");
    // Nommé : le panneau quitté, inerte, reste dans la page jusqu'à la fin de sa transition.
    await expect(
      page.getByRole("tabpanel", { name: "Instructions" }),
    ).toBeFocused();
    await expectVisibleFocus(page);
  });

  test("infobulle : au focus et au survol, fermée par Échap", async ({
    page,
  }) => {
    await open(page);
    const tooltip = page.locator('[data-slot="tooltip"]');

    // Un focus au clavier, comme un vrai parcours avec Tab.
    await page.keyboard.press("Tab");
    await page.keyboard.press("Tab");
    await expect(actions(page)).toBeFocused();
    await expect(tooltip).toHaveText("Actions sur l'agent d'essai");
    await page.keyboard.press("Escape");
    await expect(tooltip).toBeHidden();
    await expect(actions(page)).toBeFocused();

    await page.mouse.move(5, 5);
    await actions(page).hover();
    await expect(tooltip).toBeVisible();
    // Le pointeur peut passer sur l'infobulle sans la fermer (WCAG 1.4.13).
    await tooltip.hover();
    await expect(tooltip).toBeVisible();
    await page.mouse.move(5, 5);
    await expect(tooltip).toBeHidden();
  });

  test("case et interrupteur : Espace et clic sur l'étiquette", async ({
    page,
  }) => {
    await open(page);
    for (const [role, name] of [
      ["checkbox", "Afficher les agents supprimés"],
      ["switch", "Agent actif"],
    ] as const) {
      const control = page.getByRole(role, { name });
      await expect(control).not.toBeChecked();
      await control.focus();
      await page.keyboard.press("Space");
      await expect(control).toBeChecked();
      await expectVisibleFocus(page);
      await page.getByText(name, { exact: true }).click();
      await expect(control).not.toBeChecked();
    }
    await page.getByText("Case indisponible").click({ force: true });
    await expect(
      page.getByRole("checkbox", { name: "Case indisponible" }),
    ).not.toBeChecked();
  });

  test("bouton en cours : garde le focus, ignore clic et clavier", async ({
    page,
  }) => {
    await open(page);
    const loading = page.getByRole("button", { name: "Enregistrement" });

    await loading.focus();
    await page.keyboard.press("Enter");
    await loading.click({ force: true });
    await expect(loading).toBeFocused();
    await expect(page.getByText("Clics : 0")).toBeVisible();
    await page.getByRole("button", { name: "Principal" }).click();
    await expect(page.getByText("Clics : 1")).toBeVisible();
  });

  test("au clavier, chaque arrêt a un focus visible", async ({ page }) => {
    await open(page);
    const stops = new Set<string>();
    for (let i = 0; i < 60; i++) {
      await page.keyboard.press("Tab");
      const stop = await page.evaluate(() =>
        document.activeElement === document.body
          ? null
          : document.activeElement!.outerHTML,
      );
      if (stop === null) break;
      await expectVisibleFocus(page);
      stops.add(stop);
    }
    expect(stops.size).toBeGreaterThan(20);
  });

  test("les cibles font au moins 24 px", async ({ page }) => {
    await open(page);
    const targets = page.locator(
      'main :is(button, a, input:not([aria-hidden]), textarea, [role="tab"], [data-slot="checkbox"], [data-slot="switch"])',
    );
    expect(await targets.count()).toBeGreaterThan(20);
    for (const target of await targets.all()) {
      await expectTargetSize(target);
    }
  });

  test("à 320 px, rien ne déborde et les surfaces restent dans l'écran", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 320, height: 480 });
    await open(page);
    const overflow = () =>
      page.evaluate(
        () =>
          document.documentElement.scrollWidth -
          document.documentElement.clientWidth,
      );
    expect(await overflow()).toBeLessThanOrEqual(0);

    // Le tableau défile dans son cadre, au clavier.
    const table = page.getByRole("region", { name: "Agents d'essai" });
    await table.focus();
    await page.keyboard.press("ArrowRight");
    await expect
      .poll(() => table.evaluate((element) => element.scrollLeft))
      .toBeGreaterThan(0);

    await actions(page).click();
    await expectInViewport(page, page.getByRole("menu"));
    await page.getByRole("menuitem", { name: "Supprimer…" }).click();
    await expectInViewport(page, page.getByRole("alertdialog"));
    await page.keyboard.press("Escape");
    await expect(page.getByRole("alertdialog")).toBeHidden();

    await page.getByRole("combobox", { name: "Niveau" }).click();
    await expectInViewport(page, page.getByRole("listbox"));
    await page.keyboard.press("Escape");

    await page.getByRole("button", { name: "Créer une tâche" }).click();
    const dialog = page.getByRole("dialog");
    await expectInViewport(page, dialog);
    await expectInViewport(page, dialog.getByRole("button", { name: "Créer" }));
    expect(await overflow()).toBeLessThanOrEqual(0);
  });

  test("mouvement réduit : ni transition ni rotation", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await open(page);
    await page.getByRole("button", { name: "Créer une tâche" }).click();

    const durations = await page.evaluate(() =>
      [
        document.querySelector('[data-slot="dialog"]')!,
        document.querySelector(".animate-spin")!,
        document.querySelector('[data-slot="skeleton"]')!,
      ].map((element) => {
        const style = getComputedStyle(element);
        return [style.transitionDuration, style.animationDuration].map(
          Number.parseFloat,
        );
      }),
    );
    expect(Math.max(...durations.flat())).toBeLessThan(0.001);
  });
});

test.describe("rendu par le serveur puis hydraté", () => {
  const hiddenInputs = 'main input[aria-hidden="true"]';

  /** Le champ caché de Base UI ne prend ni place ni pixel visible. */
  async function expectHiddenInputs(page: Page) {
    const sizes = await page
      .locator(hiddenInputs)
      .evaluateAll((inputs) =>
        inputs.map((input) => [
          input.clientWidth,
          input.clientHeight,
          getComputedStyle(input).position,
        ]),
      );
    expect(sizes.length).toBeGreaterThan(0);
    for (const [width, height, position] of sizes) {
      expect(width).toBeLessThanOrEqual(1);
      expect(height).toBeLessThanOrEqual(1);
      expect(["absolute", "fixed"]).toContain(position);
    }
  }

  test("aucun refus si la CSP accepte les attributs style", async ({
    page,
  }) => {
    await page.route("**/ssr", async (route) => {
      const response = await route.fetch();
      const csp = response.headers()["content-security-policy"];
      await route.fulfill({
        response,
        headers: {
          ...response.headers(),
          "content-security-policy": `${csp}; style-src-attr 'unsafe-inline'`,
        },
      });
    });
    await open(page, "/ssr");
    await page.getByRole("combobox", { name: "Niveau" }).click();
    await expect(page.getByRole("listbox")).toBeVisible();

    await expectHiddenInputs(page);
    expect(problems).toEqual([]);
  });

  // Limite connue de Base UI : l'attribut `style` des champs cachés, présent dans le HTML servi.
  test("sous style-src 'self', seuls les attributs style des champs cachés sont refusés", async ({
    page,
  }) => {
    await open(page, "/ssr");
    const count = await page.locator(hiddenInputs).count();

    await expectHiddenInputs(page);
    expect(problems).toHaveLength(count);
    for (const problem of problems) {
      expect(problem).toMatch(/inline style.*style-src 'self'/s);
    }

    await page.getByText("Agent actif", { exact: true }).click();
    await expect(
      page.getByRole("switch", { name: "Agent actif" }),
    ).toBeChecked();
  });
});
