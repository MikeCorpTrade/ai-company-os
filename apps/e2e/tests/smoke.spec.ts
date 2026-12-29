/**
 * Smoke E2E de la stack `core` (TS-007) : l'API répond et l'overview du dashboard est servie
 * avec l'état de l'API vu par le serveur Next.js (appel `api:8000` sur le réseau Compose).
 *
 * Le scénario « login → overview » (CA1) viendra avec l'authentification (US-001, E1).
 */
import { expect, test } from "@playwright/test";

const apiUrl = process.env.E2E_API_URL ?? "http://127.0.0.1:8000";

test("l'API répond sur /healthz", async ({ request }) => {
  const response = await request.get(`${apiUrl}/healthz`);

  expect(response.status()).toBe(200);
  expect(await response.json()).toEqual({ status: "ok" });
});

test("l'overview est servie et voit l'API", async ({ page }) => {
  const response = await page.goto("/");

  expect(response?.status()).toBe(200);
  await expect(page).toHaveTitle(/AI Company OS/);
  await expect(
    page.getByRole("heading", { level: 1, name: "Vue d'ensemble" }),
  ).toBeVisible();
  // Filtré par texte : reste valide si d'autres régions `status` apparaissent sur la page.
  await expect(
    page.getByRole("status").filter({ hasText: "API joignable" }),
  ).toBeVisible();
});
