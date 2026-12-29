/**
 * Consultation des agents (TASK-063) sur la stack réelle. Chaque test crée ses agents par l'API et
 * les retrouve par un repère unique : ni l'ordre des tests ni le contenu de la base ne comptent.
 * Le statut d'un agent neuf dépend du worker : aucun test n'attend une valeur précise.
 */
import { randomUUID } from "node:crypto";

import {
  expect,
  test,
  type APIRequestContext,
  type Page,
} from "@playwright/test";

const apiUrl = process.env.E2E_API_URL ?? "http://127.0.0.1:8000";

type CreatedAgent = { id: string; name: string };

async function createAgent(
  request: APIRequestContext,
  fields: Record<string, unknown> = {},
): Promise<CreatedAgent> {
  const response = await request.post(`${apiUrl}/agents`, {
    data: {
      name: `Agent E2E ${randomUUID()}`,
      job_title: "Fonction de test",
      level: "specialist",
      description: "Agent créé par un test E2E.",
      ...fields,
    },
  });
  expect(response.status(), await response.text()).toBe(201);
  return (await response.json()) as CreatedAgent;
}

const pageTitle = (page: Page) => page.getByRole("heading", { level: 1 });
const agentLinks = (page: Page) =>
  page.getByRole("table", { name: "Liste des agents" }).getByRole("link");
const activeLink = (page: Page) =>
  page
    .getByRole("navigation", { name: "Navigation principale" })
    .locator('a[aria-current="page"]');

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

test("du menu à la fiche, puis au superviseur, sans recharger le shell", async ({
  page,
  request,
}) => {
  const supervisor = await createAgent(request, { level: "lead" });
  const agent = await createAgent(request, {
    supervisor_id: supervisor.id,
    department: "tests-e2e",
    responsibilities: ["Vérifier <b>le texte</b> brut"],
  });

  await page.goto("/");
  // Choisir un thème prouve aussi que le JavaScript est chargé : les liens sont interceptés.
  await page.getByRole("radio", { name: "Sombre" }).check();
  await expect(page.locator("html")).toHaveClass("dark");
  // Une marque posée sur le DOM ne survit ni à un rechargement ni à un nouveau montage du shell.
  const shell = page.getByRole("banner");
  await shell.evaluate((header) => header.setAttribute("data-marque", "posée"));

  await page.getByRole("link", { name: "Agents", exact: true }).press("Enter");
  await expect(page).toHaveURL("/agents");
  await expect(page).toHaveTitle(/^Agents/);
  await expect(pageTitle(page)).toHaveText("Agents");
  await expect(activeLink(page)).toHaveText("Agents");

  await page.getByLabel("Recherche").fill(agent.name);
  await page.getByLabel("Recherche").press("Enter");
  await expect(agentLinks(page)).toHaveText([agent.name]);
  await expect(page.getByLabel("Recherche")).toBeFocused();

  await agentLinks(page).press("Enter");
  await expect(page).toHaveURL(`/agents/${agent.id}`);
  await expect(page).toHaveTitle(new RegExp(agent.name));
  await expect(pageTitle(page)).toHaveText(agent.name);
  await expect(activeLink(page)).toHaveText("Agents");
  const main = page.getByRole("main");
  await expect(main).toContainText("Spécialiste");
  await expect(main).toContainText("tests-e2e");
  await expect(main).toContainText("Vérifier <b>le texte</b> brut");

  await main.getByRole("link", { name: supervisor.name }).press("Enter");
  await expect(page).toHaveURL(`/agents/${supervisor.id}`);
  await expect(pageTitle(page)).toHaveText(supervisor.name);

  await expect(shell).toHaveAttribute("data-marque", "posée");
  await expect(page.getByRole("radio", { name: "Sombre" })).toBeChecked();
});

test("les filtres se cumulent dans l'URL, puis s'effacent", async ({
  page,
  request,
}) => {
  const mark = randomUUID();
  const lead = await createAgent(request, {
    job_title: mark,
    level: "lead",
    department: "tests-e2e",
  });
  await createAgent(request, { job_title: mark, department: "tests-e2e" });
  await createAgent(request, { job_title: mark, level: "lead" });

  await page.goto(`/agents?search=${mark}`);
  await expect(agentLinks(page)).toHaveCount(3);

  await page.getByLabel("Niveau").selectOption("Responsable");
  await page.getByLabel("Département").fill("tests-e2e");
  await page.getByRole("button", { name: "Filtrer" }).click();
  await expect(agentLinks(page)).toHaveText([lead.name]);
  const url = new URL(page.url());
  expect(url.searchParams.get("search")).toBe(mark);
  expect(url.searchParams.get("level")).toBe("lead");
  expect(url.searchParams.get("department")).toBe("tests-e2e");

  // Rechargée, l'adresse rend la même liste et le même formulaire.
  await page.reload();
  await expect(agentLinks(page)).toHaveText([lead.name]);
  await expect(page.getByLabel("Niveau")).toHaveValue("lead");

  // Aucun agent de test n'a d'exécution : aucun ne peut être « en erreur ».
  await page.getByLabel("Statut").selectOption("En erreur");
  await page.getByRole("button", { name: "Filtrer" }).click();
  await expect(
    page.getByRole("heading", { name: "Aucun agent ne correspond" }),
  ).toBeVisible();

  await page.getByRole("link", { name: "Effacer les filtres" }).click();
  await expect(page).toHaveURL("/agents");
  await expect(page.getByLabel("Recherche")).toHaveValue("");
  await expect(page.getByLabel("Niveau")).toHaveValue("");
  await expect(page.getByLabel("Statut")).toHaveValue("");

  await page.goBack();
  await expect(page.getByLabel("Recherche")).toHaveValue(mark);
  await expect(page.getByLabel("Niveau")).toHaveValue("lead");
  await expect(page.getByLabel("Statut")).toHaveValue("error");
});

test("la pagination parcourt tous les agents une seule fois", async ({
  page,
  request,
}) => {
  const mark = randomUUID();
  const created = await Promise.all(
    Array.from({ length: 21 }, () => createAgent(request, { job_title: mark })),
  );

  await page.goto(`/agents?search=${mark}`);
  await expect(agentLinks(page)).toHaveCount(20);
  await expect(
    page.getByRole("link", { name: "Revenir au début" }),
  ).toHaveCount(0);
  const names = await agentLinks(page).allTextContents();

  await page.getByRole("link", { name: "Page suivante" }).click();
  await expect(agentLinks(page)).toHaveCount(1);
  names.push(...(await agentLinks(page).allTextContents()));
  expect(names.toSorted()).toEqual(created.map(({ name }) => name).toSorted());
  await expect(page.getByRole("link", { name: "Page suivante" })).toHaveCount(
    0,
  );

  await page.getByRole("link", { name: "Revenir au début" }).click();
  await expect(agentLinks(page)).toHaveCount(20);
});

for (const [query, message] of [
  ["status=absent", /Statut/],
  ["level=absent", /Niveau/],
  ["department=Non%20Valide", /Département/],
  ["cursor=absent", /Page demandée/],
  ["include_deleted=absent", /Agents supprimés/],
  ["search=%00", /filtres ne sont pas valides/],
] as const) {
  test(`filtre refusé par l'API : ${query}`, async ({ page }) => {
    const response = await page.goto(`/agents?${query}`);

    expect(response?.status()).toBe(200);
    await expect(
      page.getByRole("main").getByRole("alert").filter({ hasText: message }),
    ).toBeVisible();
    await expect(
      page.getByRole("link", { name: "Effacer les filtres" }),
    ).toBeVisible();
  });
}

for (const [name, id] of [
  ["inconnu", randomUUID()],
  ["mal formé", "absent"],
] as const) {
  test(`identifiant ${name} : 404 dans le shell`, async ({ page }) => {
    const response = await page.goto(`/agents/${id}`);

    expect(response?.status()).toBe(404);
    await expect(page).toHaveTitle(/Agent introuvable/);
    await expect(pageTitle(page)).toHaveText("Agent introuvable");
    await expect(activeLink(page)).toHaveText("Agents");
  });
}

for (const width of [1280, 768, 320]) {
  test(`${width} px : liste et fiche sans débordement`, async ({
    page,
    request,
  }) => {
    // Mot le plus long accepté : rien ne permet de le couper proprement.
    const agent = await createAgent(request, {
      name: randomUUID().replaceAll("-", "").padEnd(120, "m"),
      job_title: "m".repeat(120),
      description: "m".repeat(300),
    });
    await page.setViewportSize({ width, height: 800 });

    for (const path of [
      `/agents?search=${agent.name}`,
      `/agents/${agent.id}`,
    ]) {
      await page.goto(path);
      await expect(page.getByText(agent.name)).toBeVisible();
      const overflow = await page.evaluate(
        () =>
          document.documentElement.scrollWidth -
          document.documentElement.clientWidth,
      );
      expect(overflow, path).toBeLessThanOrEqual(0);
    }
  });
}

test.describe("sans JavaScript", () => {
  test.use({ javaScriptEnabled: false });

  test("filtrer, puis ouvrir une fiche", async ({ page, request }) => {
    const agent = await createAgent(request);

    await page.goto("/agents");
    await page.getByLabel("Recherche").fill(agent.name);
    await page.getByRole("button", { name: "Filtrer" }).click();
    await expect(agentLinks(page)).toHaveText([agent.name]);

    await agentLinks(page).click();
    await expect(pageTitle(page)).toHaveText(agent.name);
  });
});
