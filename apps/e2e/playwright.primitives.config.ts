/**
 * Primitives du dashboard dans un vrai navigateur (TASK-059) : `pnpm -C apps/e2e e2e:primitives`.
 * Playwright démarre le banc d'essai `apps/dashboard/bench` ; ni la stack Compose ni l'API ne
 * servent. Demande les dépendances de `@aicos/dashboard`, absentes du job CI `e2e` : ces tests se
 * lancent donc en local pour l'instant.
 */
import { defineConfig, devices } from "@playwright/test";

const chrome = devices["Desktop Chrome"];
const url = "http://127.0.0.1:3170";

export default defineConfig({
  testDir: "./primitives",
  fullyParallel: true,
  forbidOnly: Boolean(process.env.CI),
  reporter: "list",
  use: { baseURL: url },
  projects: [
    { name: "clair", use: { ...chrome, colorScheme: "light" } },
    { name: "sombre", use: { ...chrome, colorScheme: "dark" } },
  ],
  webServer: {
    command: "node bench/server.mjs",
    cwd: "../dashboard",
    url,
    reuseExistingServer: false,
  },
});
