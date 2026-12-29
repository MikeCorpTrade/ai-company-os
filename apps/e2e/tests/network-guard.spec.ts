/**
 * Garde du mode local (TS-014) sur la stack réelle : une page hostile qui redirige son nom DNS
 * vers 127.0.0.1 envoie son propre nom dans `Host`, et doit être refusée partout.
 */
import { expect, test } from "@playwright/test";

const apiUrl = process.env.E2E_API_URL ?? "http://127.0.0.1:8000";
const evil = { host: "evil.example" };

test("l'API refuse un Host ou une Origin inconnus", async ({ request }) => {
  const rebound = await request.get(`${apiUrl}/agents`, { headers: evil });
  expect(rebound.status()).toBe(403);
  expect(await rebound.json()).toMatchObject({ code: "host_not_allowed" });

  const crossSite = await request.get(`${apiUrl}/agents`, {
    headers: { origin: "https://evil.example" },
  });
  expect(crossSite.status()).toBe(403);
  expect(await crossSite.json()).toMatchObject({ code: "origin_not_allowed" });
});

test("le dashboard refuse un Host inconnu, fichiers statiques compris", async ({
  request,
}) => {
  const html = await (await request.get("/")).text();
  const asset = /\/_next\/static\/[^"]+\.(?:js|css)/.exec(html)?.[0];
  expect(asset).toBeDefined();

  for (const path of ["/", asset!, "/absent"]) {
    const response = await request.get(path, { headers: evil });
    expect(response.status(), path).toBe(403);
  }
  expect((await request.get(asset!)).status()).toBe(200);
});
