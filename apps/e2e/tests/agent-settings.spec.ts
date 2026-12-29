/**
 * Cycle de vie, permissions et modèle d'un agent (TASK-064) sur la stack réelle. Le catalogue de
 * modèles est vide tant qu'aucun fournisseur n'est choisi : son formulaire est testé dans Vitest.
 */
import {
  expect,
  test,
  type APIRequestContext,
  type Page,
} from "@playwright/test";

import {
  apiUrl,
  collectProblems,
  createAgent,
  expectNoOverflow,
} from "../support/agents";

const main = (page: Page) => page.getByRole("main");
const button = (page: Page, name: string) =>
  page.getByRole("button", { name, exact: true });

async function readAgent(request: APIRequestContext, id: string) {
  const response = await request.get(
    `${apiUrl}/agents/${id}?include_deleted=true`,
  );
  expect(response.status()).toBe(200);
  return response.json();
}

let problems: string[];
test.beforeEach(({ page }) => {
  problems = collectProblems(page);
});
test.afterEach(() => {
  expect(problems).toEqual([]);
});

test("désactiver, réactiver, puis supprimer un agent", async ({
  page,
  request,
}) => {
  const agent = await createAgent(request);
  await page.goto(`/agents/${agent.id}`);

  // Sans motif, rien ne change. Annuler rend le focus au bouton d'origine.
  await button(page, "Désactiver").click();
  await expect(page.getByLabel(/^Motif/)).toBeFocused();
  await button(page, "Désactiver l'agent").click();
  await expect(page.getByLabel(/^Motif/)).toHaveAccessibleDescription(/vide/);
  await button(page, "Annuler").click();
  await expect(button(page, "Désactiver")).toBeFocused();
  expect((await readAgent(request, agent.id)).state).toBe("active");

  await button(page, "Désactiver").click();
  await page.getByLabel(/^Motif/).fill("En pause.");
  await button(page, "Désactiver l'agent").click();
  await expect(
    page.getByText("L'agent est maintenant désactivé."),
  ).toBeFocused();
  await expect(main(page)).toContainText("Motif : En pause.");
  expect((await readAgent(request, agent.id)).state).toBe("disabled");

  await page.goto(
    `/agents?state=disabled&search=${encodeURIComponent(agent.name)}`,
  );
  await expect(page.getByRole("row", { name: agent.name })).toContainText(
    "(désactivé)",
  );
  await page.getByRole("link", { name: agent.name }).click();

  await button(page, "Réactiver").click();
  await page.getByLabel(/^Motif/).fill("Reprise.");
  await button(page, "Réactiver l'agent").click();
  await expect(page.getByText("L'agent est de nouveau actif.")).toBeFocused();
  expect((await readAgent(request, agent.id)).state).toBe("active");

  await button(page, "Supprimer").click();
  await page.getByLabel(/^Motif/).fill("Plus utile.");
  await button(page, "Supprimer l'agent").click();
  await expect(page.getByText("L'agent a été supprimé.")).toBeFocused();
  await expect(main(page)).toContainText("Motif : Plus utile.");
  await expect(button(page, "Supprimer")).toHaveCount(0);
  await expect(
    page.getByRole("link", { name: "Modifier le profil" }),
  ).toHaveCount(0);
  expect((await readAgent(request, agent.id)).state).toBe("deleted");
});

test("supprimer un superviseur : refusé et expliqué", async ({
  page,
  request,
}) => {
  const boss = await createAgent(request, { level: "lead" });
  await createAgent(request, { supervisor_id: boss.id });

  await page.goto(`/agents/${boss.id}`);
  await button(page, "Supprimer").click();
  await page.getByLabel(/^Motif/).fill("Plus utile.");
  await button(page, "Supprimer l'agent").click();

  await expect(page.getByRole("alertdialog")).toContainText(
    "Changez d'abord leur superviseur",
  );
  expect((await readAgent(request, boss.id)).state).toBe("active");
});

test("accorder puis révoquer une permission", async ({ page, request }) => {
  const agent = await createAgent(request);
  const permissions = async (history: boolean) =>
    (
      await (
        await request.get(
          `${apiUrl}/agents/${agent.id}/permissions?history=${history}`,
        )
      ).json()
    ).items;

  await page.goto(`/agents/${agent.id}`);
  await page.getByRole("link", { name: "Gérer les permissions" }).click();
  await expect(page.getByText("Aucune permission")).toBeVisible();

  const grant = button(page, "Accorder la permission");
  await grant.click();
  await expect(page.getByLabel(/^Capacité/)).toBeFocused();
  await page.getByLabel(/^Capacité/).selectOption("tasks.read");
  await page.getByLabel(/^Business Unit/).fill("tests-e2e");
  await page.getByLabel(/^Motif/).fill("Besoin.");
  await grant.click();
  await expect(page.getByText("Permission accordée.")).toBeFocused();
  const row = page.getByRole("row", { name: /tasks\.read/ });
  await expect(row).toContainText("tests-e2e");
  expect(await permissions(false)).toMatchObject([
    { capability: "tasks.read", business_unit: "tests-e2e" },
  ]);

  // La même permission n'est pas accordée deux fois.
  await page.getByLabel(/^Capacité/).selectOption("tasks.read");
  await page.getByLabel(/^Business Unit/).fill("tests-e2e");
  await page.getByLabel(/^Motif/).fill("Encore.");
  await grant.click();
  await expect(main(page).getByRole("alert")).toContainText("déjà accordée");

  await button(page, "Révoquer tasks.read dans tests-e2e").click();
  await page
    .getByRole("alertdialog")
    .getByLabel(/^Motif/)
    .fill("Fini.");
  await button(page, "Révoquer la permission").click();
  await expect(page.getByText(/^Permission révoquée/)).toBeFocused();
  await expect(row).toHaveCount(0);
  expect(await permissions(false)).toEqual([]);

  await page
    .getByRole("link", { name: "Voir aussi les permissions révoquées" })
    .click();
  await expect(row).toContainText("Fini.");
  expect(await permissions(true)).toHaveLength(1);
});

test("modèle : catalogue vide expliqué", async ({ page, request }) => {
  const agent = await createAgent(request);
  await page.goto(`/agents/${agent.id}`);
  await page.getByRole("link", { name: "Choisir le modèle" }).click();

  await expect(page.getByText("Aucun modèle choisi.")).toBeVisible();
  await expect(page.getByText("Aucun modèle utilisable")).toBeVisible();
  await expect(page.getByLabel(/^Température/)).toHaveCount(0);
});

for (const width of [1280, 320]) {
  test(`${width} px : permissions et modèle sans débordement`, async ({
    page,
    request,
  }) => {
    const agent = await createAgent(request);
    const granted = await request.post(
      `${apiUrl}/agents/${agent.id}/permissions`,
      {
        data: {
          capability: "approvals.request",
          business_unit: "tests-e2e",
          reason: "m".repeat(300),
        },
      },
    );
    expect(granted.status()).toBe(201);
    await page.setViewportSize({ width, height: 800 });

    for (const path of ["", "/permissions", "/model"]) {
      await page.goto(`/agents/${agent.id}${path}`);
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      await expectNoOverflow(page);
    }
    await page.goto(`/agents/${agent.id}/permissions`);
    await button(page, "Révoquer approvals.request dans tests-e2e").click();
    await expect(page.getByRole("alertdialog")).toBeInViewport({ ratio: 1 });
  });
}
