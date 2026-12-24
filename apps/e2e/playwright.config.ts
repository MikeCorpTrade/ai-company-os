/**
 * Tests E2E smoke (TS-007) : ils visent la stack Docker Compose `core` déjà démarrée
 * (`docker compose --profile core up -d --build --wait`), jamais un serveur lancé par Playwright.
 * Chromium uniquement.
 */
import { defineConfig, devices } from "@playwright/test";

const isCI = Boolean(process.env.CI);

export default defineConfig({
  testDir: "./tests",
  fullyParallel: true,
  forbidOnly: isCI,
  retries: isCI ? 1 : 0,
  // Rapport HTML (playwright-report/) publié en artefact par la CI en cas d'échec.
  reporter: [["list"], ["html", { open: "never" }]],
  timeout: 30_000,
  use: {
    baseURL: process.env.E2E_DASHBOARD_URL ?? "http://127.0.0.1:3000",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
});
