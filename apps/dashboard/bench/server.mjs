/**
 * Banc d'essai des primitives (TASK-059), pour `pnpm -C apps/e2e e2e:primitives`. Jamais livré :
 * hors de `src/`, donc sans route Next.js, et exclu de l'image Docker et du CSS de l'application.
 *
 * `/` est rendue par le navigateur, `/ssr` par le serveur puis hydratée, comme dans Next.js.
 * Les deux ont une CSP plus stricte que celle du dashboard : aucun `'unsafe-inline'`.
 */
import { readFile } from "node:fs/promises";
import { createServer } from "node:http";
import { extname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { build } from "vite";

const PORT = 3170;
const root = fileURLToPath(new URL("..", import.meta.url));
const outDir = join(root, "node_modules/.cache/ui-bench");
const CSP =
  "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:";

const base = {
  root,
  configFile: false,
  logLevel: "error",
  publicDir: false,
  resolve: { alias: { "@": join(root, "src") } },
};
await build({
  ...base,
  build: {
    outDir: join(outDir, "client"),
    emptyOutDir: true,
    rollupOptions: {
      input: join(root, "bench/client.tsx"),
      output: {
        entryFileNames: "client.js",
        assetFileNames: "client[extname]",
      },
    },
  },
});
await build({
  ...base,
  build: {
    outDir: join(outDir, "server"),
    emptyOutDir: true,
    ssr: join(root, "bench/render.tsx"),
    rollupOptions: { output: { entryFileNames: "render.mjs" } },
  },
});
const { html } = await import(join(outDir, "server/render.mjs"));

const page = (content) =>
  `<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Banc d'essai</title><link rel="icon" href="data:,"><link rel="stylesheet" href="/client.css"><script type="module" src="/client.js"></script></head><body class="antialiased"><div id="root">${content}</div></body></html>`;

const routes = {
  "/": { type: "text/html", body: page("") },
  "/ssr": { type: "text/html", body: page(html) },
};
for (const file of ["client.js", "client.css"]) {
  routes[`/${file}`] = {
    type: extname(file) === ".js" ? "text/javascript" : "text/css",
    body: await readFile(join(outDir, "client", file)),
  };
}

createServer((request, response) => {
  const route = routes[new URL(request.url, "http://localhost").pathname];
  response.writeHead(route ? 200 : 404, {
    "Content-Type": `${route?.type ?? "text/plain"}; charset=utf-8`,
    "Content-Security-Policy": CSP,
  });
  response.end(route?.body);
}).listen(PORT, "127.0.0.1");
