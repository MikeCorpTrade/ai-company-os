import { randomUUID } from "node:crypto";

import { expect, type APIRequestContext, type Page } from "@playwright/test";

export const apiUrl = process.env.E2E_API_URL ?? "http://127.0.0.1:8000";

export type CreatedAgent = { id: string; name: string };

/** Agent créé par l'API, au nom unique. */
export async function createAgent(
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

/** Refus CSP et erreurs JavaScript de la page, divergence d'hydratation comprise. */
export function collectProblems(page: Page): string[] {
  const problems: string[] = [];
  page.on("pageerror", (error) => problems.push(error.message));
  page.on("console", (message) => {
    if (/content security policy|hydrat/i.test(message.text())) {
      problems.push(message.text());
    }
  });
  return problems;
}

export async function expectNoOverflow(page: Page): Promise<void> {
  const overflow = await page.evaluate(
    () =>
      document.documentElement.scrollWidth -
      document.documentElement.clientWidth,
  );
  expect(overflow, page.url()).toBeLessThanOrEqual(0);
}
