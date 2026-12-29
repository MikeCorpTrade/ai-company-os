/**
 * Création, édition et instructions des agents (TASK-064) sur la stack réelle. Comme dans
 * `agents.spec.ts`, chaque test crée ses propres agents : la base peut contenir autre chose.
 */
import { randomUUID } from "node:crypto";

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

const pageTitle = (page: Page) => page.getByRole("heading", { level: 1 });
const alert = (page: Page) => page.getByRole("main").getByRole("alert");
const state = (page: Page, label: string) =>
  page.getByRole("main").getByText(label, { exact: true });

async function readApi(request: APIRequestContext, path: string) {
  const response = await request.get(`${apiUrl}${path}`);
  expect(response.status(), path).toBe(200);
  return response.json();
}

async function createVersion(
  request: APIRequestContext,
  agentId: string,
  content: string,
): Promise<string> {
  const response = await request.post(
    `${apiUrl}/agents/${agentId}/instructions`,
    { data: { content } },
  );
  expect(response.status(), await response.text()).toBe(201);
  return (await response.json()).id;
}

let problems: string[];
test.beforeEach(({ page }) => {
  problems = collectProblems(page);
});
test.afterEach(() => {
  expect(problems).toEqual([]);
});

test("créer un agent au clavier, après correction des erreurs", async ({
  page,
  request,
}) => {
  const supervisor = await createAgent(request, { level: "lead" });
  const name = `Agent E2E ${randomUUID()}`;

  await page.goto("/agents");
  await page.getByRole("link", { name: "Créer un agent" }).press("Enter");
  await expect(page).toHaveURL("/agents/new");
  await expect(pageTitle(page)).toHaveText("Créer un agent");

  // Les règles viennent de l'API : le premier champ refusé reçoit le focus.
  await page.getByRole("button", { name: "Créer l'agent" }).press("Enter");
  const nameField = page.getByLabel(/^Nom/);
  await expect(nameField).toBeFocused();
  await expect(nameField).toHaveAccessibleDescription(/ne peut pas être vide/);
  await expect(page.getByLabel(/^Niveau/)).toHaveAccessibleDescription(
    /obligatoire/,
  );
  await expect(alert(page)).toContainText("Rien n'a été enregistré");

  await nameField.fill(name);
  await page.getByLabel(/^Fonction/).fill("Fonction de test");
  await page.getByLabel(/^Niveau/).selectOption("Responsable");
  await page.getByLabel("Département").fill("Non Valide");
  await page.getByLabel("Superviseur").selectOption(supervisor.id);
  await page.getByLabel(/^Description/).fill("Une ligne\nune autre");
  await page
    .getByRole("button", { name: "Ajouter une responsabilité" })
    .press("Enter");
  await expect(
    page.getByLabel("Responsabilité 1", { exact: true }),
  ).toBeFocused();
  await page.keyboard.type("Vérifier <b>le texte</b>");
  await nameField.press("Enter");

  const department = page.getByLabel("Département");
  await expect(department).toBeFocused();
  await expect(nameField).toHaveValue(name);
  await department.fill("tests-e2e");
  await department.press("Enter");

  await expect(pageTitle(page)).toHaveText(name);
  const id = new URL(page.url()).pathname.split("/").at(-1);
  expect(await readApi(request, `/agents/${id}`)).toMatchObject({
    name,
    level: "lead",
    department: "tests-e2e",
    supervisor_id: supervisor.id,
    description: "Une ligne\nune autre",
    responsibilities: ["Vérifier <b>le texte</b>"],
    objectives: [],
    version: 1,
  });
});

test("nom déjà pris : signalé sur le champ, sans perdre la saisie", async ({
  page,
  request,
}) => {
  const existing = await createAgent(request);

  await page.goto("/agents/new");
  await page.getByLabel(/^Nom/).fill(existing.name);
  await page.getByLabel(/^Fonction/).fill("Fonction de test");
  await page.getByLabel(/^Niveau/).selectOption("Responsable");
  await page.getByLabel(/^Description/).fill("Texte");
  await page.getByRole("button", { name: "Créer l'agent" }).click();

  await expect(alert(page)).toContainText("Ce nom est déjà pris");
  await expect(page.getByLabel(/^Nom/)).toBeFocused();
  await expect(page.getByLabel(/^Description/)).toHaveValue("Texte");
  await expect(page.getByLabel(/^Niveau/)).toHaveValue("lead");
});

test("modifier un champ ne touche pas aux autres", async ({
  page,
  request,
}) => {
  // Un champ de texte normalise ces fins de ligne : non modifié, il ne doit pas être renvoyé.
  const untouched = {
    description: "Une\r\ndeux",
    responsibilities: ["Avec\r\nretour"],
    avatar: "avatars/test.png",
  };
  const agent = await createAgent(request, untouched);

  await page.goto(`/agents/${agent.id}`);
  await page.getByRole("link", { name: "Modifier le profil" }).click();
  await expect(page.getByLabel(/^Nom/)).toHaveValue(agent.name);
  await page.getByRole("button", { name: "Enregistrer" }).click();
  await expect(alert(page)).toContainText("aucun champ à modifier");

  await page.getByLabel(/^Fonction/).fill("Nouvelle fonction");
  await page.getByRole("button", { name: "Enregistrer" }).click();
  await expect(page).toHaveURL(`/agents/${agent.id}`);
  await expect(page.getByRole("main")).toContainText("Nouvelle fonction");
  expect(await readApi(request, `/agents/${agent.id}`)).toMatchObject({
    ...untouched,
    job_title: "Nouvelle fonction",
    version: 2,
  });
});

test("conflit de version : rien n'est écrasé, la saisie reste", async ({
  page,
  request,
}) => {
  const agent = await createAgent(request);
  await page.goto(`/agents/${agent.id}/edit`);
  await page.getByLabel(/^Fonction/).fill("Ma saisie");

  const elsewhere = await request.patch(`${apiUrl}/agents/${agent.id}`, {
    data: { expected_version: 1, job_title: "Changée ailleurs" },
  });
  expect(elsewhere.status()).toBe(200);

  const save = page.getByRole("button", { name: "Enregistrer" });
  await save.click();
  await expect(alert(page)).toContainText("modifié entre-temps");
  await expect(alert(page)).toBeFocused();
  // Insister ne force pas l'écriture.
  await save.click();
  await expect(alert(page)).toContainText("modifié entre-temps");
  await expect(page.getByLabel(/^Fonction/)).toHaveValue("Ma saisie");
  expect(await readApi(request, `/agents/${agent.id}`)).toMatchObject({
    job_title: "Changée ailleurs",
    version: 2,
  });

  await page.getByRole("link", { name: /^Recharger/ }).click();
  await expect(page.getByLabel(/^Fonction/)).toHaveValue("Changée ailleurs");
  await page.getByLabel(/^Fonction/).fill("Ma saisie");
  await save.click();
  await expect(page).toHaveURL(`/agents/${agent.id}`);
  await expect(page.getByRole("main")).toContainText("Ma saisie");
});

test("instructions : créer, activer, comparer, restaurer", async ({
  page,
  request,
}) => {
  const agent = await createAgent(request);
  const versions = `/agents/${agent.id}/instructions`;
  const activeId = async () =>
    (await readApi(request, `/agents/${agent.id}`))
      .active_instruction_version_id;
  // Tout ce qu'un transport ou un affichage pourrait abîmer, sauf CR.
  const content = '\n\n  Début $1 "x"\t\n<b>é</b> 🙂 {{a}}\\n\n\nfin  \n';

  await page.goto(`/agents/${agent.id}`);
  await page.getByRole("link", { name: "Gérer les instructions" }).click();
  await page.getByRole("link", { name: "Nouvelle version" }).click();
  await page.getByLabel(/^Instructions/).fill(content);
  await page.getByLabel("Commentaire").fill("Première");
  await page.getByRole("button", { name: "Créer la version" }).click();

  await expect(
    page.getByRole("heading", { name: "Version 1", exact: true }),
  ).toBeVisible();
  await expect(state(page, "Non active")).toBeVisible();
  expect(await page.getByLabel("Contenu").textContent()).toBe(content);
  const first = new URL(page.url()).pathname.split("/").at(-1)!;
  expect((await readApi(request, `${versions}/${first}`)).content).toBe(
    content,
  );
  expect(await activeId()).toBeNull();

  // Page ouverte directement : l'écriture ne doit pas la remonter, sinon le focus se perd.
  await page.reload();
  // Annuler ne fait rien ; confirmer active, et le focus suit le résultat.
  const activate = page.getByRole("button", { name: "Activer cette version" });
  await activate.click();
  await page.getByRole("button", { name: "Annuler" }).click();
  await expect(activate).toBeFocused();
  expect(await activeId()).toBeNull();
  await activate.press("Enter");
  await page.getByRole("button", { name: "Activer la version" }).click();
  await expect(state(page, "Active")).toBeVisible();
  await expect(
    page.getByText("La version 1 est maintenant active."),
  ).toBeFocused();
  await expect(activate).toHaveCount(0);
  expect(await activeId()).toBe(first);

  // Le texte rechargé dans le formulaire est identique, premier saut de ligne compris.
  await page.getByRole("link", { name: "Partir de cette version" }).click();
  await expect(page.getByLabel(/^Instructions/)).toHaveValue(content);
  await page.reload();
  await expect(page.getByLabel(/^Instructions/)).toHaveValue(content);
  await page.getByLabel(/^Instructions/).fill(`${content}ajout`);
  await page.getByRole("button", { name: "Créer la version" }).click();
  await expect(
    page.getByRole("heading", { name: "Version 2", exact: true }),
  ).toBeVisible();
  expect(await activeId()).toBe(first);

  await page
    .getByRole("link", { name: "Comparer à la version active" })
    .click();
  await expect(page.getByLabel("Différences").locator("ins")).toContainText(
    "+ ajout",
  );

  await page.getByRole("link", { name: "la version 1" }).click();
  await page.getByRole("button", { name: "Restaurer cette version" }).click();
  await page.getByRole("button", { name: "Créer la nouvelle version" }).click();
  await expect(
    page.getByRole("heading", { name: "Version 3", exact: true }),
  ).toBeVisible();
  await expect(state(page, "Non active")).toBeVisible();
  await expect(page.getByText("Restauration de la version 1")).toBeVisible();
  expect(await page.getByLabel("Contenu").textContent()).toBe(content);
  expect(await activeId()).toBe(first);

  await page.getByRole("link", { name: "Toutes les versions" }).click();
  const rows = page
    .getByRole("table", { name: "Versions des instructions" })
    .getByRole("row");
  await expect(rows).toHaveCount(4);
  await expect(rows.nth(1)).toContainText(/Version 3.*Non active/);
  await expect(rows.nth(3)).toContainText(/Version 1.*Active/);
});

test("instructions refusées par l'API : le texte saisi reste", async ({
  page,
  request,
}) => {
  const agent = await createAgent(request);
  await page.goto(`/agents/${agent.id}/instructions/new`);
  const field = page.getByLabel(/^Instructions/);

  await field.fill("m".repeat(50_001));
  await page.getByRole("button", { name: "Créer la version" }).click();
  await expect(field).toBeFocused();
  await expect(field).toHaveAccessibleDescription(/50000 caractères/);
  expect((await field.inputValue()).length).toBe(50_001);

  await field.fill("m".repeat(1_100_000));
  await page.getByRole("button", { name: "Créer la version" }).click();
  await expect(alert(page)).toContainText("trop volumineuse");
});

test("versions : pagination", async ({ page, request }) => {
  const agent = await createAgent(request);
  for (let number = 1; number <= 21; number += 1) {
    await createVersion(request, agent.id, `Texte ${number}`);
  }
  const links = page
    .getByRole("table", { name: "Versions des instructions" })
    .getByRole("link");

  await page.goto(`/agents/${agent.id}/instructions`);
  await expect(links).toHaveCount(20);
  await page.getByRole("link", { name: "Page suivante" }).click();
  await expect(links).toHaveText(["Version 1"]);
  await page.getByRole("link", { name: "Revenir au début" }).click();
  await expect(links).toHaveCount(20);
});

test("une Server Action refuse une autre origine et un autre hôte", async ({
  page,
  request,
  baseURL,
}) => {
  const marker = `Agent E2E ${randomUUID()}`;
  await page.goto("/agents/new");
  await page.getByLabel(/^Nom/).fill(marker);
  const [sent] = await Promise.all([
    page.waitForRequest((candidate) => candidate.method() === "POST"),
    page.getByRole("button", { name: "Créer l'agent" }).click(),
  ]);
  await expect(alert(page)).toBeVisible();
  const action = sent.headers()["next-action"];
  expect(action).toBeTruthy();

  const found = async () =>
    (await readApi(request, `/agents?search=${encodeURIComponent(marker)}`))
      .items.length;
  // Même action, avec un agent valide : seul l'en-tête change d'un envoi à l'autre.
  const replay = (headers: Record<string, string>) =>
    request.post("/agents/new", {
      headers: {
        accept: "text/x-component",
        "content-type": "text/plain;charset=UTF-8",
        "next-action": action!,
        ...headers,
      },
      data: JSON.stringify([
        {
          name: marker,
          job_title: "Fonction de test",
          level: "lead",
          description: "Texte",
        },
      ]),
    });
  const origin = new URL(baseURL!).origin;

  for (const headers of [
    { origin: "https://evil.example" },
    { origin: "http://localhost:1" },
    { origin: "null" },
  ]) {
    expect((await replay(headers)).ok(), headers.origin).toBe(false);
  }
  const rebound = await replay({
    host: "evil.example",
    origin: "http://evil.example",
  });
  expect(rebound.status()).toBe(403);
  expect(await found()).toBe(0);

  // Témoin : depuis la bonne origine, la même requête aboutit.
  expect((await replay({ origin })).ok()).toBe(true);
  expect(await found()).toBe(1);
});

test("adresses inconnues : 404", async ({ page, request }) => {
  const agent = await createAgent(request);
  const other = await createAgent(request);
  const foreign = await createVersion(request, other.id, "Texte");

  for (const path of [
    `/agents/${randomUUID()}/edit`,
    "/agents/absent/instructions",
    `/agents/${agent.id}/instructions/${foreign}`,
    `/agents/${agent.id}/instructions/new?from=absent`,
    `/agents/${agent.id}/instructions/compare`,
  ]) {
    expect((await page.goto(path))?.status(), path).toBe(404);
    await expect(pageTitle(page)).toHaveText(/introuvable/);
  }
});

for (const width of [1280, 320]) {
  test(`${width} px : formulaires et instructions sans débordement`, async ({
    page,
    request,
  }) => {
    const word = "m".repeat(120);
    const agent = await createAgent(request, {
      name: randomUUID().replaceAll("-", "").padEnd(120, "m"),
      responsibilities: [word],
    });
    const first = await createVersion(request, agent.id, word);
    const second = await createVersion(request, agent.id, `${word}\n${word}`);
    await page.setViewportSize({ width, height: 800 });

    const versions = `/agents/${agent.id}/instructions`;
    for (const path of [
      "/agents/new",
      `/agents/${agent.id}/edit`,
      versions,
      `${versions}/new?from=${first}`,
      `${versions}/${second}`,
      `${versions}/compare?from=${first}&to=${second}`,
    ]) {
      expect((await page.goto(path))?.status(), path).toBe(200);
      await expectNoOverflow(page);
    }
  });
}

test.describe("sans JavaScript", () => {
  test.use({ javaScriptEnabled: false });

  test("le formulaire ne peut pas être envoyé et le dit", async ({ page }) => {
    await page.goto("/agents/new");

    await expect(page.getByText(/^Activez JavaScript/)).toBeVisible();
    await expect(
      page.getByRole("button", { name: "Créer l'agent" }),
    ).toBeDisabled();
  });
});
